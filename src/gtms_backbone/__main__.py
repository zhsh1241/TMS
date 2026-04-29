from __future__ import annotations

import argparse
import json
import sys

from .services import BackboneService


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="GTMS backbone backend operations")
    parser.add_argument("--db", help="Path to the SQLite database")
    parser.add_argument(
        "--verify-persistence",
        action="store_true",
        help="Run persistence health verification and print JSON output",
    )
    args = parser.parse_args(argv)

    if args.verify_persistence:
        if not args.db:
            parser.error("--db is required with --verify-persistence")
        report = BackboneService(db_path=args.db).verify_persistence_health()
        sys.stdout.write(json.dumps(report, sort_keys=True))
        sys.stdout.write("\n")
        return 0 if report.get("ok") else 1

    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
