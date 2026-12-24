"""python -m dbat.migrate: see dbat/migrate/__init__.py."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from dbat.migrate import __doc__ as about
from dbat.migrate.pipeline import MigrationFailed, migrate
from dbat.migrate.report import report_text, summary
from dbat.migrate.spec import SPEC


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m dbat.migrate", description=(about or "").split(":")[0])
    parser.add_argument("old_data", type=Path)
    parser.add_argument("new_file", type=Path)
    parser.add_argument("--replace", action="store_true", help="replace NEW_FILE if it is there")
    parser.add_argument("--report", type=Path, help="where the report goes (NEW_FILE.report.txt)")
    args = parser.parse_args(argv)
    report = args.report or args.new_file.with_name(f"{args.new_file.name}.report.txt")
    try:
        done = migrate(args.old_data, args.new_file, SPEC, replace=args.replace)
    except MigrationFailed as e:
        print(f"Nothing was migrated: {e}.", file=sys.stderr)
        return 1
    report.write_text(report_text(done), encoding="utf-8")
    print(summary(done))
    print(f"The report is {report}.")
    return 0 if done else 1


if __name__ == "__main__":
    sys.exit(main())
