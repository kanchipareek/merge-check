"""Map queued jobs to surviving records, flag duplicates, rate risk, pick a keeper."""
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date

RECENT_DAYS = 7


@dataclass
class Person:
    surviving_id: str
    jobs: list
    merge_rule: str = ""
    risk: str = ""
    reason: str = ""
    keep: object = None
    drops: list = field(default_factory=list)
    keep_note: str = ""

    @property
    def caused_by_merge(self):
        return len({j.contact_id for j in self.jobs}) > 1


def group_jobs(jobs, replay):
    groups = defaultdict(list)
    for j in jobs:
        groups[replay.resolve(j.contact_id)].append(j)
    return groups


def rate_risk(jobs, as_of):
    """Return (level, one-line reason). No scores, just the facts behind it."""
    emailed = [j.last_emailed_date for j in jobs
               if j.last_emailed_date and 0 <= (as_of - j.last_emailed_date).days <= RECENT_DAYS]
    steps = [j.sequence_step for j in jobs if j.sequence_step > 0]
    n = len(jobs)

    parts = []
    if emailed:
        last = max(emailed)
        days = (as_of - last).days
        parts.append(f"emailed {days} day{'s' if days != 1 else ''} ago ({last})")
    if steps:
        parts.append(f"in an active sequence (step {max(steps)})")
    parts.append(f"{n} pending jobs")

    if emailed:
        level = "high"
    elif steps or n >= 3:
        level = "medium"
    else:
        level = "low"
        parts.append(f"not emailed in last {RECENT_DAYS} days, no active sequence")
    return level, "; ".join(parts)


def _sort_key(job):
    # most advanced step first, then earliest queued, then job id for stability
    return (-job.sequence_step, job.queued_date or date.max, job.job_id)


def pick_keep(jobs, email_status=None):
    """Return (keep_job, note). Prefer a job whose email is verified valid when
    merged records carry different emails; then the most advanced sequence step;
    then the earliest queued."""
    candidates = jobs
    note = ""
    emails = {j.email for j in jobs if j.email}
    if email_status and len(emails) > 1:
        valid = [j for j in jobs if email_status.get(j.email) == "valid"]
        if valid and len(valid) < len(jobs):
            candidates = valid
            note = "email verified valid"
    keep = min(candidates, key=_sort_key)
    if not note:
        if keep.sequence_step > 0:
            note = f"most advanced sequence step, {keep.sequence_step}"
        else:
            note = f"earliest queued, {keep.queued_date}" if keep.queued_date else "first job"
    elif keep.sequence_step > 0:
        note += f", sequence step {keep.sequence_step}"
    return keep, note


def analyze(jobs, replay, as_of, email_status=None):
    """Return (all_groups, flagged_people)."""
    groups = group_jobs(jobs, replay)
    flagged = []
    for sid, group in sorted(groups.items()):
        if len(group) < 2:
            continue
        p = Person(surviving_id=sid, jobs=group, merge_rule=replay.rules_for(sid))
        p.risk, p.reason = rate_risk(group, as_of)
        p.keep, p.keep_note = pick_keep(group, email_status)
        p.drops = [j for j in group if j is not p.keep]
        flagged.append(p)
    order = {"high": 0, "medium": 1, "low": 2}
    flagged.sort(key=lambda p: (order[p.risk], p.surviving_id))
    return groups, flagged


def drop_note(person, job, email_status=None):
    """Plain sentence a revops person can act on."""
    text = f"drop queued job {job.job_id} for contact {job.contact_id}"
    if job.contact_id != person.surviving_id:
        text += f" (now merged into {person.surviving_id})"
    last = max((j.last_emailed_date for j in person.jobs if j.last_emailed_date), default=None)
    if last:
        text += f", person already emailed on {last}"
    if email_status and email_status.get(job.email) == "invalid":
        text += f", email {job.email} verified invalid"
    text += f"; keeping job {person.keep.job_id} ({person.keep_note})"
    return text
