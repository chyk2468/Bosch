"""ML trouble judge: never learns from the test months, and the alarms follow its verdict."""
import json
from pathlib import Path

import pandas as pd
import pytest

from logpulse.detect import judge

GOLD = Path("data/gold")
needs_gold = pytest.mark.skipif(not (GOLD / "anomalies.parquet").exists(), reason="run detect first")


def test_training_windows_stop_before_cutoff():
    t = pd.date_range("2005-06-10", "2005-09-10", freq="5min", tz="UTC")
    wm = pd.DataFrame({"window_start": t, "service": "KERNEL", "flag": True})
    tr = judge.training_windows(wm, judge.UNTIL)
    assert tr.window_start.min() >= judge.TRAIN_END
    # labels look 65 minutes ahead, so the last training window ends well before the cutoff
    assert tr.window_start.max() + judge.AFTER < judge.UNTIL


def test_saved_model_matches_config():
    if not judge.META.exists():
        pytest.skip("train the judge first")
    meta = json.loads(judge.META.read_text(encoding="utf-8"))
    assert pd.Timestamp(meta["trained_until"]) == judge.UNTIL
    assert meta["windows"] > 0 and 0 < meta["real_windows"] < meta["windows"]
    assert len(meta["columns"]) == meta["features"]


@needs_gold
def test_alarms_follow_the_judge():
    an = pd.read_parquet(GOLD / "anomalies.parquet")
    if "p_real" not in an:
        pytest.skip("judge disabled")
    judged = an.dropna(subset=["p_real"])
    assert judged.p_real.between(0, 1).all()
    assert (judged[judged.status == "active"].p_real >= judge.THRESHOLD).all()
    assert (judged[judged.status == "suppressed_model"].p_real < judge.THRESHOLD).all()


@needs_gold
def test_every_judged_episode_has_model_proof():
    an = pd.read_parquet(GOLD / "anomalies.parquet")
    if "p_real" not in an:
        pytest.skip("judge disabled")
    ev = pd.read_parquet(GOLD / "evidence.parquet")
    model_ev = set(ev[ev.kind == "model_judgement"].evidence_id)
    for r in an.dropna(subset=["p_real"]).itertuples():
        assert model_ev & set(r.evidence_ids), r.anomaly_id
