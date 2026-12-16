"""ML001: cell lines that Cellosaurus lists as problematic."""

from __future__ import annotations

import re
from typing import List, Optional, Tuple

from .. import data
from ..model import Document, Finding
from .base import Rule, prose_sentences, register

# A token is a run of letters/digits, optionally joined by - / .
_TOKEN = re.compile(r"[A-Za-z0-9]+(?:[-/.][A-Za-z0-9]+)*")
_MAX_TOKENS = 4

# Words that show the text is talking about cultured cells.
_CONTEXT = re.compile(
    r"\b(?:cells?|cell\s+lines?|lines?|cultures?|cultured|monolayers?|"
    r"xenografts?|ATCC|DSMZ|ECACC|JCRB|RRID)\b",
    re.IGNORECASE,
)
_CONTEXT_WINDOW = 60  # characters either side of the match


@register
class ProblematicCellLine(Rule):
    id = "ML001"
    name = "problematic-cell-line"
    description = (
        "Flags cell lines that Cellosaurus marks as misidentified, "
        "contaminated or otherwise problematic."
    )

    def __init__(self, index: Optional[dict] = None):
        self._index = index if index is not None else data.load_index()

    def available(self) -> Tuple[bool, str]:
        if self._index is None:
            if data.index_is_outdated():
                return False, (
                    "cell line data was built by an older version; "
                    "run `methods-lint update-data` to rebuild it"
                )
            return False, "cell line data not installed; run `methods-lint update-data`"
        return True, ""

    def applies(self, doc: Document) -> Tuple[bool, str]:
        if doc.is_review:
            return False, (
                "a review article names cell lines that other people used, "
                "not the authors' own"
            )
        return True, ""

    def check(self, doc: Document) -> List[Finding]:
        if self._index is None:
            return []
        names = self._index["names"]
        lines = self._index["lines"]
        labels = self._index.get("labels", {})
        findings: List[Finding] = []
        seen = set()  # report each cell line once per document

        for sentence in prose_sentences(doc):
            tokens = list(_TOKEN.finditer(sentence.text))
            used = [False] * len(tokens)
            for size in range(min(_MAX_TOKENS, len(tokens)), 0, -1):  # longest first
                for i in range(len(tokens) - size + 1):
                    if any(used[i : i + size]):
                        continue
                    start, end = tokens[i].start(), tokens[i + size - 1].end()
                    surface = sentence.text[start:end]
                    key = data.normalize(surface)
                    hits = names.get(key)
                    if not hits:
                        continue
                    if not _plausible(surface, key, sentence.text, start, end):
                        continue
                    if not any(_aligned(surface, label) for label in labels.get(key, [surface])):
                        continue
                    for j in range(i, i + size):
                        used[j] = True
                    for idx in hits:
                        line = lines[idx]
                        if line["accession"] in seen:
                            continue
                        seen.add(line["accession"])
                        findings.append(
                            self.finding(
                                f"'{surface}' matches {line['name']} "
                                f"({line['accession']}), which Cellosaurus lists as a "
                                f"problematic cell line: {line['problem']}",
                                severity=_severity(line["problem"]),
                                sentence=sentence.text,
                                start=sentence.start + start,
                                end=sentence.start + end,
                                suggestion=(
                                    "Check the entry at https://www.cellosaurus.org/"
                                    f"{line['accession']}, authenticate the line (for "
                                    "example by STR profiling) and state its true "
                                    "identity in the text."
                                ),
                            )
                        )
        return findings


_MILD = re.compile(r"^\s*(?:Misclassified|Possibly|Probably|Partially)\b", re.IGNORECASE)


def _severity(problem: str) -> str:
    """"warning" for contaminated or misidentified lines; "info" when the note
    says the line is misclassified, or only possibly or partially affected."""
    return "info" if _MILD.match(problem) else "warning"


# "24 h", "10 mM", "5 min": a number and a unit, never a cell line.
_QUANTITY = re.compile(
    r"^\d+(?:[.,]\d+)?\s?(?:h|hr|hrs|hours?|min|mins|s|sec|d|days?|wk|w|weeks?|mo|y|"
    r"g|mg|[μµu]g|ng|kg|ml|l|[μµu]l|mm|cm|m|nm|[μµu]m|mM|M|nM|[μµu]M|pM|kDa|Da|bp|kb|"
    r"x|%|°C|C|K|V|W|Hz|rpm|U|IU|Gy|Pa|kPa|N|J)$",
    re.IGNORECASE,
)
_CELLS_NEXT = re.compile(r"^\W{0,3}(?:\w+\W+)?(?:cells?|cell\s+lines?)\b", re.IGNORECASE)
_CELL_LINE_BEFORE = re.compile(r"\bcell\s+lines?\W{0,3}$", re.IGNORECASE)
# "Delle Cave et al.", "Chang et al.": a surname, not a cell line.
_ET_AL_NEXT = re.compile(r"^\s*(?:and\s+[A-Z][\w'-]+\s*)?et\s+al\b", re.IGNORECASE)
# "EVOS FL Cell Imaging System", "FL cell sorter": part of an instrument's name.
_INSTRUMENT_NEXT = re.compile(
    r"^\W{0,3}cell\s+(?:imaging|sorters?|sorting|counters?|counting|analy[sz]ers?|"
    r"systems?|stations?|imagers?)\b",
    re.IGNORECASE,
)


def _plausible(surface: str, key: str, sentence: str, start: int, end: int) -> bool:
    """Guard against names that collide with ordinary words, units or codes."""
    # Cell line names carry a capital letter: "wish", "be an" and "24 h" do not.
    if not any(ch.isupper() for ch in surface):
        return False
    if _QUANTITY.match(surface):
        return False
    if _ET_AL_NEXT.match(sentence[end:]) or _INSTRUMENT_NEXT.match(sentence[end:]):
        return False
    # Very short names (KB, H2) must sit right next to "cells" / "cell line".
    if len(key) <= 3:
        return bool(
            _CELLS_NEXT.match(sentence[end:]) or _CELL_LINE_BEFORE.search(sentence[:start])
        )
    # Other short or purely alphabetic names (WISH, Chang) need context nearby.
    if len(key) <= 4 or key.isalpha():
        window = sentence[max(0, start - _CONTEXT_WINDOW) : end + _CONTEXT_WINDOW]
        outside = window.replace(surface, " ", 1)
        return bool(_CONTEXT.search(outside))
    return True


def _aligned(surface: str, label: str) -> bool:
    """A space in the text is only allowed where the name has a separator.

    "Hep 2" fits "HEp-2" and "Chang liver" fits "Chang Liver", but "be an"
    does not fit "BEAN" and "24 h" does not fit "24H".
    """
    pieces = [data.normalize(piece) for piece in surface.split()]
    if len(pieces) <= 1:
        return True
    boundaries = set()
    position = 0
    for chunk in re.split(r"[^A-Za-z0-9]+", label):
        position += len(data.normalize(chunk))
        boundaries.add(position)
    position = 0
    for piece in pieces[:-1]:
        position += len(piece)
        if position not in boundaries:
            return False
    return True
