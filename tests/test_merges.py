from datetime import date

from merge_check.loaders import Merge
from merge_check.merges import Replay


def m(ids, survivor, day, rule, order=0):
    return Merge(ids.split("+"), survivor, date(2026, 1, day), rule, order)


def test_new_rule_chain_keeps_id():
    r = Replay([m("A+B", "A", 1, "new"), m("A+D", "A", 2, "new")])
    assert {r.resolve(x) for x in "ABD"} == {"A"}
    assert r.is_live("A") and not r.is_live("B")
    assert r.rules_for("A") == "new"


def test_old_rule_chain_makes_new_ids():
    r = Replay([m("A+B", "C", 1, "old"), m("C+D", "E", 2, "old")])
    assert {r.resolve(x) for x in "ABCD"} == {"E"}
    assert not r.is_live("A") and not r.is_live("C")
    assert r.rules_for("E") == "old"


def test_mixed_chain_labels_mixed():
    r = Replay([m("A+B", "C", 1, "old"), m("C+D", "C", 2, "new")])
    assert {r.resolve(x) for x in "ABCD"} == {"C"}
    assert r.rules_for("C") == "mixed"


def test_log_order_by_date_not_file_order():
    r = Replay([m("C+D", "E", 2, "old", 1), m("A+B", "C", 1, "old", 2)])
    assert r.resolve("A") == "E"


def test_stale_id_in_later_row_still_resolves():
    # second row refers to B, which was already merged into A
    r = Replay([m("A+B", "A", 1, "new"), m("B+D", "A", 2, "new")])
    assert r.resolve("D") == "A"


def test_force_old_on_new_rows_uses_placeholder():
    r = Replay([m("A+B", "A", 1, "new")], mode="old")
    assert r.resolve("A") == r.resolve("B") == "new(A+B)"


def test_force_new_on_old_rows_keeps_first_id_and_follows_later_refs():
    r = Replay([m("A+B", "C", 1, "old"), m("C+D", "C", 2, "new")], mode="new")
    assert {r.resolve(x) for x in "ABCD"} == {"A"}


def test_warnings_for_inconsistent_rows():
    r = Replay([m("A+B", "Z", 1, "new"), m("C+D", "C", 2, "old"), Merge(["X"], "X", None, "new", 3)])
    assert len(r.warnings) == 3


def test_unmerged_id_resolves_to_itself():
    assert Replay([]).resolve("Q") == "Q"
