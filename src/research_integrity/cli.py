"""Command-line audit runner with explicit offline default."""

import argparse
from pathlib import Path

from .inputs import load_table
from .reporting import to_html, to_json
from .runner import run_audit


def main(argv=None):
    parser = argparse.ArgumentParser(description="Evidence-linked research consistency checks")
    commands = parser.add_subparsers(dest="command", required=True)
    audit = commands.add_parser("audit")
    audit.add_argument("manifest", type=Path)
    audit.add_argument("--output", type=Path, required=True)
    audit.add_argument(
        "--verify-dois", action="store_true", help="Opt in: send reference DOIs to Crossref"
    )
    audit.add_argument("--fail-on-mismatch", action="store_true")
    extract = commands.add_parser("extract-table")
    extract.add_argument("input", type=Path)
    extract.add_argument("--table-index", type=int, default=0)
    extract.add_argument("--sheet")
    extract.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "extract-table":
            table = load_table(args.input, sheet=args.sheet, table_index=args.table_index)
            args.output.parent.mkdir(parents=True, exist_ok=True)
            table.frame.to_csv(args.output, index=False)
            print(f"Extracted {len(table.frame)} data rows to {args.output}")
            return
        report = run_audit(args.manifest, verify_dois=args.verify_dois)
        args.output.mkdir(parents=True, exist_ok=True)
        (args.output / "report.json").write_text(to_json(report), encoding="utf-8")
        (args.output / "report.html").write_text(to_html(report), encoding="utf-8")
        print(f"Saved evidence reports to {args.output}; counts={report['counts']}")
        if args.fail_on_mismatch and report["counts"].get("mismatch", 0):
            raise SystemExit(1)
    except (ValueError, TypeError, KeyError, OSError) as exc:
        parser.exit(2, f"Audit could not run: {exc}\n")


if __name__ == "__main__":
    main()
