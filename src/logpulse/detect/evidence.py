"""Evidence for each anomaly episode: the ONLY text the LLM ever sees (<= 1500 chars each).

kinds:
  metric_delta   the number that fired: observed vs normal, with detectors
  log_snippet    top message types in the episode with counts and one real sample line each
  new_template   a message type never seen before, with its first time and hit count
"""
from __future__ import annotations

import hashlib

import pandas as pd

MAX_TEXT = 1500


def _eid(aid: str, kind: str, ts) -> str:
    return "ev_" + hashlib.sha1(f"{aid}|{kind}|{pd.Timestamp(ts).isoformat()}".encode()).hexdigest()[:10]


def _cut(s: str, n: int = MAX_TEXT) -> str:
    return s if len(s) <= n else s[: n - 1] + "…"


def top_templates(con, an: pd.DataFrame, train_end: pd.Timestamp, k: int = 5) -> pd.DataFrame:
    """Top k templates per episode (service episodes match their service; SYSTEM matches all)."""
    eps = an[["anomaly_id", "service", "start", "end"]]
    con.register("eps", eps)
    n_train = con.execute("SELECT count(DISTINCT window_start) FROM v_window_metrics WHERE window_start < ?",
                          [train_end.to_pydatetime()]).fetchall()[0][0] or 1
    df = con.execute(f"""
      WITH j AS (
        SELECT a.anomaly_id, e.template_id, any_value(e.template) AS template, count(*) AS n,
               arg_min(e.message, e.ts) AS sample, list(e.event_id ORDER BY e.ts)[1:3] AS ids,
               min(e.ts) AS first_ts, any_value(a.service) AS ep_service,
               epoch(any_value(a."end") - any_value(a.start)) / 300 AS n_windows
        FROM eps a JOIN v_events e
          ON (a.service = 'SYSTEM' OR e.service = a.service) AND e.ts >= a.start AND e.ts < a."end"
        GROUP BY 1, 2),
      ranked AS (SELECT *, row_number() OVER (PARTITION BY anomaly_id ORDER BY n DESC, template_id) AS rk FROM j),
      base_svc AS (SELECT service, template_id, count(*) / {n_train} AS pw
                   FROM v_events WHERE ts < ? GROUP BY 1, 2),
      base_all AS (SELECT template_id, sum(pw) AS pw FROM base_svc GROUP BY 1)
      SELECT r.*, coalesce(CASE WHEN r.ep_service = 'SYSTEM' THEN ba.pw ELSE bs.pw END, 0) * r.n_windows
               AS baseline_count
      FROM ranked r
      LEFT JOIN base_svc bs ON bs.template_id = r.template_id AND bs.service = r.ep_service
      LEFT JOIN base_all ba ON ba.template_id = r.template_id
      WHERE rk <= {k}
      ORDER BY anomaly_id, rk""", [train_end.to_pydatetime()]).df()
    con.unregister("eps")
    return df


def build_evidence(con, an: pd.DataFrame, new_templates: pd.DataFrame, train_end: pd.Timestamp):
    tt = top_templates(con, an, train_end)
    by_ep = {aid: g for aid, g in tt.groupby("anomaly_id")}
    ev_rows, ev_ids, tops = [], [], []
    for r in an.itertuples():
        ids = []
        g = by_ep.get(r.anomaly_id)
        tops.append([] if g is None else [
            dict(template_id=t.template_id, template=t.template[:300], count=int(t.n),
                 baseline_count=round(float(t.baseline_count), 2)) for t in g.itertuples()])

        # 1. the number that fired
        exp = f"{r.expected:.4g}" if r.expected else "≈0"
        txt = (f"{r.service}: {r.metric} was {r.observed:.4g} vs normal {exp} for this hour " +
               (f"({r.delta_pct:+.0f}%) " if r.expected else "") + f"between {r.start:%Y-%m-%d %H:%M} and {r.end:%H:%M} UTC, "
               f"lasting {r.persistence_windows} five-minute windows. Detectors: {', '.join(r.detectors)}. "
               f"Signal: {r.signal_type}, score {r.score:.2f}.")
        eid = _eid(r.anomaly_id, "metric_delta", r.start)
        ev_rows.append(dict(evidence_id=eid, anomaly_id=r.anomaly_id, kind="metric_delta", service=r.service,
                            ts_start=r.start, ts_end=r.end, text=_cut(txt), event_ids=[], metric=r.metric,
                            before=float(r.expected), after=float(r.observed)))
        ids.append(eid)

        # 2. what the logs said (active episodes only; suppressed ones keep the number only)
        if g is not None and r.status == "active":
            lines = [f"Top message types in {r.service} {r.start:%Y-%m-%d %H:%M}–{r.end:%H:%M} UTC:"]
            for t in g.head(3).itertuples():
                lines.append(f"- {int(t.n):,}x (normal ≈{t.baseline_count:.1f}) {t.template[:160]}")
                lines.append(f"  e.g. \"{str(t.sample)[:200]}\"")
            eid = _eid(r.anomaly_id, "log_snippet", r.start)
            ev_rows.append(dict(evidence_id=eid, anomaly_id=r.anomaly_id, kind="log_snippet", service=r.service,
                                ts_start=r.start, ts_end=r.end, text=_cut("\n".join(lines)),
                                event_ids=[i for t in g.head(3).itertuples() for i in list(t.ids)][:9],
                                metric=None, before=None, after=None))
            ids.append(eid)

        # 3. never-seen-before message types that started inside this episode
        if not new_templates.empty and r.status == "active":
            m = new_templates[(new_templates.window_start >= r.start) & (new_templates.window_start < r.end)
                              & ((new_templates.service == r.service) | (r.service == "SYSTEM"))]
            if len(m):
                txt = "Message types never seen before:\n" + "\n".join(
                    f"- first at {w:%Y-%m-%d %H:%M} UTC in {s}, {int(n)} times in its first hour: {t[:200]}"
                    for s, w, t, n in m[["service", "window_start", "template", "hits"]].head(5).itertuples(index=False))
                eid = _eid(r.anomaly_id, "new_template", r.start)
                ev_rows.append(dict(evidence_id=eid, anomaly_id=r.anomaly_id, kind="new_template", service=r.service,
                                    ts_start=r.start, ts_end=r.end, text=_cut(txt), event_ids=[],
                                    metric="new_template_count", before=0.0, after=float(len(m))))
                ids.append(eid)
        ev_ids.append(ids)

    an = an.copy()
    an["evidence_ids"] = ev_ids
    an["top_templates"] = tops
    return pd.DataFrame(ev_rows), an
