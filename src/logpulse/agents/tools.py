"""Read-only, bounded tools shared by every agent (Day 1 Log Analyst; Day 2 Correlator + Advisor).

Each tool returns plain JSON-able data. to_json_truncated() caps every result at 4000 chars.
The agent never sees raw logs except sample_logs (<= 5 lines, 300 chars each) and evidence text.
"""
from __future__ import annotations

import json
from datetime import datetime

import pandas as pd

from logpulse.store.db import connect

_con = None
MAX_CHARS = 4000


def con():
    global _con
    if _con is None:
        _con = connect()
    return _con


def _ts(x) -> datetime:
    return pd.Timestamp(x).tz_convert("UTC").to_pydatetime() if pd.Timestamp(x).tzinfo else \
        pd.Timestamp(x).tz_localize("UTC").to_pydatetime()


def _rows(sql: str, params: list | None = None) -> list[dict]:
    df = con().execute(sql, params or []).df()
    for c in df.columns:
        if pd.api.types.is_datetime64_any_dtype(df[c]):
            df[c] = df[c].dt.strftime("%Y-%m-%d %H:%M UTC")
    return json.loads(df.to_json(orient="records", default_handler=str))


def to_json_truncated(obj, max_chars: int = MAX_CHARS) -> str:
    s = json.dumps(obj, default=str)
    return s if len(s) <= max_chars else s[: max_chars - 40] + ' ... [truncated to 4000 chars]"'


# ------------------------------------------------------------------ tools
ANOM_COLS = ("anomaly_id, service, signal_type, detectors, start, \"end\", peak_ts, persistence_windows, "
             "round(score, 3) AS score, round(p_real, 3) AS p_real, severity, status, metric, observed, expected, "
             "delta_pct, co_anomalous_services")


def list_anomalies(start: str | None = None, end: str | None = None, service: str | None = None,
                   min_score: float = 0.7, limit: int = 20) -> list[dict]:
    q, p = f"SELECT {ANOM_COLS} FROM v_anomalies WHERE score >= ? AND status = 'active'", [min_score]
    if start:
        q += " AND \"end\" >= ?"; p.append(_ts(start))
    if end:
        q += " AND start <= ?"; p.append(_ts(end))
    if service:
        q += " AND service = ?"; p.append(service)
    return _rows(q + " ORDER BY score DESC, start LIMIT ?", p + [min(int(limit), 20)])


def get_anomaly(anomaly_id: str) -> dict:
    r = _rows(f"SELECT {ANOM_COLS}, top_templates, evidence_ids FROM v_anomalies WHERE anomaly_id = ?", [anomaly_id])
    return r[0] if r else {"error": f"no anomaly {anomaly_id}"}


def get_evidence(anomaly_id: str, limit: int = 5) -> list[dict]:
    return _rows("""SELECT evidence_id, kind, service, ts_start, ts_end, text, metric, before, after
                    FROM v_evidence WHERE anomaly_id = ? ORDER BY kind LIMIT ?""", [anomaly_id, min(int(limit), 5)])


def metric_series(service: str, metric: str, start: str, end: str) -> dict:
    allowed = {"error_rate", "error_count", "log_count", "warn_count", "unique_templates", "new_template_count"}
    if metric not in allowed:
        return {"error": f"metric must be one of {sorted(allowed)}"}
    df = con().execute(f"""SELECT window_start, {metric} AS value FROM v_window_metrics
                           WHERE service = ? AND window_size = '5m' AND window_start BETWEEN ? AND ?
                           ORDER BY window_start""", [service, _ts(start), _ts(end)]).df()
    if len(df) > 60:  # downsample to <= 60 points, keeping the max of each bucket so spikes survive
        step = -(-len(df) // 60)
        df = df.groupby(df.index // step).agg(window_start=("window_start", "first"), value=("value", "max"))
    base = con().execute(f"""SELECT median({metric}) FROM v_window_metrics WHERE service = ? AND window_size = '5m'
                             AND window_start < (SELECT min(start) FROM v_anomalies)""", [service]).fetchall()[0][0]
    return {"service": service, "metric": metric, "baseline_median": base,
            "points": [[t.strftime("%m-%d %H:%M"), round(float(v), 4)] for t, v in zip(df.window_start, df.value)]}


def template_diff(service: str, start: str, end: str, k: int = 10) -> list[dict]:
    return _rows("""
      WITH now AS (SELECT template_id, any_value(template) AS template, count(*) AS n FROM v_events
                   WHERE service = ? AND ts BETWEEN ? AND ? GROUP BY 1),
           span AS (SELECT epoch(?::TIMESTAMPTZ - ?::TIMESTAMPTZ) / 300 AS w),
           first AS (SELECT template_id, min(ts) AS t0 FROM v_events GROUP BY 1),
           base AS (SELECT template_id, count(*) / (SELECT greatest(count(DISTINCT window_start), 1)
                      FROM v_window_metrics WHERE window_start < (SELECT min(start) FROM v_anomalies)) AS per_w
                    FROM v_events WHERE service = ? AND ts < (SELECT min(start) FROM v_anomalies) GROUP BY 1)
      SELECT now.template_id, left(now.template, 160) AS template, now.n AS count,
             round(coalesce(base.per_w, 0) * greatest((SELECT w FROM span), 1), 2) AS baseline_count,
             round(now.n / greatest(coalesce(base.per_w, 0) * greatest((SELECT w FROM span), 1), 0.5), 1) AS ratio,
             first.t0 >= ? AS is_new
      FROM now LEFT JOIN base USING (template_id) LEFT JOIN first USING (template_id)
      ORDER BY now.n DESC LIMIT ?""",
                 [service, _ts(start), _ts(end), _ts(end), _ts(start), service, _ts(start), min(int(k), 10)])


def sample_logs(template_id: str, start: str, end: str, n: int = 5) -> list[dict]:
    return _rows("""SELECT event_id, ts, service, host, level, left(message, 300) AS message FROM v_events
                    WHERE template_id = ? AND ts BETWEEN ? AND ? ORDER BY ts LIMIT ?""",
                 [template_id, _ts(start), _ts(end), min(int(n), 5)])


def concurrent_anomalies(start: str, end: str) -> list[dict]:
    return _rows("""SELECT anomaly_id, service, signal_type, start, "end", severity, round(score, 3) AS score
                    FROM v_anomalies WHERE status = 'active' AND start <= ? AND "end" >= ?
                    ORDER BY start LIMIT 20""", [_ts(end), _ts(start)])


TOOLS = {f.__name__: f for f in [list_anomalies, get_anomaly, get_evidence, metric_series, template_diff,
                                 sample_logs, concurrent_anomalies]}
DISPATCH = dict(TOOLS)


def _fn(name, desc, props, req):
    return {"type": "function", "function": {"name": name, "description": desc,
            "parameters": {"type": "object", "properties": props, "required": req}}}


S, N = {"type": "string"}, {"type": "number"}
TOOL_SCHEMAS = [
    _fn("list_anomalies", "List active anomaly episodes (no evidence text), highest score first.",
        {"start": S, "end": S, "service": S, "min_score": N, "limit": N}, []),
    _fn("get_anomaly", "One episode incl. top message templates and its evidence ids.", {"anomaly_id": S}, ["anomaly_id"]),
    _fn("get_evidence", "Evidence rows (ids start with ev_) for an episode: metric deltas, log snippets, new templates, "
        "and the ML model's judgement (chance of real trouble + main reasons).",
        {"anomaly_id": S, "limit": N}, ["anomaly_id"]),
    _fn("metric_series", "Up to 60 points of a 5-minute metric for a service, plus its baseline median. "
        "metric: error_rate | error_count | log_count | warn_count | unique_templates | new_template_count.",
        {"service": S, "metric": S, "start": S, "end": S}, ["service", "metric", "start", "end"]),
    _fn("template_diff", "Top message templates in a time range vs their normal (baseline) count, with ratio and is_new.",
        {"service": S, "start": S, "end": S, "k": N}, ["service", "start", "end"]),
    _fn("sample_logs", "Up to 5 raw log lines (300 chars) for a template in a time range.",
        {"template_id": S, "start": S, "end": S, "n": N}, ["template_id", "start", "end"]),
    _fn("concurrent_anomalies", "Other services' episodes overlapping a time range.", {"start": S, "end": S}, ["start", "end"]),
    _fn("submit_finding", "Finish: submit the finding. Every factual claim must cite ev_ ids you retrieved.",
        {"headline": {"type": "string", "description": "<= 120 chars"},
         "what_happened": S, "early_signal": S,
         "likely_cause": {"type": "string", "description": "a hypothesis, say so"},
         "evidence_refs": {"type": "array", "items": S},
         "confidence": {"type": "number", "description": "0 to 1"},
         "open_questions": {"type": "array", "items": S}},
        ["headline", "what_happened", "early_signal", "likely_cause", "evidence_refs", "confidence"]),
]


def existing_evidence_ids() -> set[str]:
    return {r[0] for r in con().execute("SELECT evidence_id FROM v_evidence").fetchall()}
