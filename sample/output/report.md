# merge-check report

> **Synthetic sample data.** Every id, email and date here is made up.

Read only. Nothing in HubSpot or any other tool was sent, cancelled or changed.

- as of: 2026-12-01
- merge log: 9 merges (4 old rule = new id, 5 new rule = kept id)
- rule used for this run: as labelled on each log row
- email verification: not used

## Before / after

| | count |
|---|---|
| pending jobs | 14 |
| contact ids with pending jobs (before mapping) | 14 |
| people with pending jobs (after mapping) | 8 |
| people with 2+ pending jobs | 5 |
| ...of which caused by a merge | 5 |
| jobs to drop | 6 |
| pending jobs after fix | 8 |

## Risk (flagged people)

| high | medium | low |
|---|---|---|
| 2 | 1 | 2 |

high = emailed in the last 7 days. medium = in an active sequence, or 3+ jobs. low = everything else.

## Replay under each rule

Which jobs collide does not depend on the rule; what changes is the surviving id and whether the id a job was queued under is still a live record.

| replay | people with 2+ jobs | jobs to drop | jobs queued under a merged-away id |
|---|---|---|---|
| as labelled | 5 | 6 | 10 |
| all old (new id) | 5 | 6 | 12 |
| all new (kept id) | 5 | 6 | 9 |

## Flagged people

| surviving id | rule | risk | jobs | keep | reason |
|---|---|---|---|---|---|
| 1005 | old | high | J01 (1001), J02 (1002), J03 (1004) | J01 | emailed 4 days ago (2026-11-27); in an active sequence (step 3); 3 pending jobs |
| 4001 | new | high | J08 (4001), J09 (4002) | J08 | emailed 2 days ago (2026-11-29); in an active sequence (step 1); 2 pending jobs |
| 2001 | new | medium | J04 (2002), J05 (2003) | J04 | in an active sequence (step 2); 2 pending jobs |
| 3003 | mixed | low | J06 (3002), J07 (3004) | J06 | 2 pending jobs; not emailed in last 7 days, no active sequence |
| 6001 | new | low | J12 (6002), J13 (6001) | J12 | 2 pending jobs; not emailed in last 7 days, no active sequence |
