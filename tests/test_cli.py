import csv
import json
from pathlib import Path

from merge_check.cli import main

SAMPLE = Path(__file__).parent.parent / "sample"


def run(tmp_path, *extra):
    args = ["--jobs", str(SAMPLE / "pending_jobs.csv"), "--merges", str(SAMPLE / "merge_log.csv"),
            "--as-of", "2026-12-01", "--out", str(tmp_path), "--synthetic", *extra]
    assert main(args) == 0
    rows = list(csv.DictReader(open(tmp_path / "fix_list.csv", encoding="utf-8")))
    return rows, (tmp_path / "report.md").read_text(encoding="utf-8")


def test_sample_run(tmp_path):
    rows, report = run(tmp_path)
    drops = [r for r in rows if r["action"] == "drop"]
    assert len(drops) == 6
    assert {r["job_id"] for r in rows if r["action"] == "keep"} == {"J01", "J04", "J06", "J08", "J12"}
    assert "Synthetic sample data" in report
    assert "| people with 2+ pending jobs | 5 |" in report
    # collisions are the same under every rule
    assert "| all old (new id) | 5 | 6 |" in report
    assert "| all new (kept id) | 5 | 6 |" in report


def test_email_status_changes_keeper(tmp_path):
    rows, report = run(tmp_path, "--email-status", str(SAMPLE / "email_status.csv"))
    keeps = {r["surviving_id"]: r["job_id"] for r in rows if r["action"] == "keep"}
    assert keeps["2001"] == "J05"  # work email verified invalid, gmail-style one valid
    assert keeps["3003"] == "J07"
    assert "email verification: used" in report


def test_json_input(tmp_path):
    jobs = [{"job_id": "1", "contact_id": "A", "queued_date": "2026-01-01"},
            {"job_id": "2", "contact_id": "B", "queued_date": "2026-01-02"}]
    merges = [{"merged_ids": ["A", "B"], "surviving_id": "A", "merge_date": "2026-02-01", "rule": "new"}]
    (tmp_path / "j.json").write_text(json.dumps(jobs))
    (tmp_path / "m.json").write_text(json.dumps(merges))
    assert main(["--jobs", str(tmp_path / "j.json"), "--merges", str(tmp_path / "m.json"),
                 "--out", str(tmp_path / "o")]) == 0
    rows = list(csv.DictReader(open(tmp_path / "o" / "fix_list.csv", encoding="utf-8")))
    assert [(r["action"], r["job_id"]) for r in rows] == [("keep", "1"), ("drop", "2")]


def test_bad_rule_is_an_error(tmp_path):
    (tmp_path / "m.csv").write_text("merged_ids,surviving_id,merge_date,rule\nA;B,A,2026-01-01,maybe\n")
    assert main(["--jobs", str(SAMPLE / "pending_jobs.csv"), "--merges", str(tmp_path / "m.csv"),
                 "--out", str(tmp_path)]) == 2
