import json

from merge_check.cli import main as cli_main
from merge_check.synth import build, load_people, main

# fully made-up seed, same shape as the deepline seed play output
FAKE = [{"first_name": f"Test{c}", "last_name": "Person", "domain": d, "title": "ops"}
        for c, d in zip("ABCDEFGHIJ", ["alpha.example", "beta.example"] * 5)]


def test_build_makes_two_emails_per_person_and_chains():
    jobs, merges, verify = build(FAKE)
    assert len(merges) == 12  # 10 people + 2 chained second merges
    assert len(jobs) == 22
    assert {m["rule"] for m in merges} == {"old", "new"}
    assert not any(e.endswith("@gmail.com") for e in verify)
    assert "testb.person@alpha.example" in verify  # old company email for person B


def test_load_people_accepts_wrapped_result(tmp_path):
    p = tmp_path / "seed.json"
    p.write_text(json.dumps({"result": {"people": FAKE + [{"first_name": "", "last_name": "x"}]}}))
    assert len(load_people(p)) == 10


def test_synth_output_runs_through_merge_check(tmp_path):
    seed = tmp_path / "seed.json"
    seed.write_text(json.dumps({"people": FAKE}))
    assert main([str(seed), "--out", str(tmp_path)]) == 0
    assert cli_main(["--jobs", str(tmp_path / "pending_jobs.csv"), "--merges", str(tmp_path / "merge_log.csv"),
                     "--as-of", "2026-12-01", "--out", str(tmp_path / "o")]) == 0
    report = (tmp_path / "o" / "report.md").read_text(encoding="utf-8")
    assert "| people with 2+ pending jobs | 10 |" in report


def test_personal_flag_uses_gmail():
    _, _, verify = build(FAKE, personal=True)
    assert any(e.endswith("@gmail.com") for e in verify)
