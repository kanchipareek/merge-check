"""Turn seeded people into synthetic duplicate records for a test run.

Each person gets 2 contact records with different emails: old company + new
company by default, or work + guessed gmail with --personal (a guessed gmail can
belong to a stranger with the same name, so verification may call it "valid"), a merge, and one pending job per record. Every
5th person gets a third record and a chained second merge. Rules alternate
old / new so the log is mixed, like a portal that joined the beta midway.

Usage: python -m merge_check.synth local/seed.json --out local
Writes pending_jobs.csv, merge_log.csv and verify_input.json (emails to check).
Output contains real names/emails when seeded from real people: keep it in local/.
"""
import argparse
import csv
import json
import random
import re
from datetime import date, timedelta
from pathlib import Path

AS_OF = date(2026, 12, 1)


def _slug(s):
    return re.sub(r"[^a-z]", "", s.lower())


def load_people(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    # accept a play receipt/result ({"people": [...]}, nested under "result") or a bare list
    while isinstance(data, dict):
        data = data.get("people") or data.get("result") or data.get("data") or []
    return [p for p in data if _slug(p.get("first_name", "")) and _slug(p.get("last_name", ""))]


def build(people, seed=7, personal=False):
    rng = random.Random(seed)
    domains = sorted({p["domain"] for p in people})
    jobs, merges, verify = [], [], []
    next_id = 900001

    def new_id():
        nonlocal next_id
        next_id += 1
        return str(next_id - 1)

    for i, p in enumerate(people):
        local = f"{_slug(p['first_name'])}.{_slug(p['last_name'])}"
        work = f"{local}@{p['domain']}"
        if personal or len(domains) < 2:
            other = f"{local}@gmail.com"
        else:
            old_domain = domains[(domains.index(p["domain"]) + 1) % len(domains)]
            other = f"{local}@{old_domain}"
        emails = [work, other]
        ids = [new_id(), new_id()]
        if i % 5 == 4:
            emails.append(work)  # third record re-created from a form fill
            ids.append(new_id())

        for cid, email in zip(ids, emails):
            queued = AS_OF - timedelta(days=rng.randint(5, 120))
            emailed = AS_OF - timedelta(days=rng.randint(1, 30)) if rng.random() < 0.4 else None
            step = rng.choice([0, 0, 1, 2, 3])
            jobs.append({
                "job_id": f"S{len(jobs) + 1:03d}", "contact_id": cid, "email": email,
                "job_type": "sequence" if step else rng.choice(["sync", "nurture"]),
                "queued_date": queued, "last_emailed_date": emailed or "", "sequence_step": step or "",
            })

        rule = "new" if i % 2 else "old"
        merge_day = AS_OF - timedelta(days=rng.randint(10, 60))
        survivor = ids[0] if rule == "new" else new_id()
        merges.append({"merged_ids": f"{ids[0]};{ids[1]}", "surviving_id": survivor,
                       "merge_date": merge_day, "rule": rule})
        if len(ids) == 3:
            second_rule = "new" if i % 10 == 9 else "old"
            survivor2 = survivor if second_rule == "new" else new_id()
            merges.append({"merged_ids": f"{survivor};{ids[2]}", "surviving_id": survivor2,
                           "merge_date": merge_day + timedelta(days=5), "rule": second_rule})
        verify += [e for e in dict.fromkeys(emails) if e not in verify]
    return jobs, merges, verify


def _write_csv(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="merge_check.synth")
    ap.add_argument("seed", help="seed people json (output of deepline/seed_people.play.ts)")
    ap.add_argument("--out", default="local")
    ap.add_argument("--limit", type=int, help="only use the first N people")
    ap.add_argument("--personal", action="store_true", help="use guessed gmail as the second email")
    args = ap.parse_args(argv)
    people = load_people(args.seed)[: args.limit]
    if not people:
        print("no people with first and last names in seed file")
        return 1
    jobs, merges, verify = build(people, personal=args.personal)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    _write_csv(out / "pending_jobs.csv", jobs)
    _write_csv(out / "merge_log.csv", merges)
    (out / "verify_input.json").write_text(json.dumps({"emails": verify}, indent=1), encoding="utf-8")
    print(f"{len(people)} people -> {len(jobs)} jobs, {len(merges)} merges, {len(verify)} emails to verify")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
