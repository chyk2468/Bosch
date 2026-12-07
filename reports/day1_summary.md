# LogPulse · Day 1 summary

_Generated 07 Dec 2026 09:35 UTC. All numbers come from the data tables; the intro is written by AI (groq/openai/gpt-oss-120b), numbers checked against the tables._

## In short
We read 4,747,963 log lines covering 11 services and 397 templates from 03 Jun 2005 to 04 Jan 2006.  
When a problem spotter raised a hand, a machine‑learning model that had only learned from failures between 11 Jun and 31 Aug 2005 decided whether it was real trouble.  
During the test months of 01 Sep 2005 to 04 Jan 2006, our tool caught 100% of the 115 failures with 1.03 false alarms per day, while spotters without the model caught only 57.4% with 0.93 false alarms per day.  
A simple comparison rule (not ours) also caught 100% of the failures but produced more false alarms, about 1.39 per day.  
The AI helper wrote 10 reports that cite this proof.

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
- **879** problem periods flagged (847 high). By kind: error spike 778, error drift 69, new template 20, volume drop 10, volume spike 2.
- **48** periods the simple rule would flag were judged normal busy-ness and kept quiet.
- **158** periods the spotters flagged were judged harmless by the ML model and kept quiet (still visible).
- **2,984** proof items (the number that fired, top messages with sample lines, new message types).

## 3. The ML model (trouble judge)
- **What it is:** a LightGBM model. For every 5-minute window the spotters flag, it gives the chance it is *real trouble*.
  Alarms need 50% or more. Short 1–3 minute bursts used to be dropped; now the model decides.
- **What it learned from:** 1,489 flagged windows from 11 Jun to 31 Aug 2005 (695 real),
  205 inputs (179 message types, seriousness levels, counts, spotter scores).
- **What matters most to it:** FATAL lines (37%), INFO lines (11%), part is APP (9%), unusual number of messages (6%), number of messages (5%).
- **Fair test:** it never saw September–January. There it ranks a real alarm above a harmless one 79% of the time
  (AUC 0.786; 50% = coin flip).
  Model settings and the 50% cut-off were chosen on August only.
- **Why not simply "how unusual are the messages"?** We tried: it could not tell real from harmless bursts (coin flip).
  *Which* messages appear matters, and that has to be learned from past failures.

## 4. How good is it?
**Fair test: 2005-09-01 to 2006-01-04 (125.7 days, 115 real failures, never seen by the model)**

| | Failures caught | Warned before start | Typical warning | False alarms / day |
|---|---|---|---|---|
| **Spotters + ML model (ours)** | 115 of 115 (100%) | 105 | 3.2 min | 1.03 |
| Spotters alone (before today) | 66 of 115 (57%) | 55 | 4.1 min | 0.93 |
| Simple rule (errors above normal top 1%) | 115 of 115 (100%) | 106 | 3.0 min | 1.39 |

Whole period (207.7 days, 177 failures; June–August is the model's own training data, so this flatters it):

| | Failures caught | Warned before start | Typical warning | False alarms / day |
|---|---|---|---|---|
| Spotters + ML model (ours) | 177 of 177 (100%) | 166 | 3.2 min | 0.85 |
| Spotters alone | 108 of 177 (61%) | 94 | 4.1 min | 0.9 |
| Simple rule | 177 of 177 (100%) | 166 | 3.2 min | 1.48 |

Honest reading: on the fair test we catch as many failures as the simple rule with
26% fewer false alarms.
In this diary the failure messages are themselves error messages, so most signs appear minutes before, not hours.

## 5. The 3 failures we chose
| Failure | Start (UTC) | Parts | Caught | First alarm |
|---|---|---|---|---|
| INC-001 | 12 Jun 2005 00:17 | KERNEL | yes | 3 min before start |
| INC-002 | 14 Jun 2005 16:05 | KERNEL | yes | 0 min before start |
| INC-003 | 01 Sep 2005 04:02 | BGLMASTER, KERNEL | yes | 23 min after start |

## 6. Early warning signs (Failure #1)
- The whole system went unusually quiet about 21 hours before. This is a weak sign: quiet spells also happen on normal days.
- A never-seen-before message type appeared, and error counts began creeping up, minutes before the start.
- See the **Early warning** page for each failure.

## 7. AI helper reports (top 10 problems)
| Headline | How sure |
|---|---|
| Massive surge in data TLB error interrupts spikes kernel error rate | 85% |
| Sudden kernel error surge with new fatal templates | 85% |
| Sudden kernel error spike linked to massive Lustre mount failures | 96% |
| Sudden surge of previously unseen kernel errors | 85% |
| Kernel error rate spiked to 100% with flood of new error messages | 90% |
| System log volume collapsed to 2 entries vs 10,509 expected | 80% |
| SYSTEM log volume fell to zero for an hour (22:00‑23:00 UTC) | 80% |
| Sudden 100% drop in system log volume for one hour | 75% |
| Complete loss of system logs for one hour | 80% |
| Massive drop in SYSTEM log volume at 22:00 UTC | 80% |

## 8. Limits we say openly
- No CPU, memory or speed readings in this data, so no "memory slowly filling up" story.
- The 'normal' week (3–10 June) already contained small failures, which makes the spotters less sensitive.
- The ML model learned from June–August failures. If new kinds of failure appear, it must be retrained
  (`uv run python -m logpulse.detect.judge`).

## 9. Ready for Day 2
Problem periods, proof and AI reports are in shared tables, so the connector (which part broke first),
the risk predictor (High / Medium / Low) and the advisor chat plug straight in.
