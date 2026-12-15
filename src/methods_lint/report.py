"""Turn findings into text, JSON or Markdown."""

from __future__ import annotations

import json
from typing import List, Sequence, Tuple

from . import __version__
from .model import Document, Finding

Skipped = Sequence[Tuple[str, str, str]]  # (rule id, rule name, reason)


def _notes(doc: Document, skipped: Skipped) -> List[str]:
    notes = []
    n = len(doc.sentences)
    count = f"{n} sentence{'s' if n != 1 else ''}"
    if n == 0:
        notes.append(
            "No text could be read from this file. A scanned PDF holds images, "
            "not text."
        )
    elif not doc.methods_found:
        notes.append(
            f"No methods heading found, so the whole document was checked ({count})."
        )
    elif doc.methods_heading:
        notes.append(f"Checked the section headed '{doc.methods_heading}' ({count}).")
    else:
        notes.append(f"Checked the whole document ({count}).")
    if doc.is_review and n:
        notes.append(
            "This looks like a review article. Cell lines, antibodies and tools "
            "named in it may belong to other people's studies."
        )
    for rule_id, name, reason in skipped:
        notes.append(f"{rule_id} {name} skipped: {reason}.")
    return notes


def _summary(findings: Sequence[Finding]) -> str:
    n = len(findings)
    return "No findings." if n == 0 else f"{n} finding{'s' if n != 1 else ''}."


def as_text(doc: Document, findings: Sequence[Finding], skipped: Skipped = ()) -> str:
    out = [doc.source]
    for note in _notes(doc, skipped):
        out.append(f"  note: {note}")
    for f in findings:
        out.append("")
        out.append(f"  {f.rule_id} [{f.severity}] {f.rule_name}")
        out.append(f"    {f.message}")
        if f.sentence:
            out.append(f"    > {f.sentence}")
        if f.suggestion:
            out.append(f"    fix: {f.suggestion}")
    out.append("")
    out.append(_summary(findings))
    return "\n".join(out) + "\n"


def as_json(doc: Document, findings: Sequence[Finding], skipped: Skipped = ()) -> str:
    payload = {
        "tool": "methods-lint",
        "version": __version__,
        "source": doc.source,
        "methods_found": doc.methods_found,
        "methods_heading": doc.methods_heading,
        "sentences_checked": len(doc.sentences),
        "is_review": doc.is_review,
        "skipped_rules": [
            {"rule_id": i, "rule_name": n, "reason": r} for i, n, r in skipped
        ],
        "findings": [f.to_dict() for f in findings],
    }
    return json.dumps(payload, indent=2, ensure_ascii=False) + "\n"


def as_markdown(doc: Document, findings: Sequence[Finding], skipped: Skipped = ()) -> str:
    out = [f"# methods-lint report", "", f"File: `{doc.source}`", ""]
    for note in _notes(doc, skipped):
        out.append(f"> Note: {note}")
        out.append("")
    out.append(_summary(findings))
    for f in findings:
        out.append("")
        out.append(f"## {f.rule_id} {f.rule_name} ({f.severity})")
        out.append("")
        out.append(f.message)
        if f.sentence:
            out.append("")
            out.append(f"> {f.sentence}")
        if f.suggestion:
            out.append("")
            out.append(f"**Fix:** {f.suggestion}")
    return "\n".join(out) + "\n"


FORMATS = {"text": as_text, "json": as_json, "markdown": as_markdown}
