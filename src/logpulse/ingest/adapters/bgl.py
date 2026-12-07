"""BGL (Blue Gene/L) adapter.

Line format (Loghub):
  - 1117838570 2005.06.03 R02-M1-N0-C:J12-U11 2005-06-03-15.42.50.675872 R02-M1-N0-C:J12-U11 RAS KERNEL INFO msg...
  f1 label ('-' = normal, else alert type)  f2 epoch seconds  f3 date  f4 node
  f5 timestamp with microseconds (local, ignored)  f6 node again  f7 type  f8 component  f9 level  rest message
"""
from __future__ import annotations

from pathlib import Path

import polars as pl

LINE_RE = r"^(\S+) (\d+) (\S+) (\S+) (\S+) (\S+) (\S+) (\S+) (\S+) ?(.*)$"


def read(path: str | Path, service_map: dict[str, str], level_map: dict[str, str],
         limit: int | None = None) -> pl.DataFrame:
    """Return one row per line with the raw fields mapped onto Event columns (no templates yet)."""
    path = Path(path)
    lf = pl.scan_csv(
        path, has_header=False, separator="\x1f", quote_char=None,
        new_columns=["line"], schema_overrides={"line": pl.Utf8}, encoding="utf8-lossy",
        truncate_ragged_lines=True,
    )
    if limit:
        lf = lf.head(limit)
    lf = lf.with_row_index("line_no", offset=1)

    f = pl.col("line").str.extract_groups(LINE_RE)
    lf = lf.with_columns(f.alias("g")).unnest("g")
    lf = lf.rename({str(i): n for i, n in enumerate(
        ["label", "epoch", "date_raw", "node", "ts_raw", "node2", "kind", "component_raw", "level_raw", "message"],
        start=1)})

    # micro-seconds come from f5 (e.g. 2005-06-03-15.42.50.675872); seconds from the epoch in f2
    micros = pl.col("ts_raw").str.extract(r"\.(\d{6})$").cast(pl.Int64, strict=False).fill_null(0)
    ts = pl.from_epoch(pl.col("epoch").cast(pl.Int64) * 1_000_000 + micros, time_unit="us").dt.replace_time_zone("UTC")

    level = pl.col("level_raw").replace_strict(level_map, default="INFO")
    return (
        lf.filter(pl.col("epoch").is_not_null())
        .with_columns(
            ts=ts,
            source=pl.lit("bgl"),
            host=pl.col("node").str.extract(r"^(R\d\d)"),
            component=pl.col("node"),
            # malformed lines (missing component) land in OTHER instead of creating junk services
            service=pl.col("component_raw").replace_strict(service_map, default="OTHER"),
            level=level,
            label=pl.when(pl.col("label") == "-").then(None).otherwise(pl.col("label")),
            message=pl.col("message").fill_null("").str.slice(0, 2000),
            raw_file=pl.lit(path.name),
        )
        .select("ts", "source", "host", "service", "component", "level", "label", "message", "raw_file", "line_no")
        .collect()
    )
