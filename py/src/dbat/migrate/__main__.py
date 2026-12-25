"""python -m dbat.migrate: see dbat/migrate/__init__.py."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from dbat.migrate import __doc__ as about
from dbat.migrate.pipeline import MigrationFailed, migrate
from dbat.migrate.rehearse import rehearse
from dbat.migrate.report import report_text, summary
from dbat.migrate.spec import SPEC


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m dbat.migrate", description=(about or "").split(":")[0])
    parser.add_argument("old_data", type=Path)
    parser.add_argument("new_file", type=Path)
    parser.add_argument("--replace", action="store_true", help="replace NEW_FILE if it is there")
    parser.add_argument("--report", type=Path, help="where the report goes (NEW_FILE.report.txt)")
    parser.add_argument(
        "--rehearse",
        action="store_true",
        help="then play the new database with dbat.harness.live (the real server and Portal, on a copy): minutes",
    )
    args = parser.parse_args(argv)
    report = args.report or args.new_file.with_name(f"{args.new_file.name}.report.txt")
    try:
        done = migrate(args.old_data, args.new_file, SPEC, replace=args.replace)
    except MigrationFailed as e:
        print(f"Nothing was migrated: {e}.", file=sys.stderr)
        return 1
    text = report_text(done)
    report.write_text(text, encoding="utf-8")
    print(summary(done))
    if done and args.rehearse:
        rehearsed = rehearse(args.old_data.resolve(), args.new_file.resolve())
        said = f"The rehearsal (dbat.harness.live on it): {'passed' if rehearsed.ok else 'FAILED'}"
        print(said + ("." if rehearsed.ok else f":\n{rehearsed.said}"))
        report.write_text(f"{text}\n{said}:\n{rehearsed.said}\n", encoding="utf-8")
        if not rehearsed.ok:
            print(f"The report is {report}.")
            return 1
    print(f"The report is {report}.")
    return 0 if done else 1


if __name__ == "__main__":
    sys.exit(main())
