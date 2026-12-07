"""window_metrics -> data/gold/anomalies.parquet + evidence.parquet

Detectors (each turned into a 0-1 score by its percentile over the baseline period, before train_end):
  seasonal_z    error_rate vs the median/MAD for that service at that hour of day
  poisson_tail  error_count vs the expected count for that service at that hour (sparse counts)
  cusum         slow upward drift of the error z-score
  volume_z      log_count far above normal for that hour (volume spike)
  silence       whole system much quieter than normal over the last 6 hours (volume drop)
  new_template  a message type seen for the first time ever, with >= 3 hits in its first hour

A window is flagged when >= 2 detectors score >= 0.98, or one scores >= 0.999, or a new template appears.
Flagged windows are merged per service into episodes (gap of 1 window allowed).
ML trouble judge (detect/judge.py, LightGBM trained only on Jun 11 - Aug 31 failures) then gives every flagged
window a chance of being real trouble (p_real). An episode raises the alarm if p_real >= judge.threshold, even
a one-window burst; an episode the window-count rule would have kept but the model doubts becomes
suppressed_model (visible, no alarm). With judge.enabled false, the old window-count rule decides.
Windows a static p99 threshold on raw error_count would flag but we do not are kept as
suppressed_periodic episodes: the false-positive story for the demo.

  uv run python -m logpulse.detect.run [--as-of 2005-09-01T00:00:00Z]
"""
from __future__ import annotations

import argparse
import hashlib
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
import yaml
from scipy.stats import poisson

from logpulse.detect import judge
from logpulse.detect.evidence import build_evidence
from logpulse.schemas import SCHEMA_VERSION
from logpulse.store.db import connect

DET = yaml.safe_load(Path("configs/detection.yaml").read_text())
TRAIN_END = pd.Timestamp(yaml.safe_load(Path("configs/incidents.yaml").read_text())["baseline"]["train_end"])
WIN = pd.Timedelta(minutes=5)
SIGNAL = {"seasonal_z": "error_spike", "poisson_tail": "error_spike", "cusum": "error_drift",
          "volume_z": "volume_spike", "silence": "volume_drop", "new_template": "new_template"}
METRIC = {"seasonal_z": "error_rate", "poisson_tail": "error_count", "cusum": "error_rate",
          "volume_z": "log_count", "silence": "log_count_6h", "new_template": "new_template_count"}
ERROR_DETS = ["seasonal_z", "poisson_tail", "cusum"]


def h(s: str, n: int) -> str:
    return hashlib.sha1(s.encode()).hexdigest()[:n]


def mad(x: pd.Series) -> float:
    x = x.to_numpy()
    return float(np.median(np.abs(x - np.median(x)))) if len(x) else 0.0


def pct_score(values: np.ndarray, baseline: np.ndarray) -> np.ndarray:
    """Share of baseline values strictly below each value (1.0 = beyond everything seen in the baseline)."""
    base = np.sort(baseline[np.isfinite(baseline)])
    if len(base) == 0:
        return np.zeros(len(values))
    return np.searchsorted(base, np.nan_to_num(values, nan=-np.inf), side="left") / len(base)


def cusum(z: np.ndarray, k: float, hh: float) -> np.ndarray:
    """One-sided CUSUM. Capped at 2h so one burst cannot keep the alarm on for days."""
    s, out, cap = 0.0, np.zeros(len(z)), 2 * hh
    for i, x in enumerate(z):
        s = min(cap, max(0.0, s + x - k))
        out[i] = s
    return out


# --------------------------------------------------------------------------- per-window scores
def score_windows(con, as_of: pd.Timestamp | None) -> pd.DataFrame:
    q = "SELECT * FROM v_window_metrics WHERE window_size = '5m'"
    wm = con.execute(q + (" AND window_start < ?" if as_of is not None else ""),
                     [as_of.to_pydatetime()] if as_of is not None else []).df()
    wm = wm.sort_values(["service", "window_start"]).reset_index(drop=True)
    wm["hod"] = wm.window_start.dt.hour
    train = wm[wm.window_start < TRAIN_END]
    min_lines = DET["min_log_lines"]

    # seasonal baselines per service x hour-of-day, learned only before train_end
    b = train.groupby(["service", "hod"]).agg(
        err_med=("error_rate", "median"), err_mad=("error_rate", mad),
        vol_med=("log_count", "median"), vol_mad=("log_count", mad),
        lam=("error_count", "mean")).reset_index()
    wm = wm.merge(b, on=["service", "hod"], how="left").fillna({"err_med": 0, "err_mad": 0, "vol_med": 0,
                                                                "vol_mad": 0, "lam": 0})
    active = wm.log_count >= min_lines
    f = DET["floors"]
    wm["z_err"] = np.where(active, (wm.error_rate - wm.err_med) / np.maximum(1.4826 * wm.err_mad, f["error_rate"]), 0.0)
    wm["z_vol"] = (wm.log_count - wm.vol_med) / np.maximum(1.4826 * wm.vol_mad, f["log_count"])
    wm["pois"] = -np.log10(np.clip(poisson.sf(wm.error_count - 1, np.maximum(wm.lam, 0.5)), 1e-300, 1.0))
    wm.loc[wm.error_count == 0, "pois"] = 0.0
    k, hh = DET["cusum"]["k"], DET["cusum"]["h"]
    wm["cusum"] = np.concatenate([cusum(np.clip(g.z_err.to_numpy(), -3, 6), k, hh)
                                  for _, g in wm.groupby("service", sort=False)])

    base_mask = (wm.window_start < TRAIN_END).to_numpy()
    base_active = base_mask & active.to_numpy()
    wm["s_seasonal_z"] = pct_score(wm.z_err.to_numpy(), wm.z_err.to_numpy()[base_active]) * active
    wm["s_poisson_tail"] = pct_score(wm.pois.to_numpy(), wm.pois.to_numpy()[base_active]) * (wm.error_count > 0)
    wm["s_cusum"] = pct_score(wm.cusum.to_numpy(), wm.cusum.to_numpy()[base_mask]) * (wm.cusum > hh)
    wm["s_volume_z"] = pct_score(wm.z_vol.to_numpy(), wm.z_vol.to_numpy()[base_mask]) * (wm.z_vol > 0)

    # first-ever appearance of a message type (>= min_hits in its first hour), after train_end
    nt = con.execute(f"""
        WITH first AS (SELECT template_id, min(ts) AS t0 FROM v_events GROUP BY 1)
        SELECT e.service, time_bucket(INTERVAL 5 MINUTE, f.t0) AS window_start, e.template_id,
               any_value(e.template) AS template, count(*) AS hits
        FROM v_events e JOIN first f USING (template_id)
        WHERE e.ts < f.t0 + INTERVAL 1 HOUR AND f.t0 >= ?
        GROUP BY ALL HAVING count(*) >= {DET["new_template"]["min_hits"]}""", [TRAIN_END.to_pydatetime()]).df()
    if as_of is not None:
        nt = nt[nt.window_start < as_of]
    nt_flag = nt.groupby(["service", "window_start"]).size().rename("n_new").reset_index()
    wm = wm.merge(nt_flag, on=["service", "window_start"], how="left").fillna({"n_new": 0})
    wm["s_new_template"] = (wm.n_new > 0).astype(float)
    wm.attrs["new_templates"] = nt
    return wm


def score_silence(wm: pd.DataFrame) -> pd.DataFrame:
    """System-wide 6-hour log volume vs normal for that hour of day (low = suspicious silence)."""
    sysw = wm.groupby("window_start", as_index=False).log_count.sum().sort_values("window_start")
    sysw["vol6h"] = sysw.log_count.rolling(72, min_periods=72).sum()
    sysw["hod"] = sysw.window_start.dt.hour
    train = sysw[sysw.window_start < TRAIN_END].dropna()
    b = train.groupby("hod").vol6h.agg(med="median", mad=mad).reset_index()
    sysw = sysw.merge(b, on="hod", how="left")
    # how many times quieter than normal for this hour (log10 ratio); MAD is useless here because
    # normal volume swings by thousands of lines
    sysw["z_quiet"] = np.log10((sysw.med + 10) / (sysw.vol6h + 10))
    base = sysw.loc[sysw.window_start < TRAIN_END, "z_quiet"].to_numpy()
    sysw["s_silence"] = pct_score(sysw.z_quiet.to_numpy(), base) * (sysw.z_quiet > 0)
    return sysw


# --------------------------------------------------------------------------- episodes
def merge_runs(df: pd.DataFrame, flag_col: str, gap_windows: int) -> pd.DataFrame:
    """Give consecutive flagged windows (per service, gap <= gap_windows) one episode number."""
    f = df[df[flag_col]].sort_values(["service", "window_start"]).copy()
    if f.empty:
        f["ep"] = []
        return f
    new = (f.service != f.service.shift()) | (f.window_start - f.window_start.shift() > WIN * (gap_windows + 1))
    f["ep"] = new.cumsum()
    return f


def episode_rows(f: pd.DataFrame, dets: list[str], status_fn, judged: bool = False) -> list[dict]:
    rows = []
    fu = DET["fusion"]
    for _, g in f.groupby("ep"):
        svc = g.service.iloc[0]
        maxes = {d: float(g[f"s_{d}"].max()) for d in dets if f"s_{d}" in g}
        fired = sorted([d for d, v in maxes.items() if v >= fu["two_detector_score"] or (d == "new_template" and v > 0)],
                       key=lambda d: -maxes[d])
        has_new = maxes.get("new_template", 0) > 0
        # sensitivity knob (configs/detection.yaml): catch_all keeps one-window bursts that >= 2 detectors
        # agree on (BGL failures often fit in one window); careful requires 2 windows (fewer false alarms)
        strong = DET.get("sensitivity", "careful") == "catch_all" and \
            sum(maxes.get(d, 0) >= fu["two_detector_score"] for d in ERROR_DETS + ["volume_z"]) >= 2
        # persistence rule, except short bursts that >= 2 detectors agree on (BGL failures often
        # fit inside one 5-minute window); a lone extreme detector still needs 2 windows
        old_keep = len(g) >= fu["min_episode_windows"] or has_new or strong
        # ML judge: a short burst is kept when the model says real trouble; one the rule above kept but the
        # model doubts stays visible as suppressed_model
        p = float(g["p_real"].max()) if judged and "p_real" in g and g["p_real"].notna().any() else None
        if not old_keep and (p is None or p < judge.THRESHOLD):
            continue
        top = sorted(maxes.values(), reverse=True)
        score = round(min(1.0, 0.6 * top[0] + 0.4 * float(np.mean(top[:2]))), 4)
        err_fired = [d for d in ERROR_DETS if d in fired]
        lead = err_fired[0] if err_fired else (fired[0] if fired else max(maxes, key=maxes.get))
        signal = SIGNAL[lead]
        if signal == "error_drift" and len(g) < 6:  # under 30 minutes is a burst, not a slow creep
            signal = "error_spike"
        col = {"seasonal_z": "s_seasonal_z", "poisson_tail": "s_poisson_tail", "cusum": "s_cusum",
               "volume_z": "s_volume_z", "silence": "s_silence", "new_template": "s_new_template"}[lead]
        peak = g.loc[g[col].idxmax()]
        metric = METRIC[lead]
        observed, expected = {
            "error_rate": (peak.get("error_rate", 0), peak.get("err_med", 0)),
            "error_count": (peak.get("error_count", 0), peak.get("lam", 0)),
            "log_count": (peak.get("log_count", 0), peak.get("vol_med", 0)),
            "log_count_6h": (peak.get("vol6h", 0), peak.get("med", 0)),
            "new_template_count": (g.n_new.sum() if "n_new" in g else 0, 0.0),
        }[metric]
        observed, expected = float(np.nan_to_num(observed)), float(np.nan_to_num(expected))
        if signal in ("error_spike", "error_drift"):
            sev = "high" if score >= DET["severity"]["high"] else "medium" if score >= DET["severity"]["medium"] else "low"
        elif signal == "volume_drop":
            sev = "medium" if score >= DET["severity"]["medium"] else "low"
        else:  # volume spike with steady error rate, or a new message type on its own
            sev = "low"
        start = g.window_start.min()
        aid = h(f"{svc}|{signal}|{start.isoformat()}", 12)
        status = status_fn(g)
        if p is not None and p < judge.THRESHOLD and status == "active":
            status = "suppressed_model"
        rows.append(dict(
            anomaly_id=aid, service=svc, signal_type=signal, detectors=fired or [lead],
            start=start, end=g.window_start.max() + WIN, peak_ts=peak.window_start, window_size="5m",
            persistence_windows=int(len(g)), score=score, severity=sev, status=status,
            metric=metric, observed=observed, expected=expected,
            delta_pct=round((observed - expected) / max(abs(expected), 1e-9) * 100, 1) if expected else 0.0,
            robust_z=float(np.nan_to_num(peak.get("z_err", peak.get("z_quiet", np.nan)), nan=0.0)) or None,
            slope_per_hour=None, top_templates=[], co_anomalous_services=[], evidence_ids=[],
            p_real=None if p is None else round(p, 4), schema_version=SCHEMA_VERSION))
    return rows


def detect(as_of: datetime | None = None, window_size: str = "5m", write: bool = True) -> pd.DataFrame:
    """Score windows, build episodes + evidence, write gold tables. Returns the anomalies frame.
    Rows validate against schemas.Anomaly (checked by tests/test_contract.py)."""
    as_of = pd.Timestamp(as_of) if as_of is not None else None
    con = connect()
    wm = score_windows(con, as_of)
    fu = DET["fusion"]
    dets = ["seasonal_z", "poisson_tail", "cusum", "volume_z", "new_template"]
    s = wm[[f"s_{d}" for d in dets[:4]]]
    votes = (s >= fu["two_detector_score"]).sum(axis=1)
    wm["flag"] = (votes >= 2) | (s.max(axis=1) >= fu["single_detector_score"]) | (wm.s_new_template > 0)
    wm = wm[wm.window_start >= TRAIN_END].copy()  # only report after the baseline period
    min_lines = DET["min_log_lines"]
    jud = None
    if DET.get("judge", {}).get("enabled"):
        jud = judge.get(con, wm, as_of)  # saved model; retrained in memory if as_of is before its cutoff
        wm["p_real"] = np.nan
        fl = wm.flag.to_numpy()
        wm.loc[fl, "p_real"] = judge.score(con, jud, wm[fl])

    def status(g):
        err_only = (g.s_new_template == 0).all() and (g.s_volume_z < fu["two_detector_score"]).all()
        return "suppressed_low_volume" if err_only and (g.log_count < min_lines).all() else "active"

    rows = episode_rows(merge_runs(wm, "flag", fu["max_gap_windows"]), dets, status, judged=jud is not None)

    # system-wide silence (needs the baseline period too, so it reloads the plain counts)
    sysw = score_silence(load_counts(con, as_of))
    sysw = sysw[sysw.window_start >= TRAIN_END].assign(service="SYSTEM")
    sysw["flag"] = sysw.s_silence >= fu["single_detector_score"]
    rows += episode_rows(merge_runs(sysw, "flag", 2), ["silence"], lambda g: "active")

    # static p99 threshold on raw error_count: what it fires that we do not -> suppressed_periodic
    p99 = static_p99(con)
    wm = wm.merge(p99, on="service", how="left").fillna({"p99": np.inf})
    wm["static"] = (wm.error_count > wm.p99) & ~wm.flag
    sup = episode_rows(merge_runs(wm, "static", fu["max_gap_windows"]), dets, lambda g: "suppressed_periodic")
    for r in sup:
        r["anomaly_id"] = h(f"{r['service']}|static|{r['start'].isoformat()}", 12)
        r["detectors"] = ["static_p99"]
        r["severity"] = "low"
    rows += sup

    an = pd.DataFrame(rows)
    an = add_co_anomalous(an)
    ev, an = build_evidence(con, an, wm.attrs.get("new_templates", pd.DataFrame()), TRAIN_END)
    if jud is not None:
        ev, an = judge.add_evidence(an, ev, wm, jud)
    if write:
        Path("data/gold").mkdir(parents=True, exist_ok=True)
        an.to_parquet("data/gold/anomalies.parquet", index=False)
        ev.to_parquet("data/gold/evidence.parquet", index=False)
        wm[["window_start", "service", "s_seasonal_z", "s_poisson_tail", "s_cusum", "s_volume_z",
            "s_new_template", "z_err", "z_vol", "flag", "static"] + (["p_real"] if "p_real" in wm else [])
           ].to_parquet("data/gold/window_scores.parquet", index=False)
        sysw[["window_start", "vol6h", "med", "z_quiet", "s_silence"]].to_parquet("data/gold/silence.parquet", index=False)
    return an


def load_counts(con, as_of) -> pd.DataFrame:
    q = "SELECT window_start, service, log_count FROM v_window_metrics WHERE window_size = '5m'"
    return con.execute(q + (" AND window_start < ?" if as_of is not None else ""),
                       [as_of.to_pydatetime()] if as_of is not None else []).df()


def static_p99(con) -> pd.DataFrame:
    return con.execute("""SELECT service, quantile_cont(error_count, 0.99) AS p99 FROM v_window_metrics
                          WHERE window_size = '5m' AND window_start < ? GROUP BY 1""",
                       [TRAIN_END.to_pydatetime()]).df()


def add_co_anomalous(an: pd.DataFrame) -> pd.DataFrame:
    act = an[an.status == "active"][["anomaly_id", "service", "start", "end"]]
    co = []
    for r in an.itertuples():
        lo, hi = r.start - 2 * WIN, r.end + 2 * WIN
        m = act[(act.service != r.service) & (act.start < hi) & (act.end > lo)]
        co.append(sorted(m.service.unique().tolist()))
    an["co_anomalous_services"] = co
    return an


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--as-of", default=None)
    args = ap.parse_args()
    an = detect(args.as_of)
    print(f"episodes: {len(an):,}")
    print(an.groupby(["status", "severity"]).size().to_string())
    print(an[an.status == "active"].groupby("signal_type").size().to_string())


if __name__ == "__main__":
    main()
