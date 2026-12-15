"""Read a manuscript, find its methods section and split it into sentences."""

from __future__ import annotations

import re
from pathlib import Path
from typing import List, Optional, Tuple

from .model import Document, Sentence

# Headings that open a methods section.
_METHODS_HEADING = re.compile(
    r"""^\s*[^\w\s]{0,3}\s*(?:(?:\d+(?:\.\d+)*|[IVX]+)\s*[.|:]?\s+)?   # "2." / "2.1" / "2 |" / "II." / leading symbol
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
    r"""^\s*[^\w\s]{0,3}\s*(?:(?:\d+(?:\.\d+)*|[IVX]+)\s*[.|:]?\s+)?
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

_REFERENCES_HEADING = re.compile(
    r"^\s*[^\w\s]{0,3}\s*(?:(?:\d+(?:\.\d+)*|[IVX]+)\s*[.|:]?\s+)?"
    r"(?:references?|bibliography|literature\s+cited|works\s+cited)\s*[:.]?\s*$",
    re.IGNORECASE,
)


def _is_heading(line: str, pattern) -> bool:
    """True if the line is a section heading matching ``pattern``.

    A heading is short and starts with a capital letter or a number. The
    capital rule stops a wrapped title ("... and computational / methods")
    from being read as a heading.
    """
    stripped = line.strip()
    if not stripped or len(stripped) > 60 or not pattern.match(line):
        return False
    first_letter = next((c for c in stripped if c.isalpha()), "")
    return first_letter.isupper()


_SENTENCE_BREAK = re.compile(
    r"[.!?][\"')\]]*\s+(?=[A-Z0-9(\[\"'])"
    r"|(?<![\d.])\.\d{1,3}(?:[,\u2212\u2013-]\d{1,3})*\s+(?=[A-Z])"  # "...processes.47 The"
)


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
    """Extract text with pypdf, falling back to pdfminer when words are glued.

    Neither library wins on every PDF. pypdf follows the reading order of
    two-column pages well but drops the spaces between words in some
    layouts ("EXPERIMENTALSECTION"); pdfminer keeps the spaces but can
    misplace paragraphs. So pypdf goes first and its output is checked.
    """
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    raw = "\n".join((page.extract_text() or "") for page in reader.pages)
    if not _spacing_ok(raw):
        from pdfminer.high_level import extract_text

        raw = extract_text(str(path)).replace("\x0c", "\n")
    return reflow(raw)


def _spacing_ok(raw: str) -> bool:
    """False if the text is empty or has many words run together."""
    if not raw.strip():
        return False
    glued = len(re.findall(r"[a-z]{25,}", raw))
    return glued <= 5


def reflow(text: str) -> str:
    """Join lines that a PDF's page layout broke in mid-sentence.

    A line is joined to the next one unless it ends a sentence, is blank, or
    either line is a section heading. A word split by a hyphen at the line
    end is put back together ("computa-" + "tional"); a hyphen before a
    capital or a digit is kept ("HEp-" + "2", "anti-" + "Bax").
    """
    # Justified text comes out of a PDF with runs of spaces between words.
    lines = [re.sub(r"[ \t\u00a0]+", " ", line).strip() for line in text.splitlines()]
    body_lengths = sorted(len(line) for line in lines if len(line) >= 20)
    typical = body_lengths[len(body_lengths) // 2] if body_lengths else 0
    out = []
    buffer = ""
    for i, current in enumerate(lines):
        if not current:
            if buffer:
                out.append(buffer)
                buffer = ""
            out.append("")
            continue
        following = next((line for line in lines[i + 1 :] if line), "")
        if _any_heading(current) or (
            not buffer and _looks_like_subheading(current, following, typical)
        ):
            if buffer:
                out.append(buffer)
                buffer = ""
            out.append(current)
            continue
        if not buffer:
            buffer = current
        elif buffer.endswith(("-", "\u2010")) and current[:1].islower():
            buffer = buffer[:-1] + current
        elif buffer.endswith(("-", "\u2010", "\u2011", "\u2212")):
            buffer = buffer + current
        else:
            buffer = buffer + " " + current
        if buffer.endswith((".", "!", "?", ".)", '."', ".]")):
            out.append(buffer)
            buffer = ""
    if buffer:
        out.append(buffer)
    return "\n".join(out)


_SUBHEADING_VERB = re.compile(r"\b(?:was|were|is|are|has|have|had)\b", re.IGNORECASE)


def _looks_like_subheading(line: str, following: str, typical: int) -> bool:
    """True for a line such as "Cell culture reagents and antibodies".

    A sub-heading starts a paragraph, is clearly shorter than a normal text
    line, is a noun phrase with no end punctuation, and is followed by a line
    that starts a sentence. Keeping it on its own line stops its words from
    being read as part of the first sentence of the paragraph.
    """
    if typical < 30 or len(line) > min(70, 0.7 * typical) or len(line.split()) > 10:
        return False
    if not (line[0].isupper() or line[0].isdigit()):
        return False
    if line[-1] in ".!?:;,-" or _SUBHEADING_VERB.search(line):
        return False
    return bool(following) and (following[0].isupper() or following[0].isdigit())


def _any_heading(line: str) -> bool:
    return (
        _is_heading(line, _METHODS_HEADING)
        or _is_heading(line, _NEXT_HEADING)
        or _is_heading(line, _REFERENCES_HEADING)
    )


def strip_references(text: str) -> str:
    """Drop the reference list, so cited titles are not linted.

    Only a references heading in the second half of the text counts.
    """
    lines = text.splitlines(keepends=True)
    position = 0
    cut = None
    for line in lines:
        if position > len(text) / 2 and _is_heading(line, _REFERENCES_HEADING):
            cut = position
        position += len(line)
    return text if cut is None else text[:cut].rstrip()


_ABSTRACT_WORD = re.compile(r"\b(?:Abstract|ABSTRACT)\b")
_LABEL_CHARS = 300


def find_methods(text: str) -> Tuple[str, Optional[str]]:
    """Return (methods_text, heading).

    A methods section runs from a methods heading to the next top-level
    heading. A paper can have several such headings (a structured abstract
    has its own short "Methods" paragraph), so the longest section wins.
    A heading line that occurs three times or more is not a section heading,
    and neither is an article-type label printed above the abstract.
    If no heading is found, returns (text, None).
    """
    lines = text.splitlines(keepends=True)
    # A line that keeps coming back ("Experimental" at the top of every page
    # of a table headed "Experimental model") is a column or page header.
    repeats: dict = {}
    for line in lines:
        key = line.strip().lower()
        repeats[key] = repeats.get(key, 0) + 1
    # A journal prints the article type ("METHODOLOGY", "Methods") above the
    # title. Such a label comes before the abstract; a methods section never does.
    abstract = _ABSTRACT_WORD.search(text)
    label_zone = abstract.start() if abstract else 0
    candidates = []
    position = 0
    for i, line in enumerate(lines):
        if (
            _is_heading(line, _METHODS_HEADING)
            and repeats[line.strip().lower()] < 3
            and position >= label_zone
        ):
            candidates.append((i, position))
        position += len(line)
    # With no "Abstract" to go by, a heading in the first lines is a label if
    # a second methods heading follows it.
    if not abstract and len(candidates) > 1 and candidates[0][1] < _LABEL_CHARS:
        candidates = candidates[1:]
    best_body, best_heading = "", None
    for i, _ in candidates:
        line = lines[i]
        end_line = len(lines)
        for j in range(i + 1, len(lines)):
            if _is_heading(lines[j], _NEXT_HEADING):
                end_line = j
                break
        body = "".join(lines[i + 1 : end_line]).strip()
        if best_heading is None or len(body) > len(best_body):
            best_body, best_heading = body, line.strip()
    if best_heading is None:
        return text, None
    return best_body, best_heading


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


# --- Is this a review? -------------------------------------------------------

# The methods of a review describe a search of the literature.
_LITERATURE_SEARCH = re.compile(
    r"\b(?:literature|electronic|systematic|comprehensive)\s+search\w*|"
    r"\bsearch\s+strateg(?:y|ies)\b|\bPRISMA\b|"
    r"\b(?:PubMed|Scopus|Web\s+of\s+Science|Google\s+Scholar|Embase|MEDLINE)\b"
    r"[^.]{0,200}\bsearch\w*|"
    r"\bsearch\w*\b[^.]{0,200}\b(?:PubMed|Scopus|Web\s+of\s+Science|"
    r"Google\s+Scholar|Embase|MEDLINE)\b",
    re.IGNORECASE,
)
# A review says so at the top: an article-type label, or its abstract.
_REVIEW_LABEL = re.compile(r"\bREVIEW(?:\s+(?:ARTICLE|PAPER))?\b|\bMini[- ]?[Rr]eview\b")
_REVIEW_ABSTRACT = re.compile(
    r"\b(?:this|the\s+present|the\s+current|our)\s+(?:\w+\s+){0,2}review\b|"
    r"\baim\s+of\s+(?:this|the)\s+review\b|"
    r"\b(?:systematic|narrative|scoping|comprehensive|literature)\s+review\b|"
    r"\bmeta-analysis\b",
    re.IGNORECASE,
)
_FRONT_MATTER = 3000  # characters: title, authors and abstract


def looks_like_review(full_text: str, methods: str = "") -> bool:
    """True if the paper is a review and not a study the authors carried out.

    Three signs count: an article-type label ("REVIEW") or the abstract saying
    so near the top of the paper, or methods that describe a search of the
    literature.
    """
    front = full_text[:_FRONT_MATTER]
    if _REVIEW_LABEL.search(front) or _REVIEW_ABSTRACT.search(front):
        return True
    return bool(methods and _LITERATURE_SEARCH.search(methods))


def load_document(path: Path, whole_document: bool = False) -> Document:
    """Read a file and return the Document that rules will check."""
    text = read_text(path)
    if whole_document:
        body, heading, found = strip_references(text), None, True
    else:
        body, heading = find_methods(text)
        found = heading is not None
        if not found:
            body = strip_references(body)
    return Document(
        source=str(path),
        text=body,
        sentences=split_sentences(body),
        methods_found=found,
        methods_heading=heading,
        full_text=strip_references(text),
        is_review=looks_like_review(text, body if found else ""),
    )
