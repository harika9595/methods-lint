"""ML003: rigor statements that the paper never makes.

The rule first works out what kind of study the methods describe (animal
experiments, human participants, cell culture). For each kind it then looks
through the whole paper for the statements a reader needs, and reports the
ones that appear nowhere. A statement counts whether it is positive or
negative: "animals were not randomised" is still a report.
"""

from __future__ import annotations

import re
from typing import List, Optional, Pattern, Tuple

from ..extract import split_sentences
from ..model import Document, Finding, Sentence
from .base import Rule, register

_ANIMALS = (
    r"(?:mice|rats|rabbits|hamsters|gerbils|guinea\s+pigs|zebrafish|dogs|pigs|"
    r"minipigs|piglets|sheep|goats|monkeys|macaques|primates|animals)"
)
_ANIMAL = (
    r"(?:mice|mouse|rats?|rabbits?|hamsters?|gerbils?|guinea\s+pigs?|zebrafish|"
    r"dogs?|pigs?|minipigs?|piglets?|sheep|goats?|monkeys?|macaques?|animals?)"
)

# --- What kind of study is this? --------------------------------------------

_ANIMAL_STUDY = re.compile(
    rf"\b{_ANIMALS}\s+(?:were|was)\s+(?:then\s+|randomly\s+|subsequently\s+)?"
    r"(?:housed|divided|assigned|allocated|an[a]?esthetized|an[a]?esthetised|"
    r"sacrificed|euthani[sz]ed|injected|treated|administered|fed|kept|maintained|"
    r"purchased|obtained|acquired|supplied|acclimat\w+|implanted|inoculated|"
    r"grouped|randomi[sz]ed|killed|operated|given|dosed|fasted|weighed|used|"
    r"subjected|immuni[sz]ed|bred|raised)\b"
    rf"|\b(?:male|female)\s+(?:[\w/.-]+\s+){{0,4}}{_ANIMALS}\b"
    rf"|\b{_ANIMALS}\s*\(\s*n\s*="
    r"|\banimal\s+(?:experiments?|experimentation|studies|study|procedures?|protocols?)\b"
    r"|\b(?:tumou?r-bearing|xenograft(?:ed)?)\s+(?:nude\s+)?(?:mice|rats|models?)\b",
    re.IGNORECASE,
)
_HUMAN_STUDY = re.compile(
    r"\b(?:patients|participants|volunteers|subjects|donors|individuals)\s+"
    r"(?:were|was)\s+(?:recruited|enrolled|included|randomi[sz]ed|screened|"
    r"asked|interviewed|followed)\b"
    r"|\b(?:recruited|enrolled)\s+(?:from|at|between|in)\b"
    r"|\binformed\s+consent\b"
    r"|\bhealthy\s+(?:volunteers|donors|controls)\b"
    r"|\b(?:samples?|specimens?|tissues?|biops(?:y|ies)|blood)\s+(?:were|was)\s+"
    r"(?:collected|obtained|taken|drawn)\s+from\s+(?:\w+\s+){0,3}"
    r"(?:patients|volunteers|donors|participants)\b",
    re.IGNORECASE,
)
_CELL_STUDY = re.compile(
    r"\bcells?\s+(?:were|was)\s+(?:then\s+|initially\s+|routinely\s+)?"
    r"(?:cultured|seeded|maintained|grown|plated|passaged|subcultured|"
    r"purchased|obtained|transfected|incubated)\b"
    r"|\bcell\s+lines?\b"
    r"|\b(?:cultured|maintained|grown)\s+in\s+(?:[\w/.-]+\s+){0,6}"
    r"(?:DMEM|RPMI|MEM|medium|media)\b",
    re.IGNORECASE,
)

# --- The statements ---------------------------------------------------------

_RANDOM_WORD = re.compile(
    r"\brandomly\b|\brandomi[sz](?:ed|ation)\b|\bat\s+random\b|"
    r"\brandom\s+(?:allocation|assignment|number)", re.IGNORECASE)
_RANDOM_OBJECT = re.compile(
    rf"\b(?:{_ANIMAL}|groups?|patients|participants|subjects|volunteers|cohorts?)\b",
    re.IGNORECASE,
)
_BLINDING = re.compile(
    r"\b(?:double-|single-)?blind(?:ed|ing|ly)?\b|\bmasked\b|\bunaware\s+of\b|"
    r"\bwithout\s+knowledge\s+of\b", re.IGNORECASE)
_SAMPLE_SIZE = re.compile(
    r"\bsample[- ]sizes?\b|\bpower\s+(?:analysis|calculations?)\b|"
    r"\bstatistical\s+power\b|\bG\s?\*?\s?Power\b|\ba\s+priori\b|"
    r"\bresource\s+equation\b|\bnumber\s+of\s+animals\s+(?:was|were)\s+"
    r"(?:determined|calculated|chosen|based)", re.IGNORECASE)
_SEX = re.compile(r"\b(?:fe)?males?\b|\bsex(?:es)?\b|\bgender\b", re.IGNORECASE)
_ANIMAL_ETHICS = re.compile(
    r"\bethic\w*|\bIACUC\b|\bIAEC\b|\bCPCSEA\b|\banimal\s+care\s+and\s+use\b|"
    r"\banimal\s+welfare\b|\bapproved\s+by\b|\bapproval\s+(?:no|number|id)\b|"
    r"\bARRIVE\b|\bDirective\s+2010/63\b|"
    r"\bGuide\s+for\s+the\s+Care\s+and\s+Use\b|\bproject\s+licen[cs]e\b",
    re.IGNORECASE,
)
_HUMAN_ETHICS = re.compile(
    r"\bethic\w*|\bIRB\b|\binstitutional\s+review\s+board\b|"
    r"\bDeclaration\s+of\s+Helsinki\b|\bapproved\s+by\b", re.IGNORECASE)
_CONSENT = re.compile(r"\bconsent(?:ed)?\b", re.IGNORECASE)
_AUTHENTICATION = re.compile(
    r"\bauthenticat\w+|\bSTR\s+(?:profil\w+|analysis|typing|genotyp\w+)|"
    r"\bshort\s+tandem\s+repeats?\b|\bkaryotyp\w+", re.IGNORECASE)
_MYCOPLASMA = re.compile(r"\bmycoplasma\b", re.IGNORECASE)

# (key, what is missing, how to fix it)
_ANIMAL_ITEMS: List[Tuple[str, str, str]] = [
    ("randomisation", "how animals were allocated to groups (randomisation)",
     "State whether animals were randomised to groups and by what method; if "
     "they were not, say so (ARRIVE 2.0, item 4)."),
    ("blinding", "blinding",
     "State who was unaware of group allocation during the experiment, outcome "
     "assessment and analysis; if no one was, say so (ARRIVE 2.0, item 5)."),
    ("sample size", "how the sample size was decided",
     "Explain how the number of animals per group was chosen, for example by "
     "a power calculation (ARRIVE 2.0, item 2)."),
    ("sex", "the sex of the animals",
     "Give the sex of the animals used (ARRIVE 2.0, item 8)."),
    ("ethics", "ethical approval for the animal work",
     "Name the committee that approved the animal work and give the approval "
     "number (ARRIVE 2.0, item 14)."),
]
_HUMAN_ITEMS: List[Tuple[str, str, str]] = [
    ("ethics", "ethical approval for the work with human participants or samples",
     "Name the ethics committee or review board that approved the study and "
     "give the approval number."),
    ("consent", "informed consent",
     "State whether participants gave informed consent, or why it was not "
     "required."),
]
_CELL_ITEMS: List[Tuple[str, str, str]] = [
    ("authentication", "cell line authentication",
     "If established cell lines were used, state how and when they were "
     "authenticated, for example by STR profiling."),
    ("mycoplasma", "mycoplasma testing",
     "State whether the cultures were tested for mycoplasma contamination, "
     "and how often."),
]


def _first(pattern: Pattern[str], sentences: List[Sentence]) -> Optional[Sentence]:
    for sentence in sentences:
        if pattern.search(sentence.text):
            return sentence
    return None


@register
class RigorStatements(Rule):
    id = "ML003"
    name = "rigor-statements"
    description = (
        "Reports rigor statements the paper never makes: randomisation, "
        "blinding, sample size, sex and ethics for animal work; ethics and "
        "consent for human work; authentication and mycoplasma testing for "
        "cell culture."
    )

    def check(self, doc: Document) -> List[Finding]:
        # What was done is judged from the methods; whether it is reported is
        # judged from the whole paper, because ethics statements often sit in
        # a separate section.
        everywhere = split_sentences(doc.full_text) if doc.full_text else doc.sentences
        present = self._present(everywhere)
        findings: List[Finding] = []

        animal = _first(_ANIMAL_STUDY, doc.sentences)
        if animal:
            findings.extend(
                self._missing("animal experiments", animal, _ANIMAL_ITEMS, present, "animal ")
            )
        human = _first(_HUMAN_STUDY, doc.sentences)
        if human:
            findings.extend(
                self._missing("work with human participants or samples", human,
                              _HUMAN_ITEMS, present, "human ")
            )
        cells = _first(_CELL_STUDY, doc.sentences)
        if cells:
            findings.extend(self._missing("cell culture", cells, _CELL_ITEMS, present, ""))
        return findings

    @staticmethod
    def _present(sentences: List[Sentence]) -> set:
        found = set()
        for sentence in sentences:
            text = sentence.text
            if _RANDOM_WORD.search(text) and _RANDOM_OBJECT.search(text):
                found.add("randomisation")
            if _BLINDING.search(text):
                found.add("blinding")
            if _SAMPLE_SIZE.search(text):
                found.add("sample size")
            if _SEX.search(text):
                found.add("sex")
            if _ANIMAL_ETHICS.search(text):
                found.add("animal ethics")
            if _HUMAN_ETHICS.search(text):
                found.add("human ethics")
            if _CONSENT.search(text):
                found.add("consent")
            if _AUTHENTICATION.search(text):
                found.add("authentication")
            if _MYCOPLASMA.search(text):
                found.add("mycoplasma")
        return found

    def _missing(self, study, evidence, items, present, ethics_prefix) -> List[Finding]:
        findings = []
        for key, what, fix in items:
            lookup = ethics_prefix + key if key == "ethics" else key
            if lookup in present:
                continue
            findings.append(
                self.finding(
                    f"The methods describe {study}, but the paper does not mention {what}.",
                    sentence=evidence.text,
                    start=evidence.start,
                    end=evidence.end,
                    suggestion=fix,
                )
            )
        return findings
