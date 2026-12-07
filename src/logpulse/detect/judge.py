"""Trouble judge: a small machine-learning model (LightGBM) that looks at a 5-minute window the spotters
flagged and says how likely it is to be REAL trouble rather than a harmless burst of errors.

Why it exists: most failures we missed were 1-3 minute bursts inside a single window, which the "careful"
rule dropped to avoid false alarms. Measures of "how unusual are these messages" could not tell real bursts
from harmless ones (AUC ~0.5); WHICH messages appear can, and that has to be learned from past failures.

What it sees per window: the four spotter scores, message / error / warning counts, error share, kinds of
message, counts per message type (types seen in >= 3 training windows), counts per seriousness level, the part.
What it learns from: flagged windows between train_end (11 Jun) and judge.train_until (1 Sep 2005), marked
real if a labelled failure line falls 30 min before to 65 min after the window. Windows after train_until are
never used for training, so September-January is a fair test. Labels are used here (training) and in
eval/validate.py (scoring), nowhere else.

  uv run python -m logpulse.detect.judge      # retrain from the current window scores and save models/judge.*
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
import yaml

DET = yaml.safe_load(Path("configs/detection.yaml").read_text())
CFG = DET.get("judge", {})
TRAIN_END = pd.Timestamp(yaml.safe_load(Path("configs/incidents.yaml").read_text())["baseline"]["train_end"])
UNTIL = pd.Timestamp(CFG.get("train_until", "2005-09-01T00:00:00Z"))
THRESHOLD = float(CFG.get("threshold", 0.5))
MIN_TEMPLATE_WINDOWS = int(CFG.get("min_template_windows", 3))
MODEL, META = Path("models/judge.txt"), Path("models/judge_meta.json")
BEFORE, AFTER = pd.Timedelta(minutes=30), pd.Timedelta(minutes=65)  # same "real" rule as eval/validate.py

SCORES = ["s_seasonal_z", "s_poisson_tail", "s_cusum", "s_volume_z"]
COUNTS = ["log_count", "error_count", "warn_count"]
RATES = ["error_rate", "unique_templates"]
LEVELS = ["TRACE", "DEBUG", "INFO", "WARN", "ERROR", "FATAL"]
# chosen on August only (train Jun 11 - Jul 31, check Aug); the simplest of two tied settings
PARAMS = dict(n_estimators=150, learning_rate=0.05, num_leaves=7, min_child_samples=30, reg_lambda=5.0,
              subsample=0.8, subsample_freq=1, colsample_bytree=0.8, random_state=0, verbose=-1)
NICE = {"s_seasonal_z": "error rate far from normal", "s_poisson_tail": "burst of rare errors",
        "s_cusum": "slow creep in errors", "s_volume_z": "unusual number of messages",
        "log_count": "number of messages", "error_count": "number of errors", "warn_count": "number of warnings",
        "error_rate": "share of errors", "unique_templates": "kinds of message"}


@dataclass
class Judge:
    booster: lgb.Booster
    meta: dict
    X: pd.DataFrame | None = None          # features of the windows last scored
    contrib: np.ndarray | None = None      # per-feature push towards "real" (log-odds), same rows as X
    names: dict = field(default_factory=dict)


# --------------------------------------------------------------------------- features + labels
def _utc_ns(s: pd.Series) -> np.ndarray:
    return pd.to_datetime(s, utc=True).dt.tz_localize(None).to_numpy("datetime64[ns]")


def _counts(con, keys: pd.DataFrame, col: str) -> pd.DataFrame:
    """Lines per (service, window, template_id | level) for the given windows only."""
    con.register("judge_keys", keys[["service", "window_start"]].drop_duplicates())
    try:
        return con.execute(f"""
            WITH e AS (SELECT service, time_bucket(INTERVAL 5 MINUTE, ts) AS window_start, {col} AS k FROM v_events)
            SELECT e.service, e.window_start, e.k, count(*) AS n
            FROM e JOIN judge_keys USING (service, window_start) GROUP BY ALL""").df()
    finally:
        con.unregister("judge_keys")


def _wide(df: pd.DataFrame, cols: list[str], prefix: str) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(columns=[prefix + c for c in cols])
    w = df[df.k.isin(cols)].pivot_table(index=["service", "window_start"], columns="k", values="n", aggfunc="sum")
    return np.log1p(w.reindex(columns=cols)).add_prefix(prefix)


def features(con, cand: pd.DataFrame, meta: dict) -> pd.DataFrame:
    """One row per (service, window_start) of `cand`, columns in meta['columns'] order (built on first call)."""
    X = pd.DataFrame(index=pd.MultiIndex.from_frame(cand[["service", "window_start"]]))
    for c in SCORES + RATES:
        X[c] = cand[c].to_numpy(dtype=float)
    for c in COUNTS:
        X[c] = np.log1p(cand[c].to_numpy(dtype=float))
    X = X.join(_wide(_counts(con, cand, "template_id"), meta["vocab"], "t_"))
    X = X.join(_wide(_counts(con, cand, "level"), LEVELS, "lvl_"))
    for s in meta["services"]:
        X[f"svc_{s}"] = (X.index.get_level_values(0) == s).astype(float)
    X = X.fillna(0.0)
    if meta.get("columns"):
        X = X.reindex(columns=meta["columns"], fill_value=0.0)
    return X


def labels(con, cand: pd.DataFrame) -> np.ndarray:
    """1 if a labelled failure line falls from 30 min before to 65 min after the window (training only)."""
    lt = np.sort(_utc_ns(con.execute("SELECT ts FROM v_events WHERE label IS NOT NULL").df().ts))
    t = _utc_ns(cand.window_start)
    lo = np.searchsorted(lt, t - np.timedelta64(int(BEFORE.total_seconds()), "s"))
    hi = np.searchsorted(lt, t + np.timedelta64(int(AFTER.total_seconds()), "s"))
    return ((hi - lo) > 0).astype(int)


def training_windows(wm: pd.DataFrame, until: pd.Timestamp) -> pd.DataFrame:
    """Flagged windows the model may learn from: after the normal week, and early enough that their
    label look-ahead (65 min) never reaches `until`."""
    t = wm.window_start
    return wm[wm.flag & (t >= TRAIN_END) & (t < until - AFTER)]


# --------------------------------------------------------------------------- train / load / score
def train(con, wm: pd.DataFrame, until: pd.Timestamp = UNTIL, save: bool = True) -> Judge:
    tr = training_windows(wm, until)
    if len(tr) < 50:
        raise ValueError(f"only {len(tr)} flagged windows before {until}: not enough to train the judge")
    y = labels(con, tr)
    tc = _counts(con, tr, "template_id")
    vocab = sorted(tc.groupby("k").size().loc[lambda s: s >= MIN_TEMPLATE_WINDOWS].index)
    meta = dict(name="LightGBM trouble judge", vocab=vocab, services=sorted(wm.service.unique()), columns=None)
    X = features(con, tr, meta)
    meta["columns"] = list(X.columns)
    clf = lgb.LGBMClassifier(**PARAMS).fit(X, y)
    meta.update(
        trained_from=str(TRAIN_END), trained_until=str(until), threshold=THRESHOLD, params=PARAMS,
        windows=int(len(tr)), real_windows=int(y.sum()), features=len(meta["columns"]), message_types=len(vocab),
        created=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        top_features=_top_features(clf.booster_, con, meta))
    if save:
        MODEL.parent.mkdir(exist_ok=True)
        clf.booster_.save_model(str(MODEL))
        META.write_text(json.dumps(meta, indent=1, default=str), encoding="utf-8")
    return Judge(clf.booster_, meta)


def load() -> Judge | None:
    if not (MODEL.exists() and META.exists()):
        return None
    meta = json.loads(META.read_text(encoding="utf-8"))
    if meta.get("trained_until") != str(UNTIL):
        return None  # training cutoff changed: retrain
    return Judge(lgb.Booster(model_file=str(MODEL)), meta)


def get(con, wm: pd.DataFrame, as_of: pd.Timestamp | None = None) -> Judge:
    """The saved model, unless the run is 'as of' a date before its training cutoff: then a model trained
    only on windows before that date is built in memory, so a replay never peeks at the future."""
    if as_of is not None and as_of < UNTIL:
        return train(con, wm, until=as_of, save=False)
    return load() or train(con, wm)


def score(con, j: Judge, cand: pd.DataFrame) -> np.ndarray:
    """Chance each window is real trouble; keeps features + reasons on the Judge for evidence."""
    if cand.empty:
        j.X, j.contrib = pd.DataFrame(columns=j.meta["columns"]), np.zeros((0, len(j.meta["columns"])))
        return np.zeros(0)
    j.X = features(con, cand, j.meta)
    j.contrib = j.booster.predict(j.X, pred_contrib=True)[:, :-1]
    j.names = _names(con, j.meta)
    return j.booster.predict(j.X)


# --------------------------------------------------------------------------- explanations
def _names(con, meta: dict) -> dict:
    ids = [c[2:] for c in meta["columns"] if c.startswith("t_")]
    tmpl = dict(con.execute("SELECT template_id, any_value(template) FROM v_events WHERE template_id IN "
                            "(SELECT unnest(?)) GROUP BY 1", [ids]).fetchall()) if ids else {}
    out = {}
    for c in meta["columns"]:
        if c.startswith("t_"):
            out[c] = f'message "{tmpl.get(c[2:], c[2:])[:70]}"'
        elif c.startswith("lvl_"):
            out[c] = f"{c[4:]} lines"
        elif c.startswith("svc_"):
            out[c] = f"part is {c[4:]}"
        else:
            out[c] = NICE.get(c, c)
    return out


def _top_features(booster: lgb.Booster, con, meta: dict, k: int = 8) -> list[dict]:
    gain = booster.feature_importance("gain")
    names = _names(con, {**meta, "columns": booster.feature_name()})
    order = np.argsort(-gain)[:k]
    tot = gain.sum() or 1.0
    return [dict(feature=names[booster.feature_name()[i]], share=round(float(gain[i] / tot), 3)) for i in order]


def reasons(j: Judge, service: str, window_start, k: int = 3) -> list[tuple[str, float]]:
    """Top k features pushing this window towards (+) or away from (-) 'real trouble'."""
    try:
        i = j.X.index.get_loc((service, window_start))
    except KeyError:
        return []
    c = j.contrib[i]
    order = np.argsort(-np.abs(c))[:k]
    return [(j.names.get(j.meta["columns"][n], j.meta["columns"][n]), float(c[n])) for n in order if c[n] != 0]


def add_evidence(an: pd.DataFrame, ev: pd.DataFrame, wm: pd.DataFrame, j: Judge):
    """One 'model_judgement' proof item per judged episode: the chance, the verdict and the top 3 reasons."""
    from logpulse.detect.evidence import _cut, _eid

    until = pd.Timestamp(j.meta["trained_until"])
    sc = wm.dropna(subset=["p_real"])[["service", "window_start", "p_real"]]
    by_svc = {s: g for s, g in sc.groupby("service")}
    rows, ids = [], []
    for r in an.itertuples():
        extra, p = [], getattr(r, "p_real", None)
        g = by_svc.get(r.service)
        if p is not None and not pd.isna(p) and g is not None:
            g = g[(g.window_start >= r.start) & (g.window_start < r.end)]
            if len(g):
                top = g.loc[g.p_real.idxmax()]
                why = "; ".join(f"{n} ({'raises' if v > 0 else 'lowers'} it)"
                                for n, v in reasons(j, r.service, top.window_start))
                verdict = "real trouble, alarm raised" if p >= THRESHOLD else "probably harmless, kept quiet"
                txt = (f"ML model (LightGBM, learned from failures {TRAIN_END:%d %b} to "
                       f"{until - pd.Timedelta(days=1):%d %b %Y}) gives a {p:.0%} chance of real trouble at "
                       f"{top.window_start:%Y-%m-%d %H:%M} UTC (alarm needs {THRESHOLD:.0%}): {verdict}. "
                       f"Main reasons: {why or 'n/a'}.")
                eid = _eid(r.anomaly_id, "model_judgement", r.start)
                rows.append(dict(evidence_id=eid, anomaly_id=r.anomaly_id, kind="model_judgement",
                                 service=r.service, ts_start=r.start, ts_end=r.end, text=_cut(txt), event_ids=[],
                                 metric="p_real", before=THRESHOLD, after=float(p)))
                extra.append(eid)
        ids.append(list(r.evidence_ids) + extra)
    an = an.copy()
    an["evidence_ids"] = ids
    return (pd.concat([ev, pd.DataFrame(rows)], ignore_index=True) if rows else ev), an


def main() -> None:
    import sys

    from logpulse.detect.run import score_windows
    from logpulse.store.db import connect

    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    con = connect()
    wm = score_windows(con, None)
    fu = DET["fusion"]
    s = wm[SCORES]
    wm["flag"] = ((s >= fu["two_detector_score"]).sum(axis=1) >= 2) | (s.max(axis=1) >= fu["single_detector_score"]) \
        | (wm.s_new_template > 0)
    j = train(con, wm)
    m = j.meta
    print(f"trained on {m['windows']:,} flagged windows ({m['real_windows']:,} real) from "
          f"{m['trained_from'][:10]} to {m['trained_until'][:10]}; {m['features']} features, "
          f"{m['message_types']} message types -> {MODEL}")
    for f in m["top_features"]:
        print(f"  {f['share']:6.1%}  {f['feature']}")


if __name__ == "__main__":
    main()
