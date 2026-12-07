"""Log Analysis Agent for Spark: reads one anomaly episode's evidence and writes a short, cited report.

Every claim must cite evidence ids that really exist for that episode; otherwise the report is rejected
and a plain fill-in-the-blank report is stored instead. Answers are cached, so reruns and the demo work offline.

Run: uv run python -m logpulse.spark.agent [--top 12] [--id SP-0001]
Out: data/gold/spark_findings.jsonl
"""
import argparse
import json
import re
import sys
from pathlib import Path

import polars as pl

from logpulse.agents.llm import MODEL, cached_completion, has_key

GOLD = Path("data/gold")
OUT = GOLD / "spark_findings.jsonl"

SYSTEM = """You are a site-reliability engineer reading Apache Spark (on YARN) logs.
You get one anomaly episode: a metrics summary and log lines, each with an evidence id.
Explain it in plain English for a non-expert. Use ONLY the evidence given.
Reply with JSON only, no markdown:
{"headline": "<= 12 words",
 "what_happened": "1-2 sentences",
 "early_signal": "the first warning sign and when it appeared",
 "likely_cause": "1 sentence, say 'unclear' if the evidence does not show it",
 "impact": "what this means for the job",
 "recommended_action": "1 concrete next step",
 "severity": "high|medium|low",
 "confidence": 0.0-1.0,
 "evidence_ids": ["ids you relied on"]}"""


def pick(ep: pl.DataFrame, jobs: pl.DataFrame, top: int) -> list[str]:
    """First real alarm of each failed job (most useful), then the strongest alarms in jobs that recovered."""
    e = ep.join(jobs.select("app_id", "spark_status", "failure_time"), on="app_id", how="left")
    first_fail = (e.filter((pl.col("spark_status") == "FAILED") & (pl.col("severity") != "low")
                           & (pl.col("start") <= pl.col("failure_time")))
                   .sort("start").unique("app_id", keep="first").sort("max_detectors", "problems", descending=True))
    recovered = (e.filter((pl.col("spark_status") == "SUCCEEDED") & (pl.col("severity") == "high"))
                   .sort("problems", descending=True).unique("app_id", keep="first"))
    ids = first_fail["episode_id"].head(top - 3).to_list() + recovered["episode_id"].head(3).to_list()
    return ids[:top]


def fallback(r: dict, items: list[dict]) -> dict:
    lines = [i for i in items if i["kind"] not in ("metrics", "harmless", "other")]
    first = lines[0] if lines else items[0]
    kind = first["kind"].replace("_", " ")
    return {"headline": f"{r['problems']} problem lines in {r['minutes']} min ({kind})",
            "what_happened": items[0]["text"], "early_signal": first["text"][:200],
            "likely_cause": "unclear", "impact": "see evidence", "recommended_action": "inspect the cited lines",
            "severity": r["severity"], "confidence": 0.3, "evidence_ids": [first["evidence_id"]]}


def analyse(r: dict, items: list[dict]) -> dict:
    ev_text = "\n".join(f"[{i['evidence_id']}] ({i['kind']}) {i['text']}" for i in items)
    user = (f"Episode {r['episode_id']} in Spark job {r['app_id']}, {r['start']:%Y-%m-%d %H:%M} to {r['end']:%H:%M}.\n"
            f"Detectors that fired: {', '.join(r['detectors'])}.\nEvidence:\n{ev_text}")
    valid = {i["evidence_id"] for i in items}
    model = MODEL if has_key() else None
    if model:
        try:
            resp = cached_completion(messages=[{"role": "system", "content": SYSTEM},
                                               {"role": "user", "content": user}])
            txt = resp.choices[0].message.content or ""
            f = json.loads(re.search(r"\{.*\}", txt, re.S).group(0))
            # accept the short form "L1" for "SP-0007-L1", but only if that id really exists
            f["evidence_ids"] = [x if x in valid else f"{r['episode_id']}-{x}" for x in f.get("evidence_ids", [])]
            cited = [x for x in f["evidence_ids"] if x in valid]
            if cited and len(cited) == len(f.get("evidence_ids", [])):
                f.update(evidence_ids=cited, model=model, rejected=False)
                return f
            print(f"  {r['episode_id']}: rejected (cited ids not in evidence)", file=sys.stderr)
        except Exception as e:  # noqa: BLE001  - any failure falls back to a plain report
            print(f"  {r['episode_id']}: AI failed ({type(e).__name__}: {e})"[:200], file=sys.stderr)
    f = fallback(r, items)
    f.update(model="template-fallback", rejected=bool(model))
    return f


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--top", type=int, default=12)
    ap.add_argument("--id")
    a = ap.parse_args()
    ep = pl.read_parquet(GOLD / "spark_episodes.parquet")
    ev = pl.read_parquet(GOLD / "spark_evidence.parquet")
    jobs = pl.read_parquet(GOLD / "spark_job_eval.parquet")
    ids = [a.id] if a.id else pick(ep, jobs, a.top)
    old = {}
    if a.id and OUT.exists():  # full runs start fresh (episode ids change when detection is rerun)
        for line in OUT.read_text(encoding="utf-8").splitlines():
            if line.strip():
                old[json.loads(line)["episode_id"]] = json.loads(line)
    print(f"model={MODEL} key={'yes' if has_key() else 'no'} episodes={len(ids)}")
    for eid in ids:
        r = ep.filter(pl.col("episode_id") == eid).row(0, named=True)
        items = ev.filter(pl.col("episode_id") == eid).sort("evidence_id").to_dicts()
        f = analyse(r, items)
        f.update(episode_id=eid, app_id=r["app_id"])
        old[eid] = f
        print(f"  {eid} [{f['model']}] conf={float(f.get('confidence', 0)):.2f} :: {f['headline']}")
    OUT.write_text("\n".join(json.dumps(v, default=str) for v in old.values()), encoding="utf-8")
    print(f"wrote {len(old)} findings to {OUT}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
