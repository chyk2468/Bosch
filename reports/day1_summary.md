# LogPulse · Day 1 summary

_Generated 07 Dec 2026 09:06 UTC. All numbers come from the data tables; the intro is written by AI (groq/openai/gpt-oss-120b), numbers checked against the tables._

## In short
We read 4,747,963 log lines from 11 services and 397 templates covering the period from 03 Jun 2005 to 04 Jan 2006. Our tool caught all three failures we examined, detecting 108 of the 177 real failures for an overall catch rate of 61% and generating about 0.9 false alarms each day. In comparison, the simple comparison rule caught every one of the 177 real failures (a 100% catch rate) but produced more false alarms, roughly 1.48 per day, showing the trade‑off between completeness and noise. The AI helper wrote ten reports that cite the evidence and proof for each finding.

## 1. What we explored
| | |
|---|---|
| Log lines | 4,747,963 |
| Time covered | 03 Jun 2005 → 04 Jan 2006 |
| Parts of the system (services) | 11 |
| Kinds of message (templates) | 397 |
| Error lines | 1,765,886 |
| 5-minute counts | 680,251 |

## 2. Patterns and problems found
- **530** problem periods flagged (454 high). By kind: error spike 353, error drift 101, volume spike 38, new template 28, volume drop 10.
- **48** periods the simple rule would flag were judged normal busy-ness and kept quiet.
- **1,101** proof items (the number that fired, top messages with sample lines, new message types).

## 3. How good is it? (tested on 177 real failures, 207.7 days)
| | Our tool | Simple rule (errors above normal top 1%) |
|---|---|---|
| Failures caught | 108 of 177 (61%) | 177 of 177 (100%) |
| Warned before start | 94 | 166 |
| Typical warning time | 4.1 min | 3.2 min |
| False alarms per day | 0.9 | 1.48 |

Honest reading: the simple rule catches more, but raises about 1.6× as many false alarms.
In this diary the failure messages are themselves error messages, so most signs appear minutes before, not hours.

## 4. The 3 failures we chose
| Failure | Start (UTC) | Parts | Caught | First alarm |
|---|---|---|---|---|
| INC-001 | 12 Jun 2005 00:17 | KERNEL | yes | 3 min before start |
| INC-002 | 14 Jun 2005 16:05 | KERNEL | yes | 0 min before start |
| INC-003 | 01 Sep 2005 04:02 | BGLMASTER, KERNEL | yes | 83 min after start |

## 5. Early warning signs (Failure #1)
- The whole system went unusually quiet about 21 hours before. This is a weak sign: quiet spells also happen on normal days.
- A never-seen-before message type appeared, and error counts began creeping up, minutes before the start.
- See the **Early warning** page for each failure.

## 6. AI helper reports (top 10 problems)
| Headline | How sure |
|---|---|
| Spike in kernel error_rate driven by massive data TLB error interrupts | 80% |
| Sudden spike in kernel error_rate and data storage interrupts | 80% |
| Sudden kernel error spike linked to Lustre mount failures | 90% |
| Sudden KERNEL error_rate spike with flood of new log templates | 80% |
| Sudden spike in kernel error messages | 80% |
| SYSTEM log volume collapsed to near‑zero for one hour | 80% |
| SYSTEM log volume fell to zero for an hour (22:00‑23:00 UTC) | 70% |
| Sudden drop in system log volume to near zero | 90% |
| SYSTEM log volume fell to zero for an hour | 60% |
| System log volume collapsed to 2 entries, dominated by cache parity error | 70% |

## 7. Limits we say openly
- No CPU, memory or speed readings in this data, so no "memory slowly filling up" story.
- The 'normal' week (3–10 June) already contained small failures, which makes the spotters less sensitive.

## 8. Ready for Day 2
Problem periods, proof and AI reports are in shared tables, so the connector (which part broke first),
the risk predictor (High / Medium / Low) and the advisor chat plug straight in.
