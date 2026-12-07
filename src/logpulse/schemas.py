# src/logpulse/schemas.py: the Day 1 -> Day 2 contract. Bump SCHEMA_VERSION on any change.
from __future__ import annotations

from datetime import datetime
from typing import Literal

import pyarrow as pa
from pydantic import BaseModel, Field

SCHEMA_VERSION = "1.0"

Level = Literal["TRACE", "DEBUG", "INFO", "WARN", "ERROR", "FATAL"]
LEVEL_NUM = {"TRACE": 0, "DEBUG": 1, "INFO": 2, "WARN": 3, "ERROR": 4, "FATAL": 5}
WindowSize = Literal["1m", "5m"]  # never name a column `window`: reserved word in SQL


class Event(BaseModel):  # data/silver/events/source=*/date=*/part-*.parquet
    event_id: str  # sha1(source|raw_file|line_no)[:16]
    ts: datetime  # UTC, microseconds
    source: str  # hdfs | bgl | openstack | app_json
    host: str | None = None
    service: str  # mapped via sources.yaml service_map
    component: str | None = None  # raw component / logger name / node id
    level: Level
    level_num: int  # TRACE=0 ... FATAL=5
    error_code: str | None = None
    template_id: str  # sha1(template_text)[:12], NOT the Drain3 cluster id
    template: str
    params: list[str] = []
    message: str  # raw, truncated to 2000 chars
    session_id: str | None = None  # blk_id / request_id / trace_id / instance_id
    latency_ms: float | None = None
    status_code: int | None = None
    tags: list[str] = []  # timeout|restart|slow|oom|exception|conn_refused|disk|...
    is_error: bool  # level_num >= 4 or an error tag
    label: str | None = None  # dataset ground truth if present; NEVER a feature
    raw_file: str
    line_no: int


class MetricPoint(BaseModel):  # data/silver/metrics/*.parquet (long format)
    ts: datetime
    service: str
    host: str | None = None
    metric: str  # cpu_pct | mem_pct | latency_ms | disk_pct ...
    value: float


class WindowMetric(BaseModel):  # data/gold/window_metrics.parquet
    window_start: datetime  # time_bucket aligned, identical across services
    window_size: WindowSize
    service: str
    log_count: int
    error_count: int
    warn_count: int
    error_rate: float  # error_count / greatest(log_count, 1)
    unique_templates: int
    new_template_count: int  # templates unseen in the baseline period
    timeout_count: int
    restart_count: int
    latency_p50: float | None = None
    latency_p95: float | None = None
    latency_p99: float | None = None
    cpu_mean: float | None = None
    cpu_max: float | None = None
    mem_mean: float | None = None
    mem_max: float | None = None


SignalType = Literal[
    "error_spike", "error_drift", "latency_surge", "cpu_rise", "mem_rise",
    "volume_spike", "volume_drop", "new_template", "template_burst", "multivariate",
]


class TemplateCount(BaseModel):
    template_id: str
    template: str
    count: int
    baseline_count: float


class Anomaly(BaseModel):  # data/gold/anomalies.parquet, one row per EPISODE
    anomaly_id: str  # sha1(service|signal_type|start)[:12], deterministic
    service: str
    signal_type: SignalType
    detectors: list[str]  # e.g. ["seasonal_z", "cusum"]
    start: datetime
    end: datetime
    peak_ts: datetime
    window_size: WindowSize
    persistence_windows: int
    score: float = Field(ge=0, le=1)  # fused score
    severity: Literal["low", "medium", "high"]  # Day 1 heuristic; Day 2 risk overrides
    status: Literal["active", "suppressed_periodic", "suppressed_low_volume", "suppressed_model"]
    metric: str  # column it fired on, e.g. error_rate
    observed: float
    expected: float  # seasonal baseline value
    delta_pct: float
    robust_z: float | None = None
    slope_per_hour: float | None = None  # for drift signals
    top_templates: list[TemplateCount] = []
    co_anomalous_services: list[str] = []  # naive +-2 windows; Day 2 replaces with the graph
    evidence_ids: list[str]
    p_real: float | None = Field(default=None, ge=0, le=1)  # ML judge: chance this is real trouble
    schema_version: str = SCHEMA_VERSION


class Evidence(BaseModel):  # data/gold/evidence.parquet
    evidence_id: str  # ev_ + sha1(anomaly_id|kind|ts_start)[:10]
    anomaly_id: str
    kind: Literal["log_snippet", "metric_delta", "new_template", "template_shift", "model_judgement"]
    service: str
    ts_start: datetime
    ts_end: datetime
    text: str = Field(max_length=1500)  # the ONLY raw text an LLM ever sees
    event_ids: list[str] = []
    metric: str | None = None
    before: float | None = None
    after: float | None = None


class Finding(BaseModel):  # data/gold/findings.jsonl (Log Analysis Agent)
    finding_id: str
    anomaly_ids: list[str]
    service: str
    headline: str = Field(max_length=120)
    what_happened: str
    early_signal: str  # earliest evidence and how long before the peak
    likely_cause: str  # hypothesis, labelled as such
    evidence_refs: list[str]  # every id must exist in evidence.parquet
    confidence: float = Field(ge=0, le=1)
    open_questions: list[str] = []
    model: str
    generated_at: datetime


# ---- pyarrow schemas for producers (keep in step with the models above) ----
TS = pa.timestamp("us", tz="UTC")

EVENT_SCHEMA = pa.schema([
    ("event_id", pa.string()), ("ts", TS), ("source", pa.string()), ("host", pa.string()),
    ("service", pa.string()), ("component", pa.string()), ("level", pa.string()),
    ("level_num", pa.int8()), ("error_code", pa.string()), ("template_id", pa.string()),
    ("template", pa.string()), ("params", pa.list_(pa.string())), ("message", pa.string()),
    ("session_id", pa.string()), ("latency_ms", pa.float64()), ("status_code", pa.int32()),
    ("tags", pa.list_(pa.string())), ("is_error", pa.bool_()), ("label", pa.string()),
    ("raw_file", pa.string()), ("line_no", pa.int64()),
])
