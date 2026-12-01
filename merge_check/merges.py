"""Replay a merge log and resolve any contact id to its surviving record.

rule "old": merging A and B creates a new record C (surviving_id = C).
rule "new": the primary record keeps its id (A + B -> A).

mode "log" uses the rule written on each row (a portal that joined the beta
midway has both). mode "old" / "new" forces one rule on every row, to compare:
  - forcing "new" on an old-style row: the first listed merged id is treated
    as the primary.
  - forcing "old" on a new-style row: a placeholder id "new(A+B)" stands in
    for the record HubSpot would have created.
"""
from datetime import date


class Replay:
    def __init__(self, merges, mode="log"):
        if mode not in ("log", "old", "new"):
            raise ValueError("mode must be log, old or new")
        self.mode = mode
        self.parent = {}  # merged-away id -> id it was merged into
        self.rules = {}  # surviving id -> set of rules used in its chain
        self.warnings = []
        ordered = sorted(merges, key=lambda m: (m.merge_date or date.min, m.order))
        for m in ordered:
            self._apply(m)

    def resolve(self, contact_id):
        seen = set()
        while contact_id in self.parent and contact_id not in seen:
            seen.add(contact_id)
            contact_id = self.parent[contact_id]
        return contact_id

    def is_live(self, contact_id):
        """True if this id was never merged away."""
        return contact_id not in self.parent

    def rules_for(self, surviving_id):
        """'old', 'new', 'mixed', or '' if the record was never merged."""
        rules = self.rules.get(surviving_id, set())
        if len(rules) > 1:
            return "mixed"
        return next(iter(rules), "")

    def _apply(self, m):
        if len(m.merged_ids) < 2:
            self.warnings.append(f"log row {m.order}: needs 2+ merged ids, skipped")
            return
        current = []
        for i in m.merged_ids:
            r = self.resolve(i)
            if r not in current:
                current.append(r)

        if m.rule == "new" and m.surviving_id not in m.merged_ids:
            self.warnings.append(
                f"log row {m.order}: rule 'new' but surviving id {m.surviving_id} "
                f"is not one of the merged ids")
        if m.rule == "old" and m.surviving_id in m.merged_ids:
            self.warnings.append(
                f"log row {m.order}: rule 'old' but surviving id {m.surviving_id} "
                f"is one of the merged ids")

        rule = m.rule if self.mode == "log" else self.mode
        if rule == m.rule:
            target = self.resolve(m.surviving_id) if rule == "new" else m.surviving_id
        elif rule == "new":
            target = current[0]
        else:
            target = "new(" + "+".join(current) + ")"
        target = self.resolve(target)
        if rule == "new" and m.rule == "old" and m.surviving_id not in self.parent:
            # later rows may refer to the id HubSpot created; point it at the primary
            self.parent[m.surviving_id] = target

        chain_rules = {rule}
        for c in current:
            chain_rules |= self.rules.pop(c, set())
            if c != target:
                self.parent[c] = target
        self.rules[target] = self.rules.get(target, set()) | chain_rules
