"""Command line interface.

    methods-lint paper.docx            check a manuscript
    methods-lint check paper.pdf       the same, spelled out
    methods-lint update-data           download and index Cellosaurus
    methods-lint rules                 list the rules
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import List, Optional

from . import __version__, data
from .extract import load_document
from .report import FORMATS
from .rules import all_rules, select_rules

_COMMANDS = {"check", "update-data", "rules"}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="methods-lint",
        description="Offline linter for the methods section of biomedical manuscripts.",
    )
    parser.add_argument("--version", action="version", version=f"methods-lint {__version__}")
    sub = parser.add_subparsers(dest="command")

    check = sub.add_parser("check", help="check a manuscript (.docx, .pdf, .txt, .md)")
    check.add_argument("file", type=Path)
    check.add_argument("-f", "--format", choices=sorted(FORMATS), default="text")
    check.add_argument("-o", "--output", type=Path, help="write the report to a file")
    check.add_argument("--select", help="comma-separated rule ids or names to run")
    check.add_argument("--ignore", help="comma-separated rule ids or names to skip")
    check.add_argument(
        "--whole-document",
        action="store_true",
        help="check the full text instead of only the methods section",
    )
    check.add_argument(
        "--exit-zero", action="store_true", help="exit 0 even when there are findings"
    )

    update = sub.add_parser("update-data", help="download and index reference data")
    update.add_argument(
        "--from-file",
        type=Path,
        help="use a cellosaurus.txt you already downloaded instead of fetching it",
    )
    update.add_argument("--url", default=data.CELLOSAURUS_URL)
    update.add_argument(
        "--refresh",
        action="store_true",
        help="download Cellosaurus again even if a copy is already stored",
    )

    sub.add_parser("rules", help="list the available rules")
    return parser


def _split(value: Optional[str]) -> Optional[List[str]]:
    return [v.strip() for v in value.split(",") if v.strip()] if value else None


def cmd_check(args: argparse.Namespace) -> int:
    if not args.file.exists():
        print(f"methods-lint: file not found: {args.file}", file=sys.stderr)
        return 2
    try:
        doc = load_document(args.file, whole_document=args.whole_document)
        rules = select_rules(_split(args.select), _split(args.ignore))
    except ValueError as exc:
        print(f"methods-lint: {exc}", file=sys.stderr)
        return 2

    findings, skipped = [], []
    for rule in rules:
        ok, reason = rule.available()
        if ok:
            ok, reason = rule.applies(doc)
        if not ok:
            skipped.append((rule.id, rule.name, reason))
            continue
        findings.extend(rule.check(doc))
    findings.sort(key=lambda f: (f.start if f.start >= 0 else 10**12, f.rule_id))

    report = FORMATS[args.format](doc, findings, skipped)
    if args.output:
        args.output.write_text(report, encoding="utf-8")
    else:
        sys.stdout.write(report)
    return 1 if findings and not args.exit_zero else 0


def cmd_update_data(args: argparse.Namespace) -> int:
    if args.from_file:
        source = args.from_file
        if not source.exists():
            print(f"methods-lint: file not found: {source}", file=sys.stderr)
            return 2
    elif (data.data_dir() / "cellosaurus.txt").exists() and not args.refresh:
        source = data.data_dir() / "cellosaurus.txt"
        print(f"Using the copy already downloaded at {source} (pass --refresh to download again).")
    else:
        source = data.data_dir() / "cellosaurus.txt"
        print(f"Downloading {args.url} ...")
        try:
            data.download_cellosaurus(source, args.url)
        except OSError as exc:
            print(
                f"methods-lint: download failed ({exc}). Download cellosaurus.txt "
                "yourself and run `methods-lint update-data --from-file <path>`.",
                file=sys.stderr,
            )
            return 2

    index = data.build_index(source)
    if index["entries_scanned"] == 0:
        print(
            f"methods-lint: no Cellosaurus entries found in {source}; "
            "is this the flat-file (cellosaurus.txt) format?",
            file=sys.stderr,
        )
        return 2
    path = data.write_index(index)
    version = index["source_version"] or "unknown"
    print(
        f"Indexed {len(index['lines'])} problematic cell lines "
        f"out of {index['entries_scanned']} entries (Cellosaurus version {version})."
    )
    print(f"Index written to {path}")
    return 0


def cmd_rules(_: argparse.Namespace) -> int:
    for cls in all_rules():
        print(f"{cls.id}  {cls.name}")
        print(f"       {cls.description}")
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    # `methods-lint paper.docx` is shorthand for `methods-lint check paper.docx`.
    if argv and argv[0] not in _COMMANDS and argv[0] not in ("-h", "--help", "--version"):
        argv.insert(0, "check")
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "check":
        return cmd_check(args)
    if args.command == "update-data":
        return cmd_update_data(args)
    if args.command == "rules":
        return cmd_rules(args)
    parser.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
