"""ML002: research resources described without an RRID.

Four kinds of resource are checked: antibodies, cell lines, organisms and
software and databases. To keep false positives low, a resource is only flagged when the
sentence carries a clear cue that a specific, identifiable resource is being
described (a supplier, a catalogue number, a repository, a named program).
"""

from __future__ import annotations

import re
from typing import List, Pattern, Tuple

from ..model import Document, Finding, Sentence
from .base import Rule, prose_sentences, register

# --- RRIDs already present -------------------------------------------------

_RRID_ANY = re.compile(r"\bRRID\s*:\s*[A-Za-z]+[_:]?\s*\w+", re.IGNORECASE)
_RRID_ANTIBODY = re.compile(r"\bRRID\s*:\s*AB_\d+", re.IGNORECASE)
_RRID_CELL_LINE = re.compile(r"\bRRID\s*:\s*CVCL_\w+", re.IGNORECASE)
_RRID_SOFTWARE = re.compile(r"\bRRID\s*:\s*SCR_\d+", re.IGNORECASE)
# A Cellosaurus accession identifies a cell line even without the "RRID:" prefix.
_CELLOSAURUS_ACCESSION = re.compile(r"\bCVCL_[A-Z0-9]{4}\b")

# --- Antibodies ------------------------------------------------------------

_ANTIBODY = re.compile(
    r"\banti-[^\s,;:()\[\]]+|\bantibod(?:y|ies)\b|\bmAbs?\b"
    r"|\banti(?!bod)[a-z]{4,}",  # "antibeclin", "antiglial": checked further below
    re.IGNORECASE,
)
_ANTIBODY_WORD = re.compile(r"^(?:antibod(?:y|ies)|mAbs?)$", re.IGNORECASE)
# When only the word "antibody" appears, the sentence must be describing or
# sourcing antibodies: "the following antibodies: ...", "antibodies to X were
# purchased from ...". "Unbound antibodies were washed off" does not count.
_ANTIBODY_DESCRIBED = re.compile(
    r"\bfollowing\s+(?:\w+\s+){0,2}antibod(?:y|ies)\b"
    r"|\b(?:primary|secondary|monoclonal|polyclonal)\s+antibod(?:y|ies)\b"
    r"|\bmAbs?\b"
    r"|\bantibod(?:y|ies)\s+(?:to|against|for|specific\s+(?:to|for)|targeting)\b"
    r"|\bantibod(?:y|ies)\s*(?::|\(|includ\w+|used\s+(?:were|was|in|for)\b|"
    r"(?:were|was)\s+as\s+follows)"
    r"|\bantibod(?:y|ies)\b[^.;]{0,80}?\b(?:were|was)\s+(?:all\s+)?"
    r"(?:purchased|obtained|bought|acquired|supplied|sourced|from)\b",
    re.IGNORECASE,
)
_HOST_BEFORE = re.compile(
    r"\b(?:rabbit|mouse|goat|rat|donkey|sheep|chicken|hamster|guinea\s+pig|"
    r"monoclonal|polyclonal)\s+$",
    re.IGNORECASE,
)
# "anti-inflammatory", "anti-cancer" and the like describe effects, not reagents.
_ANTI_ADJECTIVE = re.compile(
    r"^anti-\S*(?:ory|ive|otic|genic|bial|erial|oxidants?|cancer|tumou?r|"
    r"tumou?ral|fade|viral|fungal|static|mitotic|diabetic|malarial|"
    r"parasitic|neoplastic|coagulants?|biotics?|sense|"
    r"\w*(?:tion|sion|osis|esis|ity|ing|ence|ance|ment|ism|oma)|"
    r"infectives?|bacteria|biofilms?|fouling|ag(?:e)?ing|obesity|"
    r"hypertensives?|depressants?|convulsants?|arthritic|allergic|"
    r"thrombotic|fibrotic|osteoporotic|resorptive|adhesive|corrosive)$",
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
# "ANSI/ATCC ASN-0002-2011" is a standard, not a supplier of cells.
_STANDARD_NAME = re.compile(r"\bANSI/ATCC\b|\bATCC\s+ASN-\d", re.IGNORECASE)
# Bacteria and fungi from a collection are strains, not cell lines.
_MICROBE = re.compile(
    r"\b(?:Staphylococcus|Streptococcus|Enterococcus|Escherichia|Pseudomonas|"
    r"Klebsiella|Salmonella|Bacillus|Listeria|Acinetobacter|Mycobacterium|"
    r"Candida|Aspergillus|Saccharomyces|Cryptococcus|Helicobacter|"
    r"[ESPKBCA]\.\s?(?:coli|aureus|aeruginosa|pneumoniae|subtilis|albicans|"
    r"epidermidis|faecalis|typhimurium|cerevisiae|niger))\b"
)
_CELL_LINE_PHRASE = re.compile(r"\bcell\s+lines?\b", re.IGNORECASE)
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
    # "ImageJ Fiji" and "Fiji (ImageJ)" are one program: reported once, as Fiji.
    ("ImageJ", re.compile(r"(?<!Fiji )(?<!Fiji/)(?<!Fiji \()\bImage\s?J\b(?!\W{0,3}Fiji\b)")),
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
    ("Image-Pro Plus", re.compile(r"\bImage[- ]?Pro(?:\s+Plus|\s+Premier)?\b")),
    ("FACSDiva", re.compile(r"\bFACS\s?Diva\b", re.IGNORECASE)),
    ("CellQuest", re.compile(r"\bCell\s?Quest\b", re.IGNORECASE)),
    ("ModFit", re.compile(r"\bModFit\b", re.IGNORECASE)),
    ("Cytoscape", re.compile(r"\bCytoscape\b", re.IGNORECASE)),
    ("PyMOL", re.compile(r"\bPyMOL\b", re.IGNORECASE)),
    ("AutoDock", re.compile(r"\bAutoDock(?:\s+Vina)?\b", re.IGNORECASE)),
    ("GROMACS", re.compile(r"\bGROMACS\b", re.IGNORECASE)),
    ("SnapGene", re.compile(r"\bSnapGene\b", re.IGNORECASE)),
    ("BioRender", re.compile(r"\bBioRender\b", re.IGNORECASE)),
    ("NIS-Elements", re.compile(r"\bNIS[- ]Elements\b", re.IGNORECASE)),
    ("CompuSyn", re.compile(r"\bCompuSyn\b", re.IGNORECASE)),
    ("Discovery Studio", re.compile(r"\bDiscovery\s+Studio\b", re.IGNORECASE)),
    ("RDKit", re.compile(r"\bRDKit\b", re.IGNORECASE)),
    ("Biopython", re.compile(r"\bBiopython\b", re.IGNORECASE)),
    ("Meta-DiSc", re.compile(r"\bMeta[- ]DiSc\b", re.IGNORECASE)),
    ("PyBioMed", re.compile(r"\bPyBioMed\b")),
    ("ZEN", re.compile(r"\b(?i:zeiss)\s+(?i:zen)\b|\bZEN\s+(?:software|blue|black|lite|pro|\d)")),
    ("PyRx", re.compile(r"\bPyRx\b")),
    ("Schrödinger", re.compile(r"\bSchr(?:ö|o\u0308|[€¨]?o)dinger\b")),
    ("UCSF Chimera", re.compile(r"\bUCSF\s+(?i:Chimera(?:X)?)\b|\bChimeraX\b")),
    ("VMD", re.compile(r"\bVMD\b")),
    ("AMBER", re.compile(r"\bAMBER\s*(?:\d{1,2}\b(?!\s*force)|software|package|suite|tools?\b)|\bAmberTools\b")),
    ("Open Babel", re.compile(r"\bOpen\s?Babel\b", re.IGNORECASE)),
    ("ChemDraw", re.compile(r"\bChemDraw\b", re.IGNORECASE)),
    ("LigPlot", re.compile(r"\bLigPlot\+?", re.IGNORECASE)),
    ("Bioconductor", re.compile(r"\bBioconductor\b")),
    ("clusterProfiler", re.compile(r"\bcluster\s?Profiler?\b", re.IGNORECASE)),
    ("ggplot2", re.compile(r"\bggplot2\b")),
    ("limma", re.compile(r"\b[Ll]imma\b")),
    ("survminer", re.compile(r"\bsurvminer\b")),
    ("DESeq2", re.compile(r"\bDESeq2\b")),
    ("edgeR", re.compile(r"\bedgeR\b")),
    ("sva", re.compile(r"[\u201c\"']?\b[Ss]va\b[\u201d\"']?\s+(?:R\s+)?package\b|\bsva\s+\(v")),
    ("ESPript", re.compile(r"\bESPript\b")),
    ("Spectronaut", re.compile(r"\bSpectronaut\b")),
    ("SoftWoRx", re.compile(r"\bSoftWoRx\b", re.IGNORECASE)),
    ("Adobe Illustrator", re.compile(r"\bAdobe\s+Illustrator\b|\bIllustrator\s+(?:CC|CS\d?|\d)")),
    ("CorelDRAW", re.compile(r"\bCorelDRAW\b", re.IGNORECASE)),
    ("Seurat", re.compile(r"\bSeurat\s+(?:package|R\b|v(?:ersion)?|\(|object)|\bthe\s+Seurat\b")),
]

# Databases and web tools. Common words (STRING, DAVID) need context.
_DATABASES: List[Tuple[str, Pattern[str]]] = [
    ("STRING", re.compile(r"\bSTRING\s*(?:database|db\b|v(?:ersion)?\.?\s*\d|\d|\(|platform|tool|online|server|web|network\s+(?:was|were|database))|\bString\s+(?:database|db\b|v(?:ersion)?\.?\s*\d)")),
    ("DAVID", re.compile(r"\bDAVID\s*(?:database|tool|bioinformatics|v(?:ersion)?\.?\s*\d|\d|\(|online|functional|platform|server|web|knowledge)")),
    ("STITCH", re.compile(r"\bSTITCH\s*(?:database|db\b|v(?:ersion)?\.?\s*\d|\d|\(|platform|tool|server)")),
    ("GeneCards", re.compile(r"\bGeneCards\b")),
    ("SwissTargetPrediction", re.compile(r"\bSwiss[- ]?Target[- ]?Prediction\b", re.IGNORECASE)),
    ("SwissADME", re.compile(r"\bSwiss[- ]?ADME\b", re.IGNORECASE)),
    ("SwissDock", re.compile(r"\bSwissDock\b")),
    ("KEGG", re.compile(r"\bKEGG\b|\bKyoto\s+Encyclopedia\s+of\s+Genes\s+and\s+Genomes\b")),
    ("UniProt", re.compile(r"\bUniProt(?:KB)?\b(?!\s*(?::|IDs?\b|accession|AC\b|entry|entries))")),
    ("PubChem", re.compile(r"\bPubChem\b(?!\s*(?i:CIDs?\b|SIDs?\b|AIDs?\b|IDs?\b|fingerprints?\b|compound\s+(?:ID|identifier)|substructure))")),
    ("DrugBank", re.compile(r"\bDrugBank\b")),
    ("ChEMBL", re.compile(r"\bChEMBL\b")),
    ("BindingDB", re.compile(r"\bBindingDB\b")),
    ("Protein Data Bank", re.compile(
        r"\bProtein\s+Data\s+Bank\b|\bRCSB(?:\s+PDB)?\b"
        r"|\bthe\s+PDB\b(?!\s+(?:IDs?|codes?|files?|format|entry|entries|structures?)\b)")),
    ("Gene Ontology", re.compile(r"\bGene\s+Ontology\b", re.IGNORECASE)),
    ("The Cancer Genome Atlas", re.compile(r"\bThe\s+Cancer\s+Genome\s+Atlas\b|\bTCGA\b")),
    ("ADMETlab", re.compile(r"\bADMET?\s?[Ll]ab(?![a-z])")),
    ("cBioPortal", re.compile(r"\bcBioPortal\b")),
    ("GEPIA", re.compile(r"\bGEPIA\d?\b")),
    ("UALCAN", re.compile(r"\bUALCAN\b")),
    ("Kaplan-Meier Plotter", re.compile(r"\bKaplan[- ]Meier\s+[Pp]lotter\b|\bKM\s+[Pp]lotter\b")),
    ("Human Protein Atlas", re.compile(r"\bHuman\s+Protein\s+Atlas\b")),
    ("Gene Expression Omnibus", re.compile(r"\bGene\s+Expression\s+Omnibus\b")),
    ("DisGeNET", re.compile(r"\bDisGeNET\b")),
    ("OMIM", re.compile(r"\bOMIM\b|\bOnline\s+Mendelian\s+Inheritance\s+in\s+Man\b")),
    ("Therapeutic Target Database", re.compile(r"\bTherapeutic\s+Target\s+Database\b")),
    ("TCMSP", re.compile(r"\bTCMSP\b")),
    ("PharmMapper", re.compile(r"\bPharmMapper\b")),
    ("Metascape", re.compile(r"\bMetascape\b")),
    ("Enrichr", re.compile(r"\bEnrichr\b")),
    ("ShinyGO", re.compile(r"\bShinyGO\b")),
    ("pkCSM", re.compile(r"\bpkCSM\b")),
    ("ProTox", re.compile(r"\bProTox(?:-(?:II|3\.0|\d))?\b")),
    ("Venny", re.compile(r"\bVenny\b")),
    ("CB-Dock", re.compile(r"\bCB-Dock\d?\b")),
    ("admetSAR", re.compile(r"\badmetSAR\b", re.IGNORECASE)),
    ("DrugCentral", re.compile(r"\bDrugCentral\b")),
    ("MSigDB", re.compile(r"\bMSigDB\b|\bMolecular\s+Signatures\s+Database\b", re.IGNORECASE)),
]

# In a review, a summary table names the tools other people used. Its cells
# arrive as fragments with no verb: "PubChem, GeneCards, STRING, GO, KEGG".
_SENTENCE_LIKE = re.compile(
    r"\b(?:was|were|is|are|been|we|using|used?|uses|utili[sz]e[sd]?|performed|conducted|"
    r"extracted|accessed|"
    r"analy[sz]ed|obtained|retrieved|downloaded|employed|generated|constructed|"
    r"identified|searched|carried|applied|visuali[sz]ed|predicted|collected|"
    r"screened|imported|calculated|drawn|prepared|assessed|evaluated)\b"
)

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
    "Search for it at https://rrid.site; if it is registered, add its "
    "identifier with the version used, for example (RRID:SCR_...)."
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
        sentences = prose_sentences(doc)
        findings: List[Finding] = []
        for sentence in sentences:
            findings.extend(self._antibody(sentence))
            findings.extend(self._cell_line(sentence))
            findings.extend(self._organism(sentence))
        if doc.is_review:
            sentences = [s for s in sentences if _SENTENCE_LIKE.search(s.text)]
        findings.extend(self._named(sentences, "Software", _SOFTWARE))
        findings.extend(self._named(sentences, "Database or web tool", _DATABASES))
        return findings

    def _antibody(self, sentence: Sentence) -> List[Finding]:
        """One finding per sentence, naming every antibody that lacks an RRID.

        The sentence must carry a supplier or a catalogue number, which shows
        that specific products are being described. An antibody's description
        runs from its name to the next antibody's name, so "anti-A (Abcam,
        ab1) and anti-B (Abcam, ab2, RRID:AB_2)" reports anti-A only.
        """
        text = sentence.text
        if not (_VENDOR.search(text) or _CATALOG.search(text)):
            return []
        mentions = [m for m in _ANTIBODY.finditer(text) if _is_antibody(m, text)]
        if not mentions:
            return []
        named = [m for m in mentions if not _ANTIBODY_WORD.match(m.group())]
        if not named:
            # Only the word "antibody": "primary antibodies for X (Abcam), Y (CST)".
            if _RRID_ANTIBODY.search(text) or not _ANTIBODY_DESCRIBED.search(text):
                return []
            return [self._make("Antibody", mentions[0], sentence, _FIX_ANTIBODY,
                               what="Antibodies listed")]
        missing = []
        for i, mention in enumerate(named):
            stop = named[i + 1].start() if i + 1 < len(named) else len(text)
            if not _RRID_ANTIBODY.search(text[mention.start() : stop]):
                missing.append(mention)
        if not missing:
            return []
        if len(missing) == 1:
            return [self._make("Antibody", missing[0], sentence, _FIX_ANTIBODY)]
        names = ", ".join(m.group() for m in missing)
        return [
            self.finding(
                f"Antibodies ({names}) described without an RRID.",
                sentence=text,
                start=sentence.start + missing[0].start(),
                end=sentence.start + missing[0].end(),
                suggestion=_FIX_ANTIBODY,
            )
        ]

    def _cell_line(self, sentence: Sentence) -> List[Finding]:
        text = sentence.text
        if _RRID_CELL_LINE.search(text) or _CELLOSAURUS_ACCESSION.search(text):
            return []
        source = _CELL_SOURCE.search(_STANDARD_NAME.sub(" ", text))
        if not source or not _CELL_WORD.search(text):
            return []
        source = _CELL_SOURCE.search(text, source.start()) or source
        if _MICROBE.search(text) and not _CELL_LINE_PHRASE.search(text):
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

    def _named(self, sentences: List[Sentence], kind: str, catalogue) -> List[Finding]:
        """One finding per program or database, and only if none of its
        mentions in the document carries an RRID."""
        findings: List[Finding] = []
        for display, pattern in catalogue:
            first = None
            identified = False
            for sentence in sentences:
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
                    f"{kind} ({display}) named without an RRID.",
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


def _is_antibody(match, text: str) -> bool:
    """Tell an antibody name from an adjective such as "anti-inflammatory"."""
    word = match.group()
    if _ANTIBODY_WORD.match(word):
        return True
    if word[4:5] == "-":
        return not _ANTI_ADJECTIVE.match(word)
    # No hyphen ("antibeclin 1", "antiglial ..."): most such words are
    # adjectives, so ask for a host species before or a catalogue number after.
    if _ANTI_ADJECTIVE.match("anti-" + word[4:]):
        return False
    return bool(
        _HOST_BEFORE.search(text[: match.start()])
        or _CATALOG.search(text[match.end() : match.end() + 40])
    )
