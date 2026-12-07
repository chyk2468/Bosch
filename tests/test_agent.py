"""Agent guardrails: findings must cite evidence ids that exist; the no-key fallback must still work."""
import json
from pathlib import Path

import pytest

from logpulse.schemas import Finding

GOLD = Path("data/gold")
needs_gold = pytest.mark.skipif(not (GOLD / "evidence.parquet").exists(), reason="run detect first")


@needs_gold
def test_fallback_finding_cites_real_evidence():
    from logpulse.agents.log_analyst import fallback_finding, pick_top
    from logpulse.agents.tools import existing_evidence_ids

    aid = pick_top(1)[0]
    f = fallback_finding(aid)
    assert f.evidence_refs and set(f.evidence_refs) <= existing_evidence_ids()
    assert f.confidence == 0.3 and len(f.headline) <= 120


@needs_gold
def test_findings_file_is_valid():
    p = GOLD / "findings.jsonl"
    if not p.exists():
        pytest.skip("run agent first")
    from logpulse.agents.tools import existing_evidence_ids

    known = existing_evidence_ids()
    for line in p.read_text(encoding="utf-8").splitlines():
        f = Finding.model_validate(json.loads(line))
        assert set(f.evidence_refs) <= known


def test_tool_results_are_capped():
    from logpulse.agents.tools import to_json_truncated

    assert len(to_json_truncated({"x": "a" * 10_000})) <= 4000
