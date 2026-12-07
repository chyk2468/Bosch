"""Spark raw logs -> one parquet table: app, container, ts, level, component, message.

Lines without a timestamp (stack traces, SLF4J noise) get level TRACE and the time of the line before.
Run: uv run python -m logpulse.spark.parse
"""
from pathlib import Path

import polars as pl

RAW = Path("data/raw/spark/full")
OUT = Path("data/silver/spark_lines.parquet")
PAT = r"^(\d\d/\d\d/\d\d \d\d:\d\d:\d\d) (INFO|WARN|ERROR|FATAL|DEBUG) ([^:]+): (.*)$"


def parse_file(path: Path) -> pl.DataFrame:
    lines = pl.read_csv(path, has_header=False, separator="\x01", quote_char=None,
                        new_columns=["raw"], schema={"raw": pl.Utf8},
                        truncate_ragged_lines=True, encoding="utf8-lossy")
    df = lines.with_columns(pl.col("raw").str.extract_groups(PAT).alias("g")).unnest("g")
    df.columns = ["raw", "ts", "level", "component", "message"]
    return (df.with_columns(
                pl.col("ts").str.strptime(pl.Datetime, "%y/%m/%d %H:%M:%S", strict=False),
                pl.when(pl.col("level").is_null()).then(pl.col("raw")).otherwise(pl.col("message")).alias("message"),
                pl.col("level").fill_null("TRACE"))
              .with_columns(pl.col("ts").forward_fill())
              .drop_nulls("ts")
              .select(pl.lit(path.parent.name).alias("app"), pl.lit(path.stem).alias("container"),
                      "ts", "level", "component", "message"))


def main():
    files = sorted(RAW.rglob("*.log"))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    parts = [parse_file(f) for f in files]
    df = pl.concat(parts).sort("app", "container", "ts", maintain_order=True)
    df.write_parquet(OUT)
    print(f"{len(files)} files, {df.height:,} lines, {df['app'].n_unique()} jobs -> {OUT}")
    print(df.group_by("level").len().sort("len", descending=True))


if __name__ == "__main__":
    main()
