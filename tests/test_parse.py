from pathlib import Path

import polars as pl
import yaml

from logpulse.ingest.adapters import bgl
from logpulse.parse.tags import add_tags
from logpulse.parse.templates import add_templates
from logpulse.schemas import LEVEL_NUM

ROOT = Path(__file__).resolve().parents[1]
CFG = yaml.safe_load((ROOT / "configs/sources.yaml").read_text())["sources"]["bgl"]
SAMPLE = ROOT / "tests/fixtures/BGL_2k.log"


def _parsed(tmp_path) -> pl.DataFrame:
    df = bgl.read(SAMPLE, CFG["service_map"], CFG["level_map"])
    df = df.with_columns(level_num=pl.col("level").replace_strict(LEVEL_NUM, return_dtype=pl.Int8))
    return add_tags(add_templates(df, tmp_path / "drain3.bin"))


def test_bgl_first_line_fields():
    df = bgl.read(SAMPLE, CFG["service_map"], CFG["level_map"], limit=1)
    r = df.row(0, named=True)
    assert r["ts"].isoformat().startswith("2005-06-03T22:42:50.675872")  # epoch 1117838570 in UTC
    assert r["host"] == "R02" and r["service"] == "KERNEL" and r["level"] == "INFO"
    assert r["label"] is None
    assert r["message"] == "instruction cache parity error corrected"


def test_every_line_parses_and_labels_kept():
    df = bgl.read(SAMPLE, CFG["service_map"], CFG["level_map"])
    assert df.height == 2000
    assert df["ts"].null_count() == 0
    assert df["label"].drop_nulls().len() > 0  # alert lines keep their alert type
    assert set(df["level"].unique()) <= set(LEVEL_NUM)


def test_templates_are_stable_and_compact(tmp_path):
    a = _parsed(tmp_path / "a")
    b = _parsed(tmp_path / "b")
    assert a["template_id"].null_count() == 0
    assert 10 <= a["template_id"].n_unique() <= 400
    assert a["template_id"].to_list() == b["template_id"].to_list()  # deterministic ids


def test_fatal_is_error(tmp_path):
    df = _parsed(tmp_path)
    assert df.filter(pl.col("level") == "FATAL")["is_error"].all()
