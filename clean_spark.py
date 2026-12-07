"""Clean the raw Spark logs and save them as one CSV table with proper columns.

What it removes:
  - SLF4J start-up noise lines
  - program print-outs that are not log lines ("Update row: 123", "=====")
  - Java / Python stack-trace lines ("    at org.apache...", "... 12 more")
    (the exception name and text on the first trace line are kept in the `exception` column)
  - control characters, non-ASCII junk, extra spaces, empty lines

  - repeated long ids (job id shortened, container id split into attempt + container_no)

Columns: app_id, attempt, container_no, timestamp, level, component, message, exception

Run (from the logpulse folder):  uv run python clean_spark.py
Output: data/clean/spark_clean.csv  (+ the same table as spark_clean.parquet, ~10x smaller, faster to load)
"""
import sys
import time
from pathlib import Path

import polars as pl

RAW = Path("data/raw/spark/full")
OUT = Path("data/clean/spark_clean.csv")
LOG_LINE = r"^(\d\d/\d\d/\d\d \d\d:\d\d:\d\d) (INFO|WARN|ERROR|FATAL|DEBUG) ([^:]+): (.*)$"
EXCEPTION = r"^(?:Caused by: )?((?:[\w$]+\.)+[\w$]*(?:Exception|Error|Failure)\b.*)$"


def tidy(col: pl.Expr) -> pl.Expr:
    """Remove control characters and non-ASCII junk, squeeze spaces."""
    return (col.str.replace_all(r"[^\x20-\x7E]", " ")
               .str.replace_all(r"\s+", " ")
               .str.strip_chars())


def clean_file(path: Path) -> pl.DataFrame:
    raw = pl.read_csv(path, has_header=False, separator="\x01", quote_char=None,
                      new_columns=["raw"], schema={"raw": pl.Utf8},
                      truncate_ragged_lines=True, encoding="utf8-lossy")
    df = (raw.with_columns(pl.col("raw").str.extract_groups(LOG_LINE).alias("g")).unnest("g"))
    df.columns = ["raw", "ts", "level", "component", "message"]
    df = df.with_columns(pl.col("ts").is_not_null().cum_sum().alias("line_no"))

    # first exception-looking line under each log line (e.g. "java.io.IOException: Connection reset")
    exc = (df.filter(pl.col("ts").is_null() & (pl.col("line_no") > 0))
             .with_columns(pl.col("raw").str.strip_chars().str.extract(EXCEPTION).alias("exception"))
             .drop_nulls("exception")
             .group_by("line_no").agg(pl.col("exception").first()))

    # application_1440487435730_0039 -> 1440487435730_0039 ; container_..._01_000015 -> attempt 1, container 15
    app = path.parent.name.removeprefix("application_")
    parts = path.stem.split("_")
    return (df.drop_nulls("ts")
              .join(exc, on="line_no", how="left")
              .select(pl.lit(app).alias("app_id"),
                      pl.lit(int(parts[-2])).alias("attempt"),
                      pl.lit(int(parts[-1])).alias("container_no"),
                      pl.col("ts").str.strptime(pl.Datetime, "%y/%m/%d %H:%M:%S", strict=False)
                        .dt.strftime("%Y-%m-%d %H:%M:%S").alias("timestamp"),
                      "level",
                      tidy(pl.col("component")).alias("component"),
                      tidy(pl.col("message")).alias("message"),
                      tidy(pl.col("exception")).str.slice(0, 300).alias("exception"))
              .filter(pl.col("timestamp").is_not_null() & (pl.col("message") != "")))


def main():
    files = sorted(RAW.rglob("*.log"))
    if not files:
        sys.exit(f"No .log files in {RAW}. Download and extract Spark first.")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    t0, raw_bytes, raw_lines, kept = time.time(), 0, 0, 0
    with OUT.open("wb") as fh:
        for i, f in enumerate(files, 1):
            raw_bytes += f.stat().st_size
            with f.open("rb") as r:
                raw_lines += sum(1 for _ in r)
            df = clean_file(f)
            kept += df.height
            df.write_csv(fh, include_header=(i == 1))
            if i % 500 == 0 or i == len(files):
                print(f"  {i}/{len(files)} files, {kept:,} rows so far")
    out_bytes = OUT.stat().st_size
    print(f"\nRaw:     {raw_lines:,} lines, {raw_bytes / 1e9:.2f} GB")
    print(f"Cleaned: {kept:,} rows, {out_bytes / 1e9:.2f} GB  "
          f"({1 - kept / raw_lines:.0%} fewer lines, {1 - out_bytes / raw_bytes:.0%} smaller)")
    pq = OUT.with_suffix(".parquet")
    pl.scan_csv(OUT, schema_overrides={"app_id": pl.Utf8, "exception": pl.Utf8}).sink_parquet(pq)
    print(f"Saved to {OUT}  (+ {pq}, {pq.stat().st_size / 1e6:.0f} MB)  in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
