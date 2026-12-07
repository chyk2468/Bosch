"""Event tags from message text. Tags in ERROR_TAGS also make is_error true."""
from __future__ import annotations

import polars as pl

TAG_RULES: dict[str, str] = {
    "timeout": r"time[d ]?out",
    "restart": r"restart|reboot|re-?start|boot",
    "oom": r"out of memory|\boom\b|cannot allocate",
    "exception": r"exception|traceback|interrupt",
    "conn_refused": r"connection refused|refused|unreachable|lost connection",
    "disk": r"\bdisk\b|no space|i/o error|storage",
    "parity": r"parity",
    "cache": r"cache",
    "torus": r"torus",
    "ciod": r"ciod",
}
ERROR_TAGS = ["oom", "exception", "conn_refused"]


def add_tags(df: pl.DataFrame) -> pl.DataFrame:
    low = pl.col("message").str.to_lowercase()
    tag_exprs = [pl.when(low.str.contains(p)).then(pl.lit(t)).otherwise(None) for t, p in TAG_RULES.items()]
    df = df.with_columns(tags=pl.concat_list(tag_exprs).list.drop_nulls())
    has_err_tag = pl.col("tags").list.eval(pl.element().is_in(ERROR_TAGS)).list.any()
    return df.with_columns(is_error=(pl.col("level_num") >= 4) | has_err_tag)
