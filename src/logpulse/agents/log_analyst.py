"""Log Analysis Agent: investigates one anomaly episode with read-only tools and must finish with
submit_finding, citing only evidence ids that exist. No key or no network -> a templated finding
built from the evidence table (confidence 0.3).

  uv run python -m logpulse.agents.log_analyst --top 10
"""
from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import yaml

from logpulse.agents.llm import MODEL, cached_completion, has_key
from logpulse.agents.tools import DISPATCH, TOOL_SCHEMAS, con, existing_evidence_ids, get_anomaly, \
    get_evidence, to_json_truncated
from logpulse.schemas import Finding

SYSTEM = """You are an SRE log analyst investigating ONE anomaly episode from a supercomputer's logs (BGL).
Rules:
- Use only tool outputs. Every factual sentence must cite an evidence id like [ev_1234abcd].
- Report numbers exactly as the tools return them. Never compute new statistics.
- Separate what happened (observed) from the likely cause (a hypothesis: label it "Hypothesis:") and give confidence 0-1.
- Name the earliest signal and how many minutes it came before the peak, using the timestamps in the evidence.
- Write for a non-expert: short, plain sentences.
- Start with get_anomaly and get_evidence. Use at most 3 more tool calls, then call submit_finding.
- p_real is an ML model's chance (0-1) that this is real trouble; its model_judgement evidence says why.
  Mention it (as a percentage) in what_happened and cite that evidence id.
- If the evidence is thin, say so in open_questions."""


def _finding_id(aid: str) -> str:
    return "fd_" + hashlib.sha1(aid.encode()).hexdigest()[:10]


def fallback_finding(anomaly_id: str, reason: str = "no LLM") -> Finding:
    a = get_anomaly(anomaly_id)
    ev = get_evidence(anomaly_id)
    metric = next((e for e in ev if e["kind"] == "metric_delta"), None)
    snip = next((e for e in ev if e["kind"] == "log_snippet"), None)
    new = next((e for e in ev if e["kind"] == "new_template"), None)
    tops = a.get("top_templates") or []
    top = tops[0]["template"][:90] if tops else "unknown"
    refs = [e["evidence_id"] for e in ev]
    head = f"{a['signal_type'].replace('_', ' ')} on {a['service']}: {a['metric']} {a['observed']:.3g} vs normal {a['expected']:.3g}"
    return Finding(
        finding_id=_finding_id(anomaly_id), anomaly_ids=[anomaly_id], service=a["service"], headline=head[:120],
        what_happened=(metric["text"] + f" [{metric['evidence_id']}]") if metric else "See evidence.",
        early_signal=(f"First flagged window started {a['start']}; peak at {a['peak_ts']}"
                      + (f" [{metric['evidence_id']}]" if metric else "")),
        likely_cause=(f"Hypothesis: the most common message was \"{top}\""
                      + (f" [{snip['evidence_id']}]" if snip else "")
                      + (f"; a never-seen-before message type also appeared [{new['evidence_id']}]" if new else "")),
        evidence_refs=refs, confidence=0.3,
        open_questions=[f"Template-based summary ({reason}); an AI investigation would add more context."],
        model="template-fallback", generated_at=datetime.now(timezone.utc))


def investigate(anomaly_id: str, max_steps: int = 8) -> Finding:
    if not has_key() and not Path("data/cache/llm").exists():
        return fallback_finding(anomaly_id, "no API key")
    msgs = [{"role": "system", "content": SYSTEM},
            {"role": "user", "content": f"Investigate anomaly {anomaly_id}."}]
    known = existing_evidence_ids()
    meta = dict(finding_id=_finding_id(anomaly_id), anomaly_ids=[anomaly_id], model=MODEL,
                generated_at=datetime.now(timezone.utc))
    for step in range(max_steps):
        try:
            msg = cached_completion(messages=msgs, tools=TOOL_SCHEMAS, temperature=0).choices[0].message
        except Exception as e:  # no key, no network, provider error -> templated finding
            return fallback_finding(anomaly_id, "no API key" if not has_key() else f"LLM unavailable: {type(e).__name__}")
        calls = getattr(msg, "tool_calls", None) or []
        msgs.append({"role": "assistant", "content": msg.content,
                     **({"tool_calls": [{"id": c.id, "type": "function", "function": {
                         "name": c.function.name, "arguments": c.function.arguments}} for c in calls]} if calls else {})})
        if not calls:  # nudge once: it must finish with submit_finding
            msgs.append({"role": "user", "content": "Finish now by calling submit_finding."})
            continue
        for c in calls:
            try:
                args = json.loads(c.function.arguments or "{}")
            except json.JSONDecodeError:
                args = {}
            if c.function.name == "submit_finding":
                try:
                    svc = get_anomaly(anomaly_id)["service"]
                    f = Finding.model_validate({**args, **meta, "service": svc,
                                                "headline": str(args.get("headline", ""))[:120]})
                    missing = set(f.evidence_refs) - known
                    if not missing and f.evidence_refs:
                        return f
                    result = {"error": f"unknown or missing evidence ids {sorted(missing)}; cite only ev_ ids you retrieved"}
                except Exception as e:
                    result = {"error": f"invalid finding: {e}"[:500]}
            elif c.function.name in DISPATCH:
                try:
                    result = DISPATCH[c.function.name](**args)
                except Exception as e:
                    result = {"error": f"{type(e).__name__}: {e}"[:300]}
            else:
                result = {"error": f"unknown tool {c.function.name}"}
            msgs.append({"role": "tool", "tool_call_id": c.id, "content": to_json_truncated(result)})
    return fallback_finding(anomaly_id, "agent ran out of steps")


def pick_top(n: int) -> list[str]:
    """Episodes overlapping the chosen incidents first (for the demo), then the highest scores."""
    inc = yaml.safe_load(Path("configs/incidents.yaml").read_text())["incidents"]
    an = con().execute("""SELECT anomaly_id, service, start, "end", score, persistence_windows FROM v_anomalies
                          WHERE status = 'active' AND severity IN ('high', 'medium')""").df()
    first = []
    for i in inc:
        s, e = pd.Timestamp(i["start"]), pd.Timestamp(i["end"])
        m = an[(an.start <= e) & (an.end >= s - pd.Timedelta(hours=1))].sort_values("start")
        first += m.anomaly_id.head(1).tolist()
    rest = an[~an.anomaly_id.isin(first)].sort_values(["score", "persistence_windows"], ascending=False)
    return (first + rest.anomaly_id.tolist())[:n]


def main() -> None:
    import sys
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # Windows console is cp1252
    ap = argparse.ArgumentParser()
    ap.add_argument("--top", type=int, default=10)
    ap.add_argument("--id", default=None, help="investigate one anomaly id")
    args = ap.parse_args()
    ids = [args.id] if args.id else pick_top(args.top)
    print(f"model={MODEL} key={'yes' if has_key() else 'NO (template fallback)'} episodes={len(ids)}")
    out = Path("data/gold/findings.jsonl")
    lines = []
    for aid in ids:
        f = investigate(aid)
        lines.append(f.model_dump_json())
        print(f"  {aid} [{f.model}] conf={f.confidence:.2f} refs={len(f.evidence_refs)} :: {f.headline}")
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {len(lines)} findings to {out}")


if __name__ == "__main__":
    main()
