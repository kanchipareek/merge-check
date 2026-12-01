# merge-check

**For:** anyone whose sequencer, sync script or outreach tool queues jobs by HubSpot contact id.<br>
**Problem:** when two HubSpot contacts merge, the jobs queued for each can both stay pending, so one person ends up with two.<br>
**Run:** `merge-check --jobs pending_jobs.csv --merges merge_log.csv` (read only; writes a fix list and a report)

![merge-check sample report, synthetic data](docs/sample-report.png)

<sub>Sample report from fully synthetic data.</sub>

merge-check reads two exports, your outside tool's pending jobs (sequencer steps, sync jobs, anything queued by HubSpot contact id) and a HubSpot contact merge log, and tells you which people now have two or more pending jobs because their records were merged. It replays every merge, follows merge chains, and maps each queued job to the record that survived, under the old rule (a merge creates a new id), the new rule (the primary record keeps its id), or a mix of both in one log. Each flagged person gets a risk level (high / medium / low) with a one-line reason, and one job is picked to keep: the most advanced sequence step, else the earliest queued, preferring a verified-valid email when the merged records had different emails. The output is a fix list csv with one row per action and a short markdown report. It is read only: it never sends, cancels or changes anything in HubSpot or any other tool.

## What HubSpot announced

Source: [HubSpot developer changelog, Nov 24 2026](https://developers.hubspot.com/changelog/breaking-change-primary-record-id-now-preserved-after-merge). In HubSpot's words, after the change "the primary record's ID becomes the permanent canonical ID."

- Today, merging two CRM records generates a brand-new record id. After the change, no new id is generated; the primary record keeps its id, and the secondary record's old id becomes a forward reference that resolves to the primary.
- HubSpot calls it a breaking change. The merge endpoint returns the primary's id, merge webhook events carry the primary's id, and HubSpot tells integrations to check `mergedObjectIds` on the merge event rather than expect a new id.
- It is opt-in now through a beta merge endpoint (`/crm/2027-03-beta/objects/{objectType}/merge`); opting in changes merge behaviour for the whole portal, and you can opt out before the deadline. (The changelog's timeline lists the public beta from Aug 21 2026.)
- On March 1 2027 all portals move to the new behaviour, with no opt-out. It applies to all API versions and the UI at once.

HubSpot does not say anything about duplicate jobs in outside tools. That part is this tool's concern: a sequencer or sync script that queued work under both record ids can end up with two pending jobs for the same person once the records merge. How often that happens depends on your data; merge-check counts it rather than guessing.

## Use

```
pip install -e .
merge-check --jobs pending_jobs.csv --merges merge_log.csv --out out
```

Options: `--email-status file` (email,status rows, e.g. from the deepline step), `--as-of YYYY-MM-DD` (default today), `--rule log|old|new` (default `log` = use each row's label), `--synthetic` (labels the report).

Inputs can be csv or json (a list of objects).

- **pending_jobs**: `job_id, contact_id, email, job_type, queued_date, last_emailed_date, sequence_step`
- **merge_log**: `merged_ids` (`;`-separated, or a list in json), `surviving_id, merge_date, rule` where rule is `old` (new id created) or `new` (kept id)

Risk levels: **high** = the person was emailed in the last 7 days; **medium** = in an active sequence, or 3+ pending jobs; **low** = everything else. There are no numeric scores.

Run the tests with `python -m pytest`.

## Optional: email checks with deepline

When merged records carry different emails, merge-check can prefer the one that still works. The [deepline/](deepline/) plays seed real people with Deepline's free people search, `merge_check.synth` turns them into synthetic duplicate records (work email + personal-style email, or old company + new company), and a second play checks which emails are deliverable. Nothing is sent to anyone. Everything they produce goes in `local/`, which is gitignored; this repo only ships the made-up data in `sample/`.

```
deepline run deepline/seed_people.play.ts --input-file local/seed_input.json --dry-run
deepline run deepline/seed_people.play.ts --input-file local/seed_input.json --json-out local/seed.json --max-credits 10
python -m merge_check.synth local/seed.json --out local
deepline run deepline/verify_emails.play.ts --input-file local/verify_input.json --dry-run
deepline run deepline/verify_emails.play.ts --input-file local/verify_input.json --csv-out local/email_status.csv --max-credits 10
merge-check --jobs local/pending_jobs.csv --merges local/merge_log.csv --email-status local/email_status.csv --out local/out
```

## Sample report

**Synthetic data.** Every id, email and date below is made up (emails use the reserved `.example` domain). Files: [sample/](sample/).

```
merge-check --jobs sample/pending_jobs.csv --merges sample/merge_log.csv --as-of 2026-12-01 --synthetic --out sample/output
```

| | count |
|---|---|
| pending jobs | 14 |
| contact ids with pending jobs (before mapping) | 14 |
| people with pending jobs (after mapping) | 8 |
| people with 2+ pending jobs | 5 |
| ...of which caused by a merge | 5 |
| jobs to drop | 6 |
| pending jobs after fix | 8 |

| surviving id | rule | risk | jobs | keep | reason |
|---|---|---|---|---|---|
| 1005 | old | high | J01 (1001), J02 (1002), J03 (1004) | J01 | emailed 4 days ago (2026-11-27); in an active sequence (step 3); 3 pending jobs |
| 4001 | new | high | J08 (4001), J09 (4002) | J08 | emailed 2 days ago (2026-11-29); in an active sequence (step 1); 2 pending jobs |
| 2001 | new | medium | J04 (2002), J05 (2003) | J04 | in an active sequence (step 2); 2 pending jobs |
| 3003 | mixed | low | J06 (3002), J07 (3004) | J06 | 2 pending jobs; not emailed in last 7 days, no active sequence |
| 6001 | new | low | J12 (6002), J13 (6001) | J12 | 2 pending jobs; not emailed in last 7 days, no active sequence |

Sample fix list row:

```
drop,1005,J02,1002,person01@mail.example,sequence,2026-08-28,1,,high,old,"drop queued job J02 for contact 1002 (now merged into 1005), person already emailed on 2026-11-27; keeping job J01 (most advanced sequence step, 3)"
```

Full output: [sample/output/report.md](sample/output/report.md), [sample/output/fix_list.csv](sample/output/fix_list.csv).
