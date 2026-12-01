"""Read pending jobs, merge logs and email status files (csv or json)."""
import csv
import json
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path


@dataclass
class Job:
    job_id: str
    contact_id: str
    email: str
    job_type: str
    queued_date: date | None
    last_emailed_date: date | None
    sequence_step: int  # 0 = not in a sequence


@dataclass
class Merge:
    merged_ids: list[str]
    surviving_id: str
    merge_date: date | None
    rule: str  # "old" = new id created, "new" = primary id kept
    order: int = 0  # position in the log, breaks ties on the same date


def read_rows(path):
    """Return a list of dicts with lowercase keys from a .csv or .json file."""
    p = Path(path)
    if p.suffix.lower() == ".json":
        data = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            # allow {"rows": [...]} or {"pending_jobs": [...]}
            data = next((v for v in data.values() if isinstance(v, list)), [])
    else:
        with p.open(newline="", encoding="utf-8-sig") as f:
            data = list(csv.DictReader(f))
    return [{str(k).strip().lower(): v for k, v in row.items()} for row in data]


def _text(value):
    return "" if value is None else str(value).strip()


def parse_date(value):
    s = _text(value)
    if not s:
        return None
    try:
        return date.fromisoformat(s[:10])
    except ValueError:
        raise ValueError(f"bad date {s!r}, expected YYYY-MM-DD")


def _int(value):
    s = _text(value)
    return int(float(s)) if s else 0


def split_ids(value):
    if isinstance(value, list):
        return [_text(v) for v in value if _text(v)]
    return [p for p in re.split(r"[;|,\s]+", _text(value)) if p]


def load_jobs(path):
    jobs = []
    for i, row in enumerate(read_rows(path), start=1):
        contact_id = _text(row.get("contact_id"))
        if not contact_id:
            raise ValueError(f"{path}: row {i} has no contact_id")
        jobs.append(Job(
            job_id=_text(row.get("job_id")) or f"row{i}",
            contact_id=contact_id,
            email=_text(row.get("email")).lower(),
            job_type=_text(row.get("job_type")),
            queued_date=parse_date(row.get("queued_date")),
            last_emailed_date=parse_date(row.get("last_emailed_date")),
            sequence_step=_int(row.get("sequence_step")),
        ))
    return jobs


def load_merges(path):
    merges = []
    for i, row in enumerate(read_rows(path), start=1):
        rule = _text(row.get("rule")).lower()
        if rule not in ("old", "new"):
            raise ValueError(f"{path}: row {i} rule must be 'old' or 'new', got {rule!r}")
        merges.append(Merge(
            merged_ids=split_ids(row.get("merged_ids")),
            surviving_id=_text(row.get("surviving_id")),
            merge_date=parse_date(row.get("merge_date")),
            rule=rule,
            order=i,
        ))
    return merges


def load_email_status(path):
    """email -> status ("valid", "invalid", or anything else = unknown)."""
    return {
        _text(r.get("email")).lower(): _text(r.get("status")).lower()
        for r in read_rows(path)
        if _text(r.get("email"))
    }
