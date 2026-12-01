"""merge-check: find duplicate queued jobs caused by HubSpot contact merges. Read only."""
import argparse
import sys
from datetime import date
from pathlib import Path

from .loaders import load_email_status, load_jobs, load_merges, parse_date
from .report import fix_rows, render_report, write_fix_list


def build_parser():
    p = argparse.ArgumentParser(prog="merge-check", description=__doc__)
    p.add_argument("--jobs", required=True, help="pending jobs file (.csv or .json)")
    p.add_argument("--merges", required=True, help="merge log file (.csv or .json)")
    p.add_argument("--email-status", help="optional email,status file (e.g. from deepline verify)")
    p.add_argument("--as-of", help="date to measure 'emailed in last 7 days' from (default today)")
    p.add_argument("--rule", choices=["log", "old", "new"], default="log",
                   help="log = use each row's rule (default); old/new = force one rule")
    p.add_argument("--out", default="out", help="output folder (default ./out)")
    p.add_argument("--synthetic", action="store_true", help="label the report as synthetic data")
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    as_of = parse_date(args.as_of) if args.as_of else date.today()
    try:
        jobs = load_jobs(args.jobs)
        merges = load_merges(args.merges)
        email_status = load_email_status(args.email_status) if args.email_status else None
    except (OSError, ValueError) as e:
        print(f"merge-check: {e}", file=sys.stderr)
        return 2

    report, summary = render_report(jobs, merges, as_of, args.rule, email_status, args.synthetic)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    write_fix_list(out / "fix_list.csv", fix_rows(summary["flagged"], email_status))
    (out / "report.md").write_text(report, encoding="utf-8")

    r = summary["risk"]
    print(f"{summary['jobs']} pending jobs -> {summary['flagged_count']} people with 2+ jobs "
          f"(high {r['high']}, medium {r['medium']}, low {r['low']}), "
          f"{summary['dropped']} jobs to drop")
    print(f"wrote {out / 'fix_list.csv'} and {out / 'report.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
