"""Build ~500-row fixture Parquet per table so UI (C) and agent (B) work before the real parse lands.

Events come from the real 2k BGL sample (run `.\\run.ps1 sample` first); gold tables are
synthetic but schema-valid and internally consistent (every evidence id exists).
  uv run python -m logpulse.fixtures
"""
from __future__ import annotations

import hashlib
from datetime import datetime, timedelta, timezone
from pathlib import Path

import duckdb
import numpy as np
import polars as pl

from logpulse.schemas import SCHEMA_VERSION

OUT = Path("tests/fixtures")
SERVICES = ["KERNEL", "APP", "MMCS", "DISCOVERY"]


def h(s: str, n: int) -> str:
    return hashlib.sha1(s.encode()).hexdigest()[:n]


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(7)

    # events: real sample
    ev = duckdb.sql("SELECT * EXCLUDE (date) FROM read_parquet('data/sample/source=bgl/*/*.parquet', hive_partitioning=true) LIMIT 500").pl()
    ev.write_parquet(OUT / "events.parquet")

    # window_metrics: 4 services x 125 five-minute windows, with an error ramp before an "incident" at window 100
    t0 = datetime(2005, 6, 3, tzinfo=timezone.utc)
    rows = []
    for s_i, svc in enumerate(SERVICES):
        for w in range(125):
            logs = int(rng.poisson(200 + 80 * np.sin(w / 12)))
            base = 0.01 + (0.004 * max(0, w - 85) if svc in ("KERNEL", "APP") else 0)
            err = int(rng.binomial(max(logs, 1), min(base, 0.9)))
            rows.append(dict(
                window_start=t0 + timedelta(minutes=5 * w), window_size="5m", service=svc,
                log_count=logs, error_count=err, warn_count=int(rng.poisson(3)),
                error_rate=err / max(logs, 1), unique_templates=int(rng.integers(5, 30)),
                new_template_count=int(w >= 92 and svc == "KERNEL"), timeout_count=0,
                restart_count=int(w == 101), latency_p50=None, latency_p95=None, latency_p99=None,
                cpu_mean=None, cpu_max=None, mem_mean=None, mem_max=None))
    pl.DataFrame(rows).with_columns(pl.col("window_start").dt.cast_time_unit("us")).write_parquet(OUT / "window_metrics.parquet")

    # anomalies + evidence
    anomalies, evidence = [], []
    for i in range(20):
        svc = SERVICES[i % 4]
        sig = ["error_spike", "error_drift", "new_template", "volume_spike"][i % 4]
        start = t0 + timedelta(minutes=5 * (80 + i))
        aid = h(f"{svc}|{sig}|{start.isoformat()}", 12)
        ev_ids = []
        for kind in ("log_snippet", "metric_delta"):
            eid = "ev_" + h(f"{aid}|{kind}|{start.isoformat()}", 10)
            ev_ids.append(eid)
            evidence.append(dict(
                evidence_id=eid, anomaly_id=aid, kind=kind, service=svc, ts_start=start,
                ts_end=start + timedelta(minutes=10),
                text=("FATAL data TLB error interrupt (x12)" if kind == "log_snippet"
                      else f"error_rate {0.01:.3f} -> {0.08:.3f}"),
                event_ids=[], metric=None if kind == "log_snippet" else "error_rate",
                before=None if kind == "log_snippet" else 0.01, after=None if kind == "log_snippet" else 0.08))
        score = float(np.round(0.5 + 0.5 * rng.random(), 3))
        anomalies.append(dict(
            anomaly_id=aid, service=svc, signal_type=sig, detectors=["seasonal_z", "cusum"],
            start=start, end=start + timedelta(minutes=15), peak_ts=start + timedelta(minutes=10),
            window_size="5m", persistence_windows=3, score=score,
            severity="high" if score >= 0.9 else "medium" if score >= 0.7 else "low",
            status="active" if i % 5 else "suppressed_periodic", metric="error_rate",
            observed=0.08, expected=0.01, delta_pct=700.0, robust_z=6.2, slope_per_hour=None,
            top_templates=[dict(template_id="a1b2c3d4e5f6", template="data TLB error interrupt",
                                count=12, baseline_count=0.4)],
            co_anomalous_services=[], evidence_ids=ev_ids, schema_version=SCHEMA_VERSION))

    def ts_us(df: pl.DataFrame) -> pl.DataFrame:
        return df.with_columns(pl.col(pl.Datetime).dt.cast_time_unit("us"))

    ts_us(pl.DataFrame(anomalies)).write_parquet(OUT / "anomalies.parquet")
    ts_us(pl.DataFrame(evidence)).write_parquet(OUT / "evidence.parquet")
    print(f"fixtures written to {OUT}: events={ev.height}, window_metrics={len(rows)}, "
          f"anomalies={len(anomalies)}, evidence={len(evidence)}")


if __name__ == "__main__":
    main()
