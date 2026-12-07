"""Masking + Drain3 template mining.

Speed-up: Drain3 runs on DISTINCT masked messages only, then templates are joined back.
template_id = sha1(template_text)[:12] so ids are stable across runs (never the Drain3 cluster id).
"""
from __future__ import annotations

import hashlib
from pathlib import Path

import polars as pl
from drain3 import TemplateMiner
from drain3.file_persistence import FilePersistence
from drain3.template_miner_config import TemplateMinerConfig

# order matters: most specific first
MASKS: list[tuple[str, str]] = [
    (r"R\d\d-M\d-N\w+(?:-C:J\d\d-U\d\d|-I:J\d\d-U\d\d|-L\d)?", "<NODE>"),
    (r"blk_-?\d+", "<BLK>"),
    (r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b", "<UUID>"),
    (r"\b\d{1,3}(?:\.\d{1,3}){3}(?::\d+)?\b", "<IP>"),
    (r"\b0x[0-9a-fA-F]+\b", "<HEX>"),
    (r"\b[0-9a-fA-F]{8,}\b", "<HEX>"),
    (r"(?:/[\w.\-]+){2,}", "<PATH>"),
    (r"\b\d+(?:\.\d+)?\b", "<NUM>"),
]


def mask(col: pl.Expr) -> pl.Expr:
    for pat, repl in MASKS:
        col = col.str.replace_all(pat, repl)
    return col


def sha12(s: str) -> str:
    return hashlib.sha1(s.encode()).hexdigest()[:12]


def make_miner(state_path: str | Path) -> TemplateMiner:
    cfg = TemplateMinerConfig()
    cfg.drain_sim_th = 0.5
    cfg.drain_depth = 4
    cfg.profiling_enabled = False
    Path(state_path).parent.mkdir(parents=True, exist_ok=True)
    return TemplateMiner(FilePersistence(str(state_path)), cfg)


def add_templates(df: pl.DataFrame, state_path: str | Path) -> pl.DataFrame:
    df = df.with_columns(masked=mask(pl.col("message")))
    # first-seen order (deterministic) so Drain3 builds the same templates on every run
    distinct = df.select("masked").unique(maintain_order=True)
    miner = make_miner(state_path)
    cluster_of = {m: miner.add_log_message(m)["cluster_id"] for m in distinct["masked"].to_list()}
    # second pass: final templates after every message has been seen
    templates = {cid: c.get_template() for c in miner.drain.clusters for cid in [c.cluster_id]}
    mapping = pl.DataFrame({
        "masked": list(cluster_of.keys()),
        "template": [templates[c] for c in cluster_of.values()],
    })
    mapping = mapping.with_columns(template_id=pl.col("template").map_elements(sha12, return_dtype=pl.Utf8))
    miner.save_state("final")
    return df.join(mapping, on="masked", how="left").drop("masked")
