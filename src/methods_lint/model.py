"""Core data types shared by extraction, rules and reporters."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import List, Optional


@dataclass(frozen=True)
class Sentence:
    """One sentence of the text being linted, with its position in that text."""

    text: str
    start: int
    end: int


@dataclass
class Document:
    """The text a rule sees.

    ``text`` is the methods section when one was found, otherwise the whole
    manuscript (``methods_found`` is then False).
    ``full_text`` is always the whole manuscript, for rules that need to know
    whether something is stated anywhere in the paper.
    """

    source: str
    text: str
    sentences: List[Sentence] = field(default_factory=list)
    methods_found: bool = True
    methods_heading: Optional[str] = None
    full_text: str = ""  # the whole paper without its reference list
    is_review: bool = False  # a review article, not a study the authors carried out


@dataclass(frozen=True)
class Finding:
    """One problem reported by one rule."""

    rule_id: str
    rule_name: str
    severity: str  # "warning" or "info"
    message: str
    sentence: str = ""
    start: int = -1  # offset of the matched text in Document.text, -1 if none
    end: int = -1
    suggestion: str = ""

    def to_dict(self) -> dict:
        return asdict(self)
