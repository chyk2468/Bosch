"""Raw logs -> data/silver/events/source=<src>/date=YYYY-MM-DD/*.parquet

  uv run python -m logpulse.parse.run                       # full BGL
  uv run python -m logpulse.parse.run --limit 200000        # sample first
  uv run python -m logpulse.parse.run --path tests/fixtures/BGL_2k.log --out data/sample
"""
from __future__ import annotations

import argparse
import hashlib
import shutil
import time
from pathlib import Path

import polars as pl
import pyarrow.parquet as pq
import yaml

from logpulse.ingest.adapters import bgl
from logpulse.parse.tags import add_tags
from logpulse.parse.templates import add_templates
from logpulse.schemas import EVENT_SCHEMA, LEVEL_NUM

ADAPTERS = {"bgl": bgl}


def event_id(src: str, raw_file: str):
    def f(n: int) -> str:
        return hashlib.sha1(f"{src}|{raw_file}|{n}".encode()).hexdigest()[:16]
    return f


def parse_source(name: str, cfg: dict, path: str | None, limit: int | None, out_root: Path,
                 state: Path) -> pl.DataFrame:
    t0 = time.time()
    adapter = ADAPTERS[cfg["adapter"]]
    path = path or cfg["glob"]
    df = adapter.read(path, cfg["service_map"], cfg["level_map"], limit=limit)
    print(f"[{name}] read {df.height:,} lines in {time.time() - t0:.1f}s")

    df = df.with_columns(level_num=pl.col("level").replace_strict(LEVEL_NUM, return_dtype=pl.Int8))
    df = add_templates(df, state)
    print(f"[{name}] {df['template_id'].n_unique():,} templates after {time.time() - t0:.1f}s")
    df = add_tags(df)
    raw_file = df["raw_file"][0]
    df = df.with_columns(
        event_id=pl.col("line_no").map_elements(event_id(name, raw_file), return_dtype=pl.Utf8),
        params=pl.lit([], dtype=pl.List(pl.Utf8)),
        error_code=pl.lit(None, pl.Utf8),
        session_id=pl.lit(None, pl.Utf8),
        latency_ms=pl.lit(None, pl.Float64),
        status_code=pl.lit(None, pl.Int32),
    )
    table = df.select(EVENT_SCHEMA.names).to_arrow().cast(EVENT_SCHEMA)
    table = table.append_column("date", df["ts"].dt.strftime("%Y-%m-%d").to_arrow())

    target = out_root / f"source={name}"
    if target.exists():
        shutil.rmtree(target)
    pq.write_to_dataset(table, root_path=str(target), partition_cols=["date"])
    print(f"[{name}] wrote {table.num_rows:,} events to {target} in {time.time() - t0:.1f}s")
    return df


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default="bgl")
    ap.add_argument("--path", default=None, help="override the raw file (e.g. the 2k fixture)")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--out", default="data/silver/events")
    args = ap.parse_args()

    sources = yaml.safe_load(Path("configs/sources.yaml").read_text())["sources"]
    out_root = Path(args.out)
    state = Path("data/state/drain3.bin") if args.out == "data/silver/events" else out_root / "drain3.bin"
    parse_source(args.source, sources[args.source], args.path, args.limit, out_root, state)


if __name__ == "__main__":
    main()
