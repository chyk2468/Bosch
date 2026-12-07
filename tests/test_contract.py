"""Gold tables must match schemas.py. Skips tables that do not exist yet."""
from pathlib import Path

import duckdb
import pytest

from logpulse.schemas import Anomaly, Evidence, WindowMetric

ROOT = Path(__file__).resolve().parents[1]
GOLD = ROOT / "data/gold"
FIX = ROOT / "tests/fixtures"


@pytest.mark.parametrize("name,model", [
    ("anomalies", Anomaly), ("evidence", Evidence), ("window_metrics", WindowMetric),
])
@pytest.mark.parametrize("folder", [GOLD, FIX])
def test_rows_validate(folder, name, model):
    path = folder / f"{name}.parquet"
    if not path.exists():
        pytest.skip(f"{path} not built yet")
    for row in duckdb.sql(f"SELECT * FROM '{path.as_posix()}' LIMIT 200").to_df().to_dict("records"):
        model.model_validate({k: (None if v != v else v) if isinstance(v, float) else v for k, v in row.items()})


@pytest.mark.parametrize("folder", [GOLD, FIX])
def test_evidence_refs_exist(folder):
    a, e = folder / "anomalies.parquet", folder / "evidence.parquet"
    if not (a.exists() and e.exists()):
        pytest.skip("anomalies/evidence not built yet")
    orphans = duckdb.sql(f"""
        SELECT count(*) FROM (SELECT unnest(evidence_ids) AS id FROM '{a.as_posix()}')
        WHERE id NOT IN (SELECT evidence_id FROM '{e.as_posix()}')""").fetchall()[0][0]
    assert orphans == 0
