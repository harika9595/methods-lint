"""The rule interface and registry.

To add a rule: subclass ``Rule``, set ``id`` / ``name`` / ``description``,
implement ``check`` and decorate the class with ``@register``. Then import
the module in ``methods_lint/rules/__init__.py``.
"""

from __future__ import annotations

import re
from abc import ABC, abstractmethod
from typing import Dict, Iterable, List, Optional, Tuple, Type

from ..model import Document, Finding, Sentence

# A table read out of a PDF arrives as one very long "sentence", often full of
# bullets and arrows. Its rows usually summarise other people's work, so rules
# that look for what the authors themselves did should not read it.
_MAX_PROSE_LENGTH = 700
_TABLE_MARKS = re.compile(r"[\u2022\u2193\u2191]")  # bullet, down arrow, up arrow


def is_prose(text: str) -> bool:
    """False for text that looks like a flattened table rather than a sentence."""
    return len(text) <= _MAX_PROSE_LENGTH and len(_TABLE_MARKS.findall(text)) < 3


def prose_sentences(doc: Document) -> List[Sentence]:
    """The document's sentences without the ones that look like tables."""
    return [sentence for sentence in doc.sentences if is_prose(sentence.text)]


class Rule(ABC):
    id: str = ""           # stable code, e.g. "ML001"
    name: str = ""         # short kebab-case name, e.g. "problematic-cell-line"
    description: str = ""  # one sentence shown by `methods-lint rules`
    severity: str = "warning"

    def available(self) -> Tuple[bool, str]:
        """Return (True, "") if the rule can run, else (False, reason)."""
        return True, ""

    def applies(self, doc: Document) -> Tuple[bool, str]:
        """Return (True, "") if the rule can judge this document, else (False, reason)."""
        return True, ""

    @abstractmethod
    def check(self, doc: Document) -> List[Finding]:
        """Return the findings for this document."""

    def finding(self, message: str, **kwargs) -> Finding:
        """Build a Finding pre-filled with this rule's id, name and severity."""
        kwargs.setdefault("severity", self.severity)
        return Finding(rule_id=self.id, rule_name=self.name, message=message, **kwargs)


_REGISTRY: Dict[str, Type[Rule]] = {}


def register(cls: Type[Rule]) -> Type[Rule]:
    if not cls.id or not cls.name:
        raise ValueError(f"{cls.__name__} must define 'id' and 'name'")
    if cls.id in _REGISTRY:
        raise ValueError(f"Duplicate rule id {cls.id}")
    _REGISTRY[cls.id] = cls
    return cls


def all_rules() -> List[Type[Rule]]:
    return [_REGISTRY[key] for key in sorted(_REGISTRY)]


def select_rules(
    select: Optional[Iterable[str]] = None, ignore: Optional[Iterable[str]] = None
) -> List[Rule]:
    """Instantiate rules, filtered by id or name."""
    wanted = {s.lower() for s in select} if select else None
    unwanted = {s.lower() for s in ignore} if ignore else set()
    known = {c.id.lower() for c in all_rules()} | {c.name.lower() for c in all_rules()}
    unknown = ((wanted or set()) | unwanted) - known
    if unknown:
        raise ValueError(f"Unknown rule(s): {', '.join(sorted(unknown))}")
    rules = []
    for cls in all_rules():
        keys = {cls.id.lower(), cls.name.lower()}
        if wanted is not None and not (keys & wanted):
            continue
        if keys & unwanted:
            continue
        rules.append(cls())
    return rules
