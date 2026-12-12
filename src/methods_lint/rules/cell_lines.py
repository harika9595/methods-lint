"""ML001: cell lines that Cellosaurus lists as problematic."""

from __future__ import annotations

import re
from typing import List, Optional, Tuple

from .. import data
from ..model import Document, Finding
from .base import Rule, register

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
            return False, "cell line data not installed; run `methods-lint update-data`"
        return True, ""

    def check(self, doc: Document) -> List[Finding]:
        if self._index is None:
            return []
        names = self._index["names"]
        lines = self._index["lines"]
        findings: List[Finding] = []
        seen = set()  # report each cell line once per document

        for sentence in doc.sentences:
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


def _plausible(surface: str, key: str, sentence: str, start: int, end: int) -> bool:
    """Guard against names that collide with ordinary words or units."""
    # Cell line names are written with capitals or digits; "wish" is a verb.
    if surface.islower() and surface.isalpha():
        return False
    # Short or purely alphabetic names (KB, WISH, Chang) need cell-culture context.
    if len(key) <= 4 or key.isalpha():
        window = sentence[max(0, start - _CONTEXT_WINDOW) : end + _CONTEXT_WINDOW]
        outside = window.replace(surface, " ", 1)
        return bool(_CONTEXT.search(outside))
    return True
