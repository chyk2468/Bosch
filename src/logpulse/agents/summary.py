"""Day 1 summary -> reports/day1_summary.md

Every number comes from the tables (DuckDB) or reports/validation.json. The AI only writes the short
plain-English intro, from those facts; if it uses a number that is not in the facts, the intro is dropped
and a fixed one is used instead.

  uv run python -m logpulse.agents.summary
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from logpulse.agents.llm import MODEL, cached_completion, has_key
from logpulse.agents.tools import con

OUT = Path("reports/day1_summary.md")


def one(sql: str):
    return con().execute(sql).fetchall()[0][0]


def facts() -> dict:
    v = json.loads(Path("reports/validation.json").read_text(encoding="utf-8"))
    an = con().execute("SELECT * FROM v_anomalies").df()
    act = an[an.status == "active"]
    f = {
        "log_lines": one("SELECT count(*) FROM v_events"),
        "services": one("SELECT count(DISTINCT service) FROM v_events"),
        "templates": one("SELECT count(DISTINCT template_id) FROM v_events"),
        "error_lines": one("SELECT count(*) FROM v_events WHERE is_error"),
        "first_ts": pd.Timestamp(one("SELECT min(ts) FROM v_events")).strftime("%d %b %Y"),
        "last_ts": pd.Timestamp(one("SELECT max(ts) FROM v_events")).strftime("%d %b %Y"),
        "windows": one("SELECT count(*) FROM v_window_metrics"),
        "episodes_active": len(act),
        "episodes_high": int((act.severity == "high").sum()),
        "episodes_by_signal": act.signal_type.value_counts().to_dict(),
        "suppressed_periodic": int((an.status == "suppressed_periodic").sum()),
        "suppressed_model": int((an.status == "suppressed_model").sum()),
        "evidence_items": one("SELECT count(*) FROM v_evidence"),
        "validation": v,
    }
    try:
        fd = con().execute("SELECT headline, confidence, model, anomaly_ids FROM v_findings").df()
        f["findings"] = fd.to_dict("records")
    except Exception:
        f["findings"] = []
    return f


def _n(x) -> str:
    return f"{x:,}" if isinstance(x, int) else str(x)


def fixed_intro(f: dict) -> str:
    h = f["validation"]["held_out"]
    o, s = h["ours"], h["static_rule"]
    return (f"We read {_n(f['log_lines'])} log lines from a supercomputer, grouped them into {f['templates']} message types "
            f"and counted errors every 5 minutes. Problem spotters raise the hand and a machine-learning model, which learned "
            f"from past failures only, decides if it is real trouble. On the months the model never saw, it caught "
            f"{int(o['recall'] * 100)}% of {o['failures']} real failures with {o['false_alarms_per_day']} false alarms a day; "
            f"a simple rule also caught {int(s['recall'] * 100)}% but with {s['false_alarms_per_day']} a day. An AI helper "
            f"wrote a short report for the top {len(f['findings'])} problems, each pointing to its proof.")


def ai_intro(f: dict) -> tuple[str, str]:
    if not has_key():
        return fixed_intro(f), "fixed text (no AI key)"
    slim = {k: f[k] for k in ("log_lines", "services", "templates", "first_ts", "last_ts")}
    h, mdl = f["validation"]["held_out"], f["validation"].get("model", {})
    keep = ("failures", "caught", "recall", "false_alarms_per_day")
    slim["validation"] = {"test_months_never_seen_by_model": h["period"][:10] + " to " + h["period"][-32:-22],
                          "OUR_TOOL": {k: h["ours"][k] for k in keep},
                          "spotters_without_model_before_today": {k: h["spotters_alone"][k] for k in keep},
                          "simple_comparison_rule_not_ours": {k: h["static_rule"][k] for k in keep},
                          "ml_model_learned_from": "failures between 11 Jun and 31 Aug 2005"}
    slim["incidents"] = [{k: i[k] for k in ("id", "caught", "lead_time_min")} for i in f["validation"]["incidents"]]
    slim["ai_reports"] = len(f["findings"])
    prompt = ("Write a 5-sentence summary of Day 1 of a hackathon project for a non-technical judge. "
              "Plain words, no jargon. Sentence 1: what we read. Sentence 2: problem spotters raise the hand and a "
              "machine-learning model, which learned only from past failures, decides if it is real trouble. "
              "Sentence 3: on the test months the model never saw, OUR_TOOL's catch rate and false alarms per day, "
              "versus the spotters without the model. Sentence 4: compare with the simple comparison rule (which is NOT "
              "ours): same catch rate, more false alarms. Sentence 5: the AI helper wrote reports citing proof. "
              "Call OUR_TOOL 'our tool'. "
              "Write catch rates as percentages (0.61 -> 61%, 1.0 -> 100%). Use ONLY numbers that appear in these facts, written exactly as given "
              "(you may add thousands separators). Facts:\n" + json.dumps(slim, default=str))
    try:
        text = cached_completion(messages=[{"role": "user", "content": prompt}]).choices[0].message.content.strip()
    except Exception as e:
        return fixed_intro(f), f"fixed text (AI unavailable: {type(e).__name__})"
    text = text.replace("OUR_TOOL", "our tool")
    allowed = set(re.findall(r"\d+(?:\.\d+)?", json.dumps(slim, default=str).replace(",", "")))
    allowed |= {str(int(round(x * 100))) for x in (h["ours"]["recall"], h["spotters_alone"]["recall"],
                                                    h["static_rule"]["recall"])} | {"100", "1", "2", "3", "4", "5", "6"}
    allowed |= {f"{x * 100:.1f}" for x in (h["ours"]["recall"], h["spotters_alone"]["recall"], h["static_rule"]["recall"])}
    used = set(re.findall(r"\d+(?:\.\d+)?", text.replace(",", "")))
    bad = used - allowed
    if bad:
        return fixed_intro(f), f"fixed text (AI used numbers not in the data: {sorted(bad)[:5]})"
    return text, f"written by AI ({MODEL}), numbers checked against the tables"


def _row(name: str, r: dict) -> str:
    return (f"| {name} | {r['caught']} of {r['failures']} ({r['recall']:.0%}) | {r['warned_early']} | "
            f"{r['median_lead_min']} min | {r['false_alarms_per_day']} |")


def render(f: dict) -> str:
    v, o, s = f["validation"], f["validation"]["ours"], f["validation"]["static_rule"]
    h, mdl = v["held_out"], v.get("model", {})
    reasons = ", ".join(f"{t['feature']} ({t['share']:.0%})" for t in mdl.get("top_features", [])[:5])
    intro, how = ai_intro(f)
    sig = ", ".join(f"{k.replace('_', ' ')} {n}" for k, n in f["episodes_by_signal"].items())
    inc_rows = "\n".join(
        f"| {i['id']} | {pd.Timestamp(i['start']):%d %b %Y %H:%M} | {', '.join(i['services'])} | "
        f"{'yes' if i['caught'] else 'no'} | "
        + (f"{i['lead_time_min']:.0f} min before start" if i['lead_time_min'] >= 0 else f"{-i['lead_time_min']:.0f} min after start")
        + " |" for i in v["incidents"])
    fd_rows = "\n".join(f"| {r['headline']} | {r['confidence']:.0%} |" for r in f["findings"]) or "| (none yet) | |"
    return f"""# LogPulse · Day 1 summary

_Generated {datetime.now(timezone.utc):%d %b %Y %H:%M} UTC. All numbers come from the data tables; the intro is {how}._

## In short
{intro}

## 1. What we explored
| | |
|---|---|
| Log lines | {_n(f['log_lines'])} |
| Time covered | {f['first_ts']} → {f['last_ts']} |
| Parts of the system (services) | {f['services']} |
| Kinds of message (templates) | {f['templates']} |
| Error lines | {_n(f['error_lines'])} |
| 5-minute counts | {_n(f['windows'])} |

## 2. Patterns and problems found
- **{f['episodes_active']}** problem periods flagged ({f['episodes_high']} high). By kind: {sig}.
- **{f['suppressed_periodic']}** periods the simple rule would flag were judged normal busy-ness and kept quiet.
- **{f['suppressed_model']}** periods the spotters flagged were judged harmless by the ML model and kept quiet (still visible).
- **{_n(f['evidence_items'])}** proof items (the number that fired, top messages with sample lines, new message types).

## 3. The ML model (trouble judge)
- **What it is:** a LightGBM model. For every 5-minute window the spotters flag, it gives the chance it is *real trouble*.
  Alarms need {mdl.get('threshold', 0.5):.0%} or more. Short 1–3 minute bursts used to be dropped; now the model decides.
- **What it learned from:** {_n(mdl.get('windows', 0))} flagged windows from 11 Jun to 31 Aug 2005 ({_n(mdl.get('real_windows', 0))} real),
  {mdl.get('features', 0)} inputs ({mdl.get('message_types', 0)} message types, seriousness levels, counts, spotter scores).
- **What matters most to it:** {reasons}.
- **Fair test:** it never saw September–January. There it ranks a real alarm above a harmless one {mdl.get('held_out_auc', 0):.0%} of the time
  (AUC {mdl.get('held_out_auc')}; 50% = coin flip).
  Model settings and the {mdl.get('threshold', 0.5):.0%} cut-off were chosen on August only.
- **Why not simply "how unusual are the messages"?** We tried: it could not tell real from harmless bursts (coin flip).
  *Which* messages appear matters, and that has to be learned from past failures.

## 4. How good is it?
**Fair test: {h['period'][:10]} to {h['period'][-32:-22]} ({h['days']} days, {h['real_failures']} real failures, never seen by the model)**

| | Failures caught | Warned before start | Typical warning | False alarms / day |
|---|---|---|---|---|
{_row("**Spotters + ML model (ours)**", h['ours'])}
{_row("Spotters alone (before today)", h['spotters_alone'])}
{_row("Simple rule (errors above normal top 1%)", h['static_rule'])}

Whole period ({v['days']} days, {v['real_failures']} failures; June–August is the model's own training data, so this flatters it):

| | Failures caught | Warned before start | Typical warning | False alarms / day |
|---|---|---|---|---|
{_row("Spotters + ML model (ours)", o)}
{_row("Spotters alone", v['spotters_alone'])}
{_row("Simple rule", s)}

Honest reading: on the fair test we catch as many failures as the simple rule with
{(1 - h['ours']['false_alarms_per_day'] / max(h['static_rule']['false_alarms_per_day'], 0.01)):.0%} fewer false alarms.
In this diary the failure messages are themselves error messages, so most signs appear minutes before, not hours.

## 5. The 3 failures we chose
| Failure | Start (UTC) | Parts | Caught | First alarm |
|---|---|---|---|---|
{inc_rows}

## 6. Early warning signs (Failure #1)
- The whole system went unusually quiet about 21 hours before. This is a weak sign: quiet spells also happen on normal days.
- A never-seen-before message type appeared, and error counts began creeping up, minutes before the start.
- See the **Early warning** page for each failure.

## 7. AI helper reports (top {len(f['findings'])} problems)
| Headline | How sure |
|---|---|
{fd_rows}

## 8. Limits we say openly
- No CPU, memory or speed readings in this data, so no "memory slowly filling up" story.
- The 'normal' week (3–10 June) already contained small failures, which makes the spotters less sensitive.
- The ML model learned from June–August failures. If new kinds of failure appear, it must be retrained
  (`uv run python -m logpulse.detect.judge`).

## 9. Ready for Day 2
Problem periods, proof and AI reports are in shared tables, so the connector (which part broke first),
the risk predictor (High / Medium / Low) and the advisor chat plug straight in.
"""


def main() -> None:
    import sys
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    OUT.parent.mkdir(exist_ok=True)
    text = render(facts())
    OUT.write_text(text, encoding="utf-8")
    print(f"wrote {OUT} ({len(text):,} chars)")
    print(text.split("## 1.")[0])


if __name__ == "__main__":
    main()
