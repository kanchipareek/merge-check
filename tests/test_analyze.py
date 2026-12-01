from datetime import date

from merge_check.analyze import analyze, drop_note, pick_keep, rate_risk
from merge_check.loaders import Job, Merge
from merge_check.merges import Replay

AS_OF = date(2026, 12, 1)


def job(jid, cid, email="", queued=None, emailed=None, step=0):
    return Job(jid, cid, email, "sequence", queued, emailed, step)


def test_high_risk_when_emailed_in_last_7_days():
    level, reason = rate_risk([job("1", "A", emailed=date(2026, 11, 28)), job("2", "B")], AS_OF)
    assert level == "high"
    assert "emailed 3 days ago (2026-11-28)" in reason
    assert "2 pending jobs" in reason


def test_email_8_days_ago_is_not_recent():
    level, _ = rate_risk([job("1", "A", emailed=date(2026, 11, 23)), job("2", "B")], AS_OF)
    assert level == "low"


def test_medium_for_active_sequence_or_three_jobs():
    assert rate_risk([job("1", "A", step=2), job("2", "B")], AS_OF)[0] == "medium"
    assert rate_risk([job("1", "A"), job("2", "B"), job("3", "C")], AS_OF)[0] == "medium"


def test_keep_most_advanced_step_then_earliest_queued():
    a = job("1", "A", queued=date(2026, 1, 1), step=1)
    b = job("2", "B", queued=date(2026, 2, 1), step=3)
    assert pick_keep([a, b])[0] is b
    c = job("3", "C", queued=date(2026, 1, 5))
    d = job("4", "D", queued=date(2026, 1, 2))
    assert pick_keep([c, d])[0] is d


def test_verified_email_wins_over_step():
    a = job("1", "A", "old@corp.example", step=3)
    b = job("2", "B", "new@mail.example", step=1)
    keep, note = pick_keep([a, b], {"old@corp.example": "invalid", "new@mail.example": "valid"})
    assert keep is b
    assert "verified valid" in note


def test_email_status_ignored_when_all_same_email():
    a = job("1", "A", "x@corp.example", step=3)
    b = job("2", "B", "x@corp.example", step=1)
    assert pick_keep([a, b], {"x@corp.example": "valid"})[0] is a


def test_analyze_flags_only_people_with_two_plus_jobs():
    replay = Replay([Merge(["A", "B"], "A", date(2026, 1, 1), "new")])
    jobs = [job("1", "A", queued=date(2026, 1, 2)), job("2", "B", queued=date(2026, 1, 3)), job("3", "Z")]
    groups, flagged = analyze(jobs, replay, AS_OF)
    assert len(groups) == 2
    assert [p.surviving_id for p in flagged] == ["A"]
    p = flagged[0]
    assert p.caused_by_merge and p.keep.job_id == "1" and [d.job_id for d in p.drops] == ["2"]
    assert drop_note(p, p.drops[0]).startswith("drop queued job 2 for contact B (now merged into A)")
