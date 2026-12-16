"""Measure how often methods-lint is right, on papers it has not seen.

Two steps, both run on your own computer:

    python evaluation/labelling.py make  reports/          # write the sheet
    python evaluation/labelling.py label reports/labelling.csv
    python evaluation/labelling.py score reports/labelling.csv

A later round, on papers that no earlier sheet used:

    python evaluation/labelling.py fresh reports/ --already reports/labelling.csv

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
    blank are counted but do not enter the precision. Recall = correct /
    (correct + missed) is given for each rule that has misses recorded, and
    for no other rule and not overall.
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
        entry["recall"] = None
    # Recall is only meaningful for a rule whose misses were looked for and
    # written down. A rule with none recorded would otherwise show 100%.
    for rule, entry in result.items():
        if rule != "ALL" and entry["missed"]:
            entry["recall"] = entry["correct"] / (entry["correct"] + entry["missed"])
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
    without = [r for r in sorted(result) if r != "ALL" and result[r]["recall"] is None]
    if any(result[r]["recall"] is not None for r in result) and without:
        lines.append(f"No misses were recorded for {', '.join(without)}, so no recall is shown for them.")
    if result["ALL"]["blank"]:
        lines.append("Blank rows are not labelled yet; the figures cover labelled rows only.")
    return "\n".join(lines)


# What to look for in the whole paper when a finding says a statement is
# missing. These searches are wider than the rule's own, so that the person
# labelling sees near misses ("verified", "allocated") and can judge them.
_EVIDENCE_TERMS = [
    ("authentication", r"authenticat|\bSTR\b|short tandem|karyotyp|verified|validated|identity|certificate"),
    ("mycoplasma", r"mycoplasma|contaminat"),
    ("randomisation", r"random|allocat|assigned"),
    ("blinding", r"blind|masked|unaware"),
    ("sample size", r"sample[- ]size|\b(?:statistical|adequate|sufficient)\s+power\b|\bpower\s+(?:analysis|calculation|of\s+\d)|\b(?:under)?powered\b|number of (?:animals|mice|rats)|a priori|resource equation"),
    ("sex of the animals", r"\b(?:fe)?males?\b|\bsex(?:es)?\b|\bgender\b"),
    ("ethical approval", r"ethic|approv|committee|review board|\bIRB\b|IACUC|Helsinki|(?:project|personal|home office)\s+licen[cs]e|guidelines?"),
    ("informed consent", r"consent|waive"),
]
_MAX_EVIDENCE = 5


def evidence_terms(message: str) -> Optional[str]:
    """The search pattern for a "does not mention ..." finding, or None."""
    missing = message.partition("does not mention")[2].lower()
    if not missing:
        return None
    for key, pattern in _EVIDENCE_TERMS:
        if key in missing:
            return pattern
    return None


def search_paper(text: str, pattern: str, limit: int = _MAX_EVIDENCE) -> Tuple[int, List[str]]:
    """Return (number of matching sentences, the first ``limit`` of them)."""
    from methods_lint.extract import split_sentences, strip_references

    regex = re.compile(pattern, re.IGNORECASE)
    hits = [s.text for s in split_sentences(strip_references(text)) if regex.search(s.text)]
    return len(hits), hits[:limit]


def paper_evidence(sheet: Path):
    """Build the function that ``label`` uses to search a paper's full text.

    The report for each paper sits next to the sheet and records where the
    paper is on this computer. Returns None for a finding that needs no
    search, and a short explanation when the paper cannot be read.
    """
    texts: Dict[str, Optional[str]] = {}

    def text_of(paper: str) -> Optional[str]:
        if paper not in texts:
            texts[paper] = None
            try:
                report = json.loads((sheet.parent / f"{paper}.json").read_text(encoding="utf-8"))
                from methods_lint.extract import read_text

                texts[paper] = read_text(Path(report["source"]))
            except Exception:  # a missing report, a moved paper, an unreadable PDF
                pass
        return texts[paper]

    def find(row: dict):
        pattern = evidence_terms(row.get("message", ""))
        if pattern is None:
            return None
        text = text_of(row["paper"])
        if text is None:
            return "The paper could not be opened, so it was not searched."
        return search_paper(text, pattern)

    return find


def _show_evidence(found, show, fill) -> None:
    if found is None:
        return
    show("")
    show("Correct only if the authors did this kind of work themselves AND the")
    show("statement is missing from the whole paper.")
    if isinstance(found, str):
        show(found)
        return
    count, sentences = found
    if not count:
        show("Search of the whole paper for related words: nothing found.")
        return
    shown = "" if count <= len(sentences) else f", first {len(sentences)} shown"
    show(f"Search of the whole paper for related words: {count} sentence(s){shown}.")
    for sentence in sentences:
        if len(sentence) > 300:
            sentence = sentence[:300].rstrip() + " ..."
        show(fill(sentence, 72, initial_indent="  - ", subsequent_indent="    "))


_KEYS = {"c": "correct", "w": "wrong", "u": "unsure"}


def label_interactively(sheet: Path, ask=input, show=print, evidence=None) -> int:
    """Go through the unlabelled rows one by one in the terminal.

    Each answer is saved straight away, so you can stop with ``q`` and carry
    on later; rows that already have a verdict are not shown again.
    For a finding that says the paper does not mention something, ``evidence``
    searches the whole paper and the matching sentences are shown too.
    Returns the number of rows labelled in this session.
    """
    import textwrap

    rows = read_csv(sheet)
    todo = [
        row for row in rows
        if row.get("rule_id") != "(none)" and not (row.get("verdict") or "").strip()
    ]
    findings = [row for row in rows if row.get("rule_id") != "(none)"]
    total = len(findings)
    done = total - len(todo)
    labelled = 0
    if evidence is None:
        evidence = paper_evidence(sheet)
    if not todo:
        show("Every finding already has a verdict.")
        return 0
    show("For each finding type:  c = correct   w = wrong   u = unsure")
    show("                        s = skip for now   q = save and quit")
    show("Add a note after the letter if you like, for example:  w RRID is given in the next sentence")
    for row in todo:
        show("")
        show("-" * 72)
        number = next(i for i, other in enumerate(findings, 1) if other is row)
        show(f"Finding {number} of {total}   [{row['rule_id']}]")
        show(f"Paper:    {row['paper']}")
        show(textwrap.fill(row["message"], 72, initial_indent="Claim:    ",
                           subsequent_indent="          "))
        if row.get("sentence"):
            show(textwrap.fill(row["sentence"], 72, initial_indent="Sentence: ",
                               subsequent_indent="          "))
        _show_evidence(evidence(row), show, textwrap.fill)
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


def _md5(path: Path) -> str:
    import hashlib

    return hashlib.md5(path.read_bytes()).hexdigest()


def fresh_papers(
    reports: Dict[str, dict], names: Iterable[str], used: Iterable[str],
    avoid_hashes: Iterable[str] = (),
) -> Tuple[List[str], List[str]]:
    """Papers that can go into a second, unseen sample.

    ``names`` are the candidates, ``used`` the papers of earlier labelling
    sheets, ``avoid_hashes`` the MD5 sums of files to leave out whatever
    their name (the papers the rules were developed on). Returns the papers
    to use and the ones whose file is no longer where the report says.
    """
    used, avoid = set(used), set(avoid_hashes)
    chosen, gone = [], []
    for name in names:
        if name in used:
            continue
        source = Path(reports[name].get("source", ""))
        if not source.is_file():
            gone.append(name)
        elif not avoid or _md5(source) not in avoid:
            chosen.append(name)
    return chosen, gone


def _run_check(source: Path, target: Path) -> bool:
    """Run the installed methods-lint on one paper and save its JSON report."""
    import subprocess

    subprocess.run(
        [sys.executable, "-m", "methods_lint.cli", "check", str(source),
         "-f", "json", "-o", str(target), "--exit-zero"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False,
    )
    return target.is_file()


def cmd_fresh(args: argparse.Namespace, run=_run_check) -> int:
    folder = Path(args.reports)
    reports = load_reports(folder)
    if not reports:
        print(f"No JSON reports found in {folder}.", file=sys.stderr)
        return 2
    names = eligible(reports, args.exclude or None, args.min_sentences, args.max_sentences)
    used = {row["paper"] for sheet in args.already for row in read_csv(Path(sheet))}
    avoid = [_md5(Path(f)) for f in args.not_files if Path(f).is_file()]
    chosen, gone = fresh_papers(reports, names, used, avoid)
    if args.papers and args.papers < len(chosen):
        chosen = sample(chosen, args.papers, args.seed)
    out = Path(args.output) if args.output else folder / "fresh"
    out.mkdir(parents=True, exist_ok=True)
    print(f"{len(names)} research papers, {len(names) - len(chosen) - len(gone)} already used "
          f"or set aside, {len(gone)} no longer on disk, {len(chosen)} to check now.")
    done = []
    for number, name in enumerate(chosen, 1):
        print(f"  {number:3d}/{len(chosen)}  {name[:60]}", flush=True)
        if run(Path(reports[name]["source"]), out / f"{name}.json"):
            done.append(name)
    new = load_reports(out)
    rows = rows_for(new, [name for name in done if name in new])
    sheet = out / "labelling.csv"
    write_csv(sheet, COLUMNS, rows)
    misses = sheet.with_name(sheet.stem + "_misses.csv")
    if not misses.exists():
        write_csv(misses, MISS_COLUMNS, [])
    findings = sum(1 for row in rows if row["rule_id"] != "(none)")
    print(f"{findings} findings from {len(done)} papers written to {sheet}")
    print(f"Label them with:  python evaluation/labelling.py label {sheet}")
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
    fresh = sub.add_parser(
        "fresh", help="run the current version on papers no earlier sheet used")
    fresh.add_argument("reports", help="folder of the earlier JSON reports")
    fresh.add_argument("--already", nargs="*", default=[], metavar="SHEET",
                       help="labelling sheets whose papers must not be used again")
    fresh.add_argument("--not-files", nargs="*", default=[], metavar="FILE",
                       help="copies of papers to leave out, for example the ones "
                            "the rules were developed on")
    fresh.add_argument("--papers", type=int, default=0,
                       help="how many papers to sample (default: all that are left)")
    fresh.add_argument("--seed", type=int, default=2027)
    fresh.add_argument("--exclude", default=DEFAULT_EXCLUDE)
    fresh.add_argument("--min-sentences", type=int, default=15)
    fresh.add_argument("--max-sentences", type=int, default=700)
    fresh.add_argument("-o", "--output", help="folder for the new reports "
                       "(default: a 'fresh' folder inside the reports folder)")
    lab = sub.add_parser("label", help="label the findings one by one in the terminal")
    lab.add_argument("sheet")
    sc = sub.add_parser("score", help="print precision from a labelled sheet")
    sc.add_argument("sheet")
    args = parser.parse_args(argv)
    commands = {"make": cmd_make, "fresh": cmd_fresh, "label": cmd_label, "score": cmd_score}
    return commands[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
