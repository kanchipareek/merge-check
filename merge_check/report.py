"""Write the fix list csv and the markdown report."""
import csv
from collections import Counter

from .analyze import analyze, drop_note
from .merges import Replay

FIX_COLUMNS = [
    "action", "surviving_id", "job_id", "contact_id", "email", "job_type",
    "queued_date", "sequence_step", "last_emailed_date", "risk", "merge_rule", "note",
]


def fix_rows(flagged, email_status=None):
    rows = []
    for p in flagged:
        for action, job in [("keep", p.keep)] + [("drop", j) for j in p.drops]:
            if action == "keep":
                note = f"keep queued job {job.job_id} for {p.surviving_id} ({p.keep_note}); {p.reason}"
            else:
                note = drop_note(p, job, email_status)
            rows.append({
                "action": action,
                "surviving_id": p.surviving_id,
                "job_id": job.job_id,
                "contact_id": job.contact_id,
                "email": job.email,
                "job_type": job.job_type,
                "queued_date": job.queued_date or "",
                "sequence_step": job.sequence_step or "",
                "last_emailed_date": job.last_emailed_date or "",
                "risk": p.risk,
                "merge_rule": p.merge_rule or "none",
                "note": note,
            })
    return rows


def write_fix_list(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIX_COLUMNS)
        w.writeheader()
        w.writerows(rows)


def summarize(jobs, merges, as_of, mode, email_status=None):
    replay = Replay(merges, mode)
    groups, flagged = analyze(jobs, replay, as_of, email_status)
    dropped = sum(len(p.drops) for p in flagged)
    return {
        "replay": replay,
        "flagged": flagged,
        "jobs": len(jobs),
        "ids_before": len({j.contact_id for j in jobs}),
        "people_after": len(groups),
        "flagged_count": len(flagged),
        "from_merge": sum(1 for p in flagged if p.caused_by_merge),
        "dropped": dropped,
        "after_fix": len(jobs) - dropped,
        "stale_ids": sum(1 for j in jobs if not replay.is_live(j.contact_id)),
        "risk": Counter(p.risk for p in flagged),
    }


def _email_line(email_status):
    if not email_status:
        return "not used"
    counts = Counter(s if s in ("valid", "invalid") else "other" for s in email_status.values())
    line = f"used ({counts['valid']} valid, {counts['invalid']} invalid, {counts['other']} catch-all/unknown)"
    if not counts["valid"] and not counts["invalid"]:
        line += "; no clear answers, so keep/drop used sequence step and queue date only"
    return line


def render_report(jobs, merges, as_of, mode, email_status=None, synthetic=False):
    main = summarize(jobs, merges, as_of, mode, email_status)
    rules = Counter(m.rule for m in merges)
    lines = ["# merge-check report", ""]
    if synthetic:
        lines += ["> **Synthetic sample data.** Every id, email and date here is made up.", ""]
    lines += [
        "Read only. Nothing in HubSpot or any other tool was sent, cancelled or changed.",
        "",
        f"- as of: {as_of}",
        f"- merge log: {len(merges)} merges ({rules['old']} old rule = new id, "
        f"{rules['new']} new rule = kept id)",
        f"- rule used for this run: {'as labelled on each log row' if mode == 'log' else 'all ' + mode}",
        f"- email verification: {_email_line(email_status)}",
        "",
        "## Before / after",
        "",
        "| | count |",
        "|---|---|",
        f"| pending jobs | {main['jobs']} |",
        f"| contact ids with pending jobs (before mapping) | {main['ids_before']} |",
        f"| people with pending jobs (after mapping) | {main['people_after']} |",
        f"| people with 2+ pending jobs | {main['flagged_count']} |",
        f"| ...of which caused by a merge | {main['from_merge']} |",
        f"| jobs to drop | {main['dropped']} |",
        f"| pending jobs after fix | {main['after_fix']} |",
        "",
        "## Risk (flagged people)",
        "",
        "| high | medium | low |",
        "|---|---|---|",
        f"| {main['risk']['high']} | {main['risk']['medium']} | {main['risk']['low']} |",
        "",
        "high = emailed in the last 7 days. medium = in an active sequence, or 3+ jobs. "
        "low = everything else.",
        "",
        "## Replay under each rule",
        "",
        "Which jobs collide does not depend on the rule; what changes is the surviving id "
        "and whether the id a job was queued under is still a live record.",
        "",
        "| replay | people with 2+ jobs | jobs to drop | jobs queued under a merged-away id |",
        "|---|---|---|---|",
    ]
    for label, m in [("as labelled", "log"), ("all old (new id)", "old"), ("all new (kept id)", "new")]:
        s = main if m == mode else summarize(jobs, merges, as_of, m, email_status)
        lines.append(f"| {label} | {s['flagged_count']} | {s['dropped']} | {s['stale_ids']} |")

    lines += ["", "## Flagged people", ""]
    if main["flagged"]:
        lines += ["| surviving id | rule | risk | jobs | keep | reason |", "|---|---|---|---|---|---|"]
        for p in main["flagged"]:
            ids = ", ".join(f"{j.job_id} ({j.contact_id})" for j in p.jobs)
            lines.append(f"| {p.surviving_id} | {p.merge_rule or 'none'} | {p.risk} | {ids} | "
                         f"{p.keep.job_id} | {p.reason} |")
    else:
        lines.append("None.")

    if main["replay"].warnings:
        lines += ["", "## Merge log warnings", ""]
        lines += [f"- {w}" for w in main["replay"].warnings]
    lines.append("")
    return "\n".join(lines), main
