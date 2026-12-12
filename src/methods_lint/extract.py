"""Read a manuscript, find its methods section and split it into sentences."""

from __future__ import annotations

import re
from pathlib import Path
from typing import List, Optional, Tuple

from .model import Document, Sentence

# Headings that open a methods section.
_METHODS_HEADING = re.compile(
    r"""^\s*(?:\d+(?:\.\d+)*\.?\s+)?           # optional numbering: "2." / "2.1"
        (?:
            materials?\s+(?:and|&)\s+methods? |
            methods?\s+(?:and|&)\s+materials? |
            (?:online\s+|star\s*[★*]?\s*)?methods? |
            experimental\s+(?:section|procedures?|methods?|details?) |
            experimental |
            methodology |
            patients?\s+and\s+methods? |
            subjects?\s+and\s+methods?
        )\s*[:.]?\s*$""",
    re.IGNORECASE | re.VERBOSE,
)

# Headings that close it.
_NEXT_HEADING = re.compile(
    r"""^\s*(?:\d+(?:\.\d+)*\.?\s+)?
        (?:
            results?(?:\s+(?:and|&)\s+discussion)? |
            discussion | conclusions? | acknowledge?ments? | references? |
            bibliography | funding | author\s+contributions? |
            data\s+availability(?:\s+statement)? | code\s+availability |
            competing\s+interests? | conflicts?\s+of\s+interest |
            declaration\s+of\s+(?:competing\s+)?interests? |
            supplementary\s+(?:materials?|information) |
            supporting\s+information | abbreviations
        )\s*[:.]?\s*$""",
    re.IGNORECASE | re.VERBOSE,
)

# Tokens ending in a full stop that do not end a sentence.
_ABBREVIATIONS = {
    "e.g.", "i.e.", "et al.", "al.", "fig.", "figs.", "cat.", "no.", "nos.",
    "vs.", "approx.", "ca.", "cf.", "inc.", "ltd.", "co.", "corp.", "dr.",
    "prof.", "st.", "ref.", "refs.", "eq.", "eqs.", "sp.", "spp.", "vol.",
}

_SENTENCE_BREAK = re.compile(r"[.!?][\"')\]]*\s+(?=[A-Z0-9(\[\"'])")


def read_text(path: Path) -> str:
    """Return the plain text of a .docx, .pdf, .txt or .md file."""
    suffix = path.suffix.lower()
    if suffix == ".docx":
        return _read_docx(path)
    if suffix == ".pdf":
        return _read_pdf(path)
    if suffix in {".txt", ".md", ".text", ""}:
        return path.read_text(encoding="utf-8", errors="replace")
    raise ValueError(
        f"Unsupported file type '{suffix}'. Use .docx, .pdf, .txt or .md."
    )


def _read_docx(path: Path) -> str:
    import docx  # python-docx

    document = docx.Document(str(path))
    parts = [p.text for p in document.paragraphs]
    for table in document.tables:
        for row in table.rows:
            parts.append("\t".join(cell.text for cell in row.cells))
    return "\n".join(parts)


def _read_pdf(path: Path) -> str:
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    return "\n".join((page.extract_text() or "") for page in reader.pages)


def find_methods(text: str) -> Tuple[str, Optional[str]]:
    """Return (methods_text, heading).

    The methods section runs from the first methods heading to the next
    top-level heading. If no heading is found, returns (text, None).
    """
    lines = text.splitlines(keepends=True)
    start_line = None
    heading = None
    for i, line in enumerate(lines):
        if len(line.strip()) <= 60 and _METHODS_HEADING.match(line):
            start_line = i
            heading = line.strip()
            break
    if start_line is None:
        return text, None

    end_line = len(lines)
    for j in range(start_line + 1, len(lines)):
        if len(lines[j].strip()) <= 60 and _NEXT_HEADING.match(lines[j]):
            end_line = j
            break
    return "".join(lines[start_line + 1 : end_line]).strip(), heading


def split_sentences(text: str) -> List[Sentence]:
    """Split text into sentences, keeping character offsets."""
    sentences: List[Sentence] = []
    for block_match in re.finditer(r"[^\n]+", text):  # never join across lines
        block = block_match.group()
        offset = block_match.start()
        begin = 0
        for m in _SENTENCE_BREAK.finditer(block):
            candidate = block[begin : m.end()].rstrip()
            words = candidate.split()
            last_token = words[-1].lower().lstrip("([{\"'") if words else ""
            if last_token in _ABBREVIATIONS:
                continue
            # A single capital letter before the stop is usually an initial.
            if re.search(r"(?:^|\s)[A-Z]\.$", candidate):
                continue
            _append(sentences, block, begin, m.end(), offset)
            begin = m.end()
        _append(sentences, block, begin, len(block), offset)
    return sentences


def _append(out: List[Sentence], block: str, begin: int, end: int, offset: int) -> None:
    raw = block[begin:end]
    stripped = raw.strip()
    if not stripped:
        return
    lead = len(raw) - len(raw.lstrip())
    start = offset + begin + lead
    out.append(Sentence(text=stripped, start=start, end=start + len(stripped)))


def load_document(path: Path, whole_document: bool = False) -> Document:
    """Read a file and return the Document that rules will check."""
    text = read_text(path)
    if whole_document:
        body, heading, found = text, None, True
    else:
        body, heading = find_methods(text)
        found = heading is not None
    return Document(
        source=str(path),
        text=body,
        sentences=split_sentences(body),
        methods_found=found,
        methods_heading=heading,
    )
