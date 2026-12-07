"""Score the detector against the BGL labels, and against a simple static rule.

Real failures = labelled alert lines grouped by a 30-minute gap (>= MIN_ALERTS lines), after train_end.
  caught       a high/medium active alarm starts between 60 min before the failure and its end
  lead time    failure start minus the first high/medium alarm within LOOKBACK before it (any service)
  false alarm  a high/medium active alarm with no labelled alert line from 30 min before it to 60 min after it
Static rule    raw error_count above its baseline p99 for that service (no hour-of-day, no voting).

Labels are used here and to train the ML trouble judge (detect/judge.py) on Jun 11 - Aug 31 only.
held_out = the months after judge.train_until (Sep - Jan): the fair test, never seen in training.
spotters_alone = the old window-count rule without the judge (rebuilt from the same episodes).
  uv run python -m logpulse.eval.validate
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import yaml

from logpulse.detect import judge
from logpulse.store.db import connect

INC = yaml.safe_load(Path("configs/incidents.yaml").read_text())
TRAIN_END = pd.Timestamp(INC["baseline"]["train_end"])
MIN_ALERTS = 100
LOOKBACK = pd.Timedelta(hours=12)
RECALL_BEFORE = pd.Timedelta(minutes=60)
WIN = pd.Timedelta(minutes=5)


def real_failures(con) -> pd.DataFrame:
    return con.execute(f"""
      WITH a AS (SELECT ts FROM v_events WHERE label IS NOT NULL AND ts >= ?),
      g AS (SELECT ts, CASE WHEN ts - lag(ts) OVER (ORDER BY ts) > INTERVAL 30 MINUTE THEN 1 ELSE 0 END AS brk FROM a),
      e AS (SELECT ts, sum(brk) OVER (ORDER BY ts) AS ep FROM g)
      SELECT min(ts) AS start, max(ts) AS "end", count(*) AS alert_lines FROM e GROUP BY ep
      HAVING count(*) >= {MIN_ALERTS} ORDER BY start""", [TRAIN_END.to_pydatetime()]).df()


def static_alarms(con) -> pd.DataFrame:
    w = con.execute("""
      WITH p AS (SELECT service, quantile_cont(error_count, 0.99) AS p99 FROM v_window_metrics
                 WHERE window_size = '5m' AND window_start < ? GROUP BY 1)
      SELECT w.service, w.window_start FROM v_window_metrics w JOIN p USING (service)
      WHERE w.window_size = '5m' AND w.window_start >= ? AND w.error_count > p.p99
      ORDER BY 1, 2""", [TRAIN_END.to_pydatetime()] * 2).df()
    new = (w.service != w.service.shift()) | (w.window_start - w.window_start.shift() > 2 * WIN)
    w["ep"] = new.cumsum()
    return w.groupby("ep").agg(service=("service", "first"), start=("window_start", "min"),
                               end=("window_start", "max")).assign(end=lambda d: d.end + WIN)


def score(alarms: pd.DataFrame, fails: pd.DataFrame, label_ts: pd.Series, days: float) -> dict:
    alarms = alarms.sort_values("start")
    caught, early, leads = 0, 0, []
    for f in fails.itertuples():
        # caught: an alarm is on at some point from 60 min before the failure to its end
        on = alarms[(alarms.start <= f.end) & (alarms.end >= f.start - RECALL_BEFORE)]
        caught += len(on) > 0
        # warned early: an alarm STARTED in the 60 min before the failure began
        pre = alarms[(alarms.start >= f.start - RECALL_BEFORE) & (alarms.start < f.start)]
        if len(pre):
            early += 1
            leads.append((f.start - pre.start.min()).total_seconds() / 60)
    lt = label_ts.sort_values().to_numpy()
    import numpy as np
    lo = np.searchsorted(lt, (alarms.start - pd.Timedelta(minutes=30)).to_numpy())
    hi = np.searchsorted(lt, (alarms.end + pd.Timedelta(minutes=60)).to_numpy())
    false = int(((hi - lo) == 0).sum())
    return dict(alarms=int(len(alarms)), failures=int(len(fails)), caught=int(caught),
                recall=round(caught / max(len(fails), 1), 3),
                warned_early=int(early), median_lead_min=round(float(np.median(leads)), 1) if leads else 0.0,
                false_alarms=false, false_alarms_per_day=round(false / days, 2),
                precision=round(1 - false / max(len(alarms), 1), 3))


def incident_report(an: pd.DataFrame, con) -> list[dict]:
    out = []
    for inc in INC["incidents"]:
        s, e = pd.Timestamp(inc["start"]), pd.Timestamp(inc["end"])
        svcs = set(inc["services"]) | {"SYSTEM"}
        w = an[(an.status == "active") & an.service.isin(svcs) & (an.start >= s - LOOKBACK) & (an.start <= e)]
        hm = w[w.severity.isin(["high", "medium"])]
        first_by_signal = (w.sort_values("start").groupby("signal_type").first().reset_index()
                           [["signal_type", "service", "start", "severity", "anomaly_id"]])
        first_by_signal["minutes_before_start"] = ((s - first_by_signal.start).dt.total_seconds() / 60).round(1)
        out.append(dict(
            id=inc["id"], start=str(s), end=str(e), services=inc["services"],
            caught=bool(len(hm[(hm.start >= s - RECALL_BEFORE)])),
            first_alarm=str(hm.start.min()) if len(hm) else None,
            lead_time_min=round((s - hm.start.min()).total_seconds() / 60, 1) if len(hm) else None,
            first_signal_by_type=first_by_signal.assign(start=first_by_signal.start.astype(str)).to_dict("records")))
    return out


def model_report(con) -> dict:
    meta = judge.load()
    if meta is None:
        return {}
    m = {k: meta.meta[k] for k in ("name", "trained_from", "trained_until", "windows", "real_windows",
                                    "features", "message_types", "top_features")}
    m["threshold"] = judge.THRESHOLD
    ws = pd.read_parquet("data/gold/window_scores.parquet")
    if "p_real" in ws:
        from sklearn.metrics import roc_auc_score
        t = ws.dropna(subset=["p_real"])
        t = t[t.window_start >= judge.UNTIL]
        y = judge.labels(con, t)
        m["held_out_windows"] = int(len(t))
        m["held_out_auc"] = round(float(roc_auc_score(y, t.p_real)), 3) if 0 < y.sum() < len(y) else None
    return m


def main() -> None:
    con = connect()
    an = pd.read_parquet("data/gold/anomalies.parquet")
    fails = real_failures(con)
    label_ts = con.execute("SELECT ts FROM v_events WHERE label IS NOT NULL").df().ts
    span = con.execute("SELECT max(ts) FROM v_events").fetchall()[0][0]
    days = (pd.Timestamp(span) - TRAIN_END).total_seconds() / 86400
    hm = an.severity.isin(["high", "medium"])
    ours = an[(an.status == "active") & hm]
    new_t = an.detectors.apply(lambda d: "new_template" in list(d))
    spot = an[an.status.isin(["active", "suppressed_model"]) & hm &
              ((an.persistence_windows >= 2) | new_t | (an.service == "SYSTEM"))]
    static = static_alarms(con)
    cut = judge.UNTIL
    hdays = (pd.Timestamp(span) - cut).total_seconds() / 86400
    after = lambda d: d[d.start >= cut]
    report = dict(
        period=f"{TRAIN_END} → {span}", days=round(days, 1), real_failures=len(fails),
        ours=score(ours, fails, label_ts, days),
        spotters_alone=score(spot, fails, label_ts, days),
        static_rule=score(static, fails, label_ts, days),
        held_out=dict(period=f"{cut} → {span}", days=round(hdays, 1), real_failures=len(after(fails)),
                      ours=score(after(ours), after(fails), label_ts, hdays),
                      spotters_alone=score(after(spot), after(fails), label_ts, hdays),
                      static_rule=score(after(static), after(fails), label_ts, hdays)),
        model=model_report(con),
        suppressed_periodic=int((an.status == "suppressed_periodic").sum()),
        suppressed_model=int((an.status == "suppressed_model").sum()),
        incidents=incident_report(an, con))
    Path("reports").mkdir(exist_ok=True)
    Path("reports/validation.json").write_text(json.dumps(report, indent=2, default=str))
    print(json.dumps({k: v for k, v in report.items() if k != "incidents"}, indent=2, default=str))
    for i in report["incidents"]:
        print(f"\n{i['id']} {i['start']}  caught={i['caught']}  lead={i['lead_time_min']} min  first={i['first_alarm']}")
        for f in i["first_signal_by_type"]:
            print(f"   {f['signal_type']:<14} {f['service']:<9} {f['severity']:<6} {f['minutes_before_start']:>8} min before")


if __name__ == "__main__":
    main()
