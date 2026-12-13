"""Measure how often methods-lint is right, on papers it has not seen.

Two steps, both run on your own computer:

    python evaluation/labelling.py make  reports/          # write the sheet
    python evaluation/labelling.py label reports/labelling.csv
    python evaluation/labelling.py score reports/labelling.csv

``make`` reads the JSON reports produced by ``methods-lint check -f json``,
picks a random sample of research papers and writes ``labelling.csv`` with one
row per finding and an empty ``verdict`` column. ``label`` shows the findings one at a time and records
your verdict (``correct``, ``wrong`` or ``unsure``); you can also fill the
column in a spreadsheet program. ``score`` then prints the precision of
each rule.

The sheet quotes sentences from the papers, so keep it out of version control.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import random
import re
import sys
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

VERDICTS = ("correct", "wrong", "unsure")
COLUMNS = ["paper", "rule_id", "severity", "message", "sentence", "verdict", "notes"]
MISS_COLUMNS = ["paper", "rule_id", "what_was_missed", "notes"]

# File names that are not published research papers.
DEFAULT_EXCLUDE = (
    r"thesis|synopsis|report|course|handout|guidebook|protocol|manual|"
    r"lippincott|principles of|textbook|brochure|notice|syllabus|review"
)
_COPY_SUFFIX = re.compile(r"\s*\(\d+\)$")


def load_reports(folder: Path) -> Dict[str, dict]:
    """Return {paper name: report} for every readable JSON report."""
    reports = {}
    for path in sorted(folder.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            continue
        if isinstance(data, dict) and "findings" in data:
            reports[path.stem] = data
    return reports


def eligible(
    reports: Dict[str, dict],
    exclude: Optional[str] = DEFAULT_EXCLUDE,
    min_sentences: int = 15,
    max_sentences: int = 700,
) -> List[str]:
    """Names of reports that look like one research paper with a methods section.

    Left out: documents with no methods heading, very short or book-length
    sections, names matching ``exclude``, and second copies ("paper (1)").
    """
    pattern = re.compile(exclude, re.IGNORECASE) if exclude else None
    chosen = []
    seen = set()
    for name in sorted(reports, key=lambda n: (len(n), n.lower())):
        report = reports[name]
        if not (report.get("methods_found") and report.get("methods_heading")):
            continue
        sentences = report.get("sentences_checked", 0)
        if not min_sentences <= sentences <= max_sentences:
            continue
        if pattern and pattern.search(name):
            continue
        base = _COPY_SUFFIX.sub("", name).strip().lower()
        signature = (sentences, len(report["findings"]))
        if base in seen or signature in seen:
            continue
        seen.add(base)
        seen.add(signature)
        chosen.append(name)
    return sorted(chosen, key=str.lower)


def sample(names: List[str], size: int, seed: int) -> List[str]:
    """A reproducible random sample of at most ``size`` names."""
    if size >= len(names):
        return list(names)
    return sorted(random.Random(seed).sample(names, size), key=str.lower)


def rows_for(reports: Dict[str, dict], names: Iterable[str]) -> List[dict]:
    rows = []
    for name in names:
        findings = reports[name]["findings"]
        if not findings:
            # Keep the paper visible: "no findings" is a result to check too.
            rows.append({"paper": name, "rule_id": "(none)", "severity": "",
                         "message": "No findings were reported for this paper.",
                         "sentence": "", "verdict": "", "notes": ""})
        for finding in findings:
            rows.append({
                "paper": name,
                "rule_id": finding["rule_id"],
                "severity": finding["severity"],
                "message": finding["message"],
                "sentence": finding.get("sentence", ""),
                "verdict": "",
                "notes": "",
            })
    return rows


def write_csv(path: Path, columns: List[str], rows: List[dict]) -> None:
    # utf-8-sig lets Excel open the file with accents intact.
    with path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def read_csv(path: Path) -> List[dict]:
    with path.open(newline="", encoding="utf-8-sig") as handle:
        return list(csv.DictReader(handle))


def wilson(successes: int, total: int, z: float = 1.96) -> Tuple[float, float]:
    """95% Wilson interval for a proportion."""
    if total == 0:
        return 0.0, 0.0
    p = successes / total
    denominator = 1 + z * z / total
    centre = (p + z * z / (2 * total)) / denominator
    half = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / denominator
    return max(0.0, centre - half), min(1.0, centre + half)


def score(rows: List[dict], misses: Optional[List[dict]] = None) -> Dict[str, dict]:
    """Per-rule counts and precision from a labelled sheet.

    Precision = correct / (correct + wrong). Rows marked ``unsure`` or left
    blank are counted but do not enter the precision. If ``misses`` is given,
    recall = correct / (correct + missed) is added.
    """
    result: Dict[str, dict] = {}
    for row in rows:
        rule = (row.get("rule_id") or "").strip()
        if not rule or rule == "(none)":
            continue
        verdict = (row.get("verdict") or "").strip().lower()
        entry = result.setdefault(
            rule, {"correct": 0, "wrong": 0, "unsure": 0, "blank": 0, "invalid": 0, "missed": 0}
        )
        if verdict in VERDICTS:
            entry[verdict] += 1
        elif not verdict:
            entry["blank"] += 1
        else:
            entry["invalid"] += 1
    for miss in misses or []:
        rule = (miss.get("rule_id") or "").strip()
        if rule and (miss.get("what_was_missed") or "").strip():
            result.setdefault(
                rule, {"correct": 0, "wrong": 0, "unsure": 0, "blank": 0, "invalid": 0, "missed": 0}
            )["missed"] += 1
    total = {"correct": 0, "wrong": 0, "unsure": 0, "blank": 0, "invalid": 0, "missed": 0}
    for entry in result.values():
        for key in total:
            total[key] += entry[key]
    result["ALL"] = total
    for entry in result.values():
        judged = entry["correct"] + entry["wrong"]
        entry["precision"] = entry["correct"] / judged if judged else None
        entry["precision_ci"] = wilson(entry["correct"], judged) if judged else None
        found = entry["correct"] + entry["missed"]
        entry["recall"] = entry["correct"] / found if misses is not None and found else None
    return result


def _percent(value: Optional[float]) -> str:
    return "   n/a" if value is None else f"{100 * value:5.1f}%"


def format_score(result: Dict[str, dict]) -> str:
    lines = ["rule    correct  wrong  unsure  blank  precision  95% interval      recall"]
    for rule in sorted(result, key=lambda r: (r == "ALL", r)):
        e = result[rule]
        interval = (
            f"{100 * e['precision_ci'][0]:5.1f}-{100 * e['precision_ci'][1]:5.1f}%"
            if e["precision_ci"] else "        n/a"
        )
        lines.append(
            f"{rule:6s}  {e['correct']:7d}  {e['wrong']:5d}  {e['unsure']:6d}  "
            f"{e['blank']:5d}  {_percent(e['precision']):>9s}  {interval:>12s}  "
            f"{_percent(e['recall']):>9s}"
        )
    invalid = result["ALL"]["invalid"]
    if invalid:
        lines.append(f"{invalid} row(s) have a verdict other than: {', '.join(VERDICTS)}.")
    if result["ALL"]["blank"]:
        lines.append("Blank rows are not labelled yet; the figures cover labelled rows only.")
    return "\n".join(lines)


_KEYS = {"c": "correct", "w": "wrong", "u": "unsure"}


def label_interactively(sheet: Path, ask=input, show=print) -> int:
    """Go through the unlabelled rows one by one in the terminal.

    Each answer is saved straight away, so you can stop with ``q`` and carry
    on later; rows that already have a verdict are not shown again.
    Returns the number of rows labelled in this session.
    """
    import textwrap

    rows = read_csv(sheet)
    todo = [
        row for row in rows
        if row.get("rule_id") != "(none)" and not (row.get("verdict") or "").strip()
    ]
    total = sum(1 for row in rows if row.get("rule_id") != "(none)")
    done = total - len(todo)
    labelled = 0
    if not todo:
        show("Every finding already has a verdict.")
        return 0
    show("For each finding type:  c = correct   w = wrong   u = unsure")
    show("                        s = skip for now   q = save and quit")
    show("Add a note after the letter if you like, for example:  w RRID is given in the next sentence")
    for row in todo:
        show("")
        show("-" * 72)
        show(f"Finding {done + labelled + 1} of {total}   [{row['rule_id']}]")
        show(f"Paper:    {row['paper']}")
        show(textwrap.fill(row["message"], 72, initial_indent="Claim:    ",
                           subsequent_indent="          "))
        if row.get("sentence"):
            show(textwrap.fill(row["sentence"], 72, initial_indent="Sentence: ",
                               subsequent_indent="          "))
        while True:
            try:
                answer = ask("c / w / u / s / q > ").strip()
            except EOFError:
                answer = "q"
            key, _, note = answer.partition(" ")
            key = key.lower()
            if key in _KEYS:
                row["verdict"] = _KEYS[key]
                if note.strip():
                    row["notes"] = note.strip()
                write_csv(sheet, COLUMNS, rows)
                labelled += 1
                break
            if key in ("s", "q"):
                break
            show("Please type c, w, u, s or q.")
        if key == "q":
            break
    show("")
    show(f"Saved. {done + labelled} of {total} findings labelled.")
    return labelled


def cmd_label(args: argparse.Namespace) -> int:
    sheet = Path(args.sheet)
    if not sheet.exists():
        print(f"{sheet} not found. Run the 'make' step first.", file=sys.stderr)
        return 2
    label_interactively(sheet)
    return 0


def cmd_make(args: argparse.Namespace) -> int:
    folder = Path(args.reports)
    reports = load_reports(folder)
    if not reports:
        print(f"No JSON reports found in {folder}.", file=sys.stderr)
        return 2
    names = eligible(reports, args.exclude or None, args.min_sentences, args.max_sentences)
    if args.skip:
        skip = re.compile(args.skip, re.IGNORECASE)
        names = [name for name in names if not skip.search(name)]
    chosen = sample(names, args.papers, args.seed)
    rows = rows_for(reports, chosen)
    out = Path(args.output) if args.output else folder / "labelling.csv"
    write_csv(out, COLUMNS, rows)
    misses = out.with_name(out.stem + "_misses.csv")
    if not misses.exists():
        write_csv(misses, MISS_COLUMNS, [])
    findings = sum(1 for row in rows if row["rule_id"] != "(none)")
    print(f"{len(reports)} reports read, {len(names)} look like research papers, "
          f"{len(chosen)} sampled (seed {args.seed}).")
    print(f"{findings} findings written to {out}")
    print(f"Record anything the tool missed in {misses}")
    print("Sampled papers:")
    for name in chosen:
        print(f"  {len(reports[name]['findings']):3d} findings  {name}")
    return 0


def cmd_score(args: argparse.Namespace) -> int:
    sheet = Path(args.sheet)
    rows = read_csv(sheet)
    misses_path = sheet.with_name(sheet.stem + "_misses.csv")
    misses = read_csv(misses_path) if misses_path.exists() else None
    if misses is not None and not any((m.get("what_was_missed") or "").strip() for m in misses):
        misses = None  # an empty misses file says nothing about recall
    papers = {row["paper"] for row in rows if row.get("paper")}
    print(f"{len(rows)} rows from {len(papers)} papers in {sheet}")
    print(format_score(score(rows, misses)))
    if misses is None:
        print("Recall is not shown: no misses were recorded.")
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    make = sub.add_parser("make", help="write a labelling sheet from JSON reports")
    make.add_argument("reports", help="folder of JSON reports")
    make.add_argument("--papers", type=int, default=30, help="papers to sample (default 30)")
    make.add_argument("--seed", type=int, default=2026)
    make.add_argument("--exclude", default=DEFAULT_EXCLUDE,
                      help="regular expression for file names that are not research papers")
    make.add_argument("--skip", help="regular expression for papers to leave out, "
                      "for example the ones used while developing the rules")
    make.add_argument("--min-sentences", type=int, default=15)
    make.add_argument("--max-sentences", type=int, default=700)
    make.add_argument("-o", "--output")
    lab = sub.add_parser("label", help="label the findings one by one in the terminal")
    lab.add_argument("sheet")
    sc = sub.add_parser("score", help="print precision from a labelled sheet")
    sc.add_argument("sheet")
    args = parser.parse_args(argv)
    return {"make": cmd_make, "label": cmd_label, "score": cmd_score}[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
