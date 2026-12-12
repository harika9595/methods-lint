"""ML002: research resources described without an RRID.

Four kinds of resource are checked: antibodies, cell lines, organisms and
software. To keep false positives low, a resource is only flagged when the
sentence carries a clear cue that a specific, identifiable resource is being
described (a supplier, a catalogue number, a repository, a named program).
"""

from __future__ import annotations

import re
from typing import List, Pattern, Tuple

from ..model import Document, Finding, Sentence
from .base import Rule, register

# --- RRIDs already present -------------------------------------------------

_RRID_ANY = re.compile(r"\bRRID\s*:\s*[A-Za-z]+[_:]?\s*\w+", re.IGNORECASE)
_RRID_ANTIBODY = re.compile(r"\bRRID\s*:\s*AB_\d+", re.IGNORECASE)
_RRID_CELL_LINE = re.compile(r"\bRRID\s*:\s*CVCL_\w+", re.IGNORECASE)
_RRID_SOFTWARE = re.compile(r"\bRRID\s*:\s*SCR_\d+", re.IGNORECASE)

# --- Antibodies ------------------------------------------------------------

_ANTIBODY = re.compile(
    r"\banti-[^\s,;:()\[\]]+|\bantibod(?:y|ies)\b|\bmAbs?\b", re.IGNORECASE
)
# "anti-inflammatory", "anti-cancer" and the like describe effects, not reagents.
_ANTI_ADJECTIVE = re.compile(
    r"^anti-\S*(?:ory|ive|otic|genic|bial|erial|oxidants?|cancer|tumou?r|"
    r"tumou?ral|fade|viral|fungal|static|mitotic|diabetic|malarial|"
    r"parasitic|neoplastic|coagulants?|biotics?|sense)$",
    re.IGNORECASE,
)
_VENDOR = re.compile(
    r"\b(?:Abcam|Cell\s+Signal(?:l)?ing|CST|Santa\s+Cruz|Sigma(?:-Aldrich)?|"
    r"Merck|Millipore|Thermo(?:\s*Fisher)?|Invitrogen|BD\s+(?:Biosciences|"
    r"Pharmingen)|BioLegend|Proteintech|Novus|R&D\s+Systems|Bio-Rad|ABclonal|"
    r"Affinity\s+Biosciences|Elabscience|Bioss|GeneTex|Jackson\s+Immuno"
    r"Research|Dako|Agilent|eBioscience|Miltenyi|Enzo|Bethyl|LI-COR|Abnova|"
    r"Origene|Boster|Wuhan\s+Servicebio|Servicebio|Biorbyt|Cusabio|Abbkine|"
    r"Immunoway|Epitomics|Upstate|Chemicon|Calbiochem|Zymed|Vector\s+Lab"
    r"oratories)\b",
    re.IGNORECASE,
)
_CATALOG = re.compile(
    r"\bcat(?:alog(?:ue)?)?\.?\s*(?:no\.?|number|num\.?|#)\s*[:#]?\s*\w*\d[\w-]*"
    r"|\bcat\s*#\s*\w*\d[\w-]*"
    r"|#\s?[A-Za-z]{0,4}-?\d{3,}[\w-]*"
    r"|\b(?:ab|sc-|MA\d-|PA\d-)\d{3,}\b",
    re.IGNORECASE,
)

# --- Cell lines ------------------------------------------------------------

_CELL_WORD = re.compile(r"\bcells?\b|\bcell\s+lines?\b", re.IGNORECASE)
_CELL_SOURCE = re.compile(
    r"\b(?:ATCC|American\s+Type\s+Culture\s+Collection|DSMZ|ECACC|European\s+"
    r"Collection\s+of\s+(?:Authenticated\s+)?Cell\s+Cultures|JCRB|RIKEN|NCCS|"
    r"National\s+Cent(?:re|er)\s+for\s+Cell\s+Science|KCLB|Korean\s+Cell\s+Line"
    r"\s+Bank|Cell\s+Lines\s+Service|CLS|Coriell|NCI-?DTP|Cell\s+Bank\s+of\s+"
    r"the\s+Chinese\s+Academy\s+of\s+Sciences|Procell|Cobioer)\b"
)

# --- Organisms -------------------------------------------------------------

_STRAIN = re.compile(
    r"\b(?:C57BL/6[A-Za-z]*|BALB/c[A-Za-z]*|NOD[-/ ]SCID|NSG|NOD/ShiLtJ|"
    r"Swiss\s+albino|CD-?1|FVB(?:/N)?|DBA/2|C3H(?:/He[A-Za-z]*)?|129S\d?|"
    r"athymic\s+nude|nu/nu|Sprague[- ]Dawley|Wistar|Long[- ]Evans|"
    r"Fischer\s+344|F344)\b"
)
_ANIMAL_SUPPLIER = re.compile(
    r"\b(?:Jackson\s+Lab(?:oratory|oratories|s)?|JAX|Charles\s+River|Envigo|"
    r"Harlan|Taconic|Janvier|Inotiv|Vital\s+River|SLAC|GemPharmatech|"
    r"Cyagen|CLEA)\b"
)

# --- Software --------------------------------------------------------------

# (display name, pattern). Patterns are deliberately specific.
_SOFTWARE: List[Tuple[str, Pattern[str]]] = [
    ("GraphPad Prism", re.compile(r"\bGraph\s?Pad(?:\s+Prism)?\b|\bPrism\s+(?:v(?:ersion)?\.?\s*)?\d", re.IGNORECASE)),
    ("ImageJ", re.compile(r"\bImage\s?J\b")),
    ("Fiji", re.compile(r"\bFiji\b|\bFIJI\b")),
    ("FlowJo", re.compile(r"\bFlowJo\b", re.IGNORECASE)),
    ("SPSS", re.compile(r"\bSPSS\b")),
    ("MATLAB", re.compile(r"\bMATLAB\b|\bMatlab\b")),
    ("CellProfiler", re.compile(r"\bCell\s?Profiler\b", re.IGNORECASE)),
    ("OriginPro", re.compile(r"\bOriginPro\b|\bOriginLab\b|\bOrigin\s+(?:Pro\s+)?(?:v(?:ersion)?\.?\s*)?(?:\d|20\d\d)")),
    ("SAS", re.compile(r"\bSAS\s+(?:software|Institute|v(?:ersion)?\.?\s*\d|\d)")),
    ("Stata", re.compile(r"\bStata\b|\bSTATA\b")),
    ("R", re.compile(r"\bR\s+(?:software|statistical|v(?:ersion)?\.?\s*\d|\(v(?:ersion)?\.?\s*\d|Core\s+Team|Foundation)")),
    ("Image Lab", re.compile(r"\bImage\s+Lab\b")),
    ("FACSDiva", re.compile(r"\bFACS\s?Diva\b", re.IGNORECASE)),
    ("CellQuest", re.compile(r"\bCell\s?Quest\b", re.IGNORECASE)),
    ("ModFit", re.compile(r"\bModFit\b", re.IGNORECASE)),
    ("Cytoscape", re.compile(r"\bCytoscape\b", re.IGNORECASE)),
    ("PyMOL", re.compile(r"\bPyMOL\b", re.IGNORECASE)),
    ("AutoDock", re.compile(r"\bAutoDock(?:\s+Vina)?\b", re.IGNORECASE)),
    ("GROMACS", re.compile(r"\bGROMACS\b", re.IGNORECASE)),
    ("SnapGene", re.compile(r"\bSnapGene\b", re.IGNORECASE)),
    ("BioRender", re.compile(r"\bBioRender\b", re.IGNORECASE)),
    ("CompuSyn", re.compile(r"\bCompuSyn\b", re.IGNORECASE)),
]

_FIX_ANTIBODY = (
    "Look the antibody up at https://www.antibodyregistry.org and add its "
    "identifier after the catalogue number, for example (RRID:AB_...)."
)
_FIX_CELL_LINE = (
    "Look the cell line up at https://www.cellosaurus.org and add its "
    "identifier, for example (RRID:CVCL_...)."
)
_FIX_ORGANISM = (
    "Look the strain up at https://rrid.site and add its identifier, "
    "for example (RRID:IMSR_JAX:...)."
)
_FIX_SOFTWARE = (
    "Search for the program at https://rrid.site; if it is registered, add "
    "its identifier with the version, for example (RRID:SCR_...)."
)


@register
class MissingRRID(Rule):
    id = "ML002"
    name = "missing-rrid"
    description = (
        "Flags antibodies, cell lines, organisms and software that are "
        "described without a Research Resource Identifier (RRID)."
    )

    def check(self, doc: Document) -> List[Finding]:
        findings: List[Finding] = []
        for sentence in doc.sentences:
            findings.extend(self._antibody(sentence))
            findings.extend(self._cell_line(sentence))
            findings.extend(self._organism(sentence))
        findings.extend(self._software(doc))
        return findings

    def _antibody(self, sentence: Sentence) -> List[Finding]:
        """Flag each antibody whose own description lacks an RRID.

        An antibody's description runs from its mention to the next antibody
        mention, so "anti-A (Abcam, ab1) and anti-B (Abcam, ab2, RRID:AB_2)"
        flags anti-A only.
        """
        text = sentence.text
        mentions = [
            m for m in _ANTIBODY.finditer(text) if not _ANTI_ADJECTIVE.match(m.group())
        ]
        if not mentions:
            return []
        findings = []
        for i, mention in enumerate(mentions):
            stop = mentions[i + 1].start() if i + 1 < len(mentions) else len(text)
            span = text[mention.start() : stop]
            if _RRID_ANTIBODY.search(span):
                continue
            if _VENDOR.search(span) or _CATALOG.search(span):
                findings.append(self._make("Antibody", mention, sentence, _FIX_ANTIBODY))
        if findings or _RRID_ANTIBODY.search(text):
            return findings
        # Supplier named before the antibody: "Abcam anti-X was used".
        if _VENDOR.search(text) or _CATALOG.search(text):
            return [self._make("Antibody", mentions[0], sentence, _FIX_ANTIBODY)]
        return []

    def _cell_line(self, sentence: Sentence) -> List[Finding]:
        text = sentence.text
        if _RRID_CELL_LINE.search(text):
            return []
        source = _CELL_SOURCE.search(text)
        if not source or not _CELL_WORD.search(text):
            return []
        return [self._make("Cell line", source, sentence, _FIX_CELL_LINE,
                           what="Cell line source ({match}) given")]

    def _organism(self, sentence: Sentence) -> List[Finding]:
        text = sentence.text
        if _RRID_ANY.search(text):
            return []
        strain = _STRAIN.search(text)
        if not strain or not _ANIMAL_SUPPLIER.search(text):
            return []
        return [self._make("Animal strain", strain, sentence, _FIX_ORGANISM,
                           what="Animal strain ({match}) and supplier given")]

    def _software(self, doc: Document) -> List[Finding]:
        """One finding per program, and only if no mention of it has an RRID."""
        findings: List[Finding] = []
        for display, pattern in _SOFTWARE:
            first = None
            identified = False
            for sentence in doc.sentences:
                m = pattern.search(sentence.text)
                if not m:
                    continue
                if _RRID_SOFTWARE.search(sentence.text):
                    identified = True
                    break
                if first is None:
                    first = (sentence, m)
            if first is None or identified:
                continue
            sentence, m = first
            findings.append(
                self.finding(
                    f"Software ({display}) named without an RRID.",
                    sentence=sentence.text,
                    start=sentence.start + m.start(),
                    end=sentence.start + m.end(),
                    suggestion=_FIX_SOFTWARE,
                )
            )
        return findings

    def _make(self, kind, match, sentence, fix, what=None) -> Finding:
        if what:
            message = what.format(match=match.group()) + " without an RRID."
        else:
            message = f"{kind} ({match.group()}) described without an RRID."
        return self.finding(
            message,
            sentence=sentence.text,
            start=sentence.start + match.start(),
            end=sentence.start + match.end(),
            suggestion=fix,
        )
