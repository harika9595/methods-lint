import pytest

from methods_lint.extract import split_sentences
from methods_lint.model import Document
from methods_lint.rules.rrid import MissingRRID


def lint(text):
    doc = Document(source="test", text=text, sentences=split_sentences(text))
    return MissingRRID().check(doc)


@pytest.mark.parametrize(
    "text, expected",
    [
        # antibodies: a named antibody plus a supplier or catalogue number
        ("Membranes were probed with anti-β-actin (Abcam, ab8227).", "Antibody"),
        ("Primary antibodies against Bax (Cell Signaling Technology, #2772) were used.", "Antibody"),
        ("Sections were stained with anti-Ki67 antibody (cat. no. 9129).", "Antibody"),
        ("HRP-conjugated anti-rabbit IgG was purchased from Santa Cruz.", "Antibody"),
        # cell lines: a repository named in the same sentence
        ("MCF-7 cells were obtained from ATCC.", "Cell line"),
        ("4T1 cells were procured from the National Centre for Cell Science, Pune.", "Cell line"),
        # animals: strain plus supplier
        ("Female BALB/c mice were purchased from Charles River.", "Animal strain"),
        # software
        ("Data were analysed with GraphPad Prism 9.", "GraphPad Prism"),
        ("Band intensity was quantified in ImageJ.", "ImageJ"),
        ("Statistics were computed in R version 4.3.1.", "(R)"),
        ("Flow data were analysed using FlowJo v10.", "FlowJo"),
        ("Images were processed using ImagePro Plus (Media Cybernetics).", "Image-Pro Plus"),
    ],
)
def test_flags_missing_rrid(text, expected):
    findings = lint(text)
    assert len(findings) == 1, [f.message for f in findings]
    finding = findings[0]
    assert finding.rule_id == "ML002"
    assert expected in finding.message
    assert finding.sentence == text
    assert 0 <= finding.start < finding.end <= len(text)


@pytest.mark.parametrize(
    "text",
    [
        # RRID present
        "Membranes were probed with anti-β-actin (Abcam, ab8227, RRID:AB_0000000).",
        "MCF-7 cells (RRID:CVCL_0031) were obtained from ATCC.",
        "Female BALB/c mice (RRID:IMSR_CRL:000) were purchased from Charles River.",
        "Data were analysed with GraphPad Prism 9 (RRID:SCR_002798).",
        # effects, not reagents
        "The compound showed anti-inflammatory and anti-cancer activity (Sigma).",
        "Slides were mounted in anti-fade medium (Invitrogen, cat. no. P36930).",
        "A dental implant for Anti-Infection and enhanced osteoimmunomodulation (Merck).",
        "The hydrogel showed anti-adhesion and anti-aging effects (Sigma, cat. no. 12345).",
        # generic mentions with nothing identifiable
        "Secondary antibodies were incubated for 1 h at room temperature.",
        "Cells were seeded at 5000 cells per well in 96-well plates.",
        "Mice were housed under a 12 h light/dark cycle.",
        "DMEM was purchased from Sigma (cat. no. D5796).",
        # look-alikes
        "The R group was varied across the series.",
        "The origin of the signal was unclear.",
        "Prism-shaped crystals were obtained.",
    ],
)
def test_ignores(text):
    assert lint(text) == [], [f.message for f in lint(text)]


def test_software_reported_once_and_cleared_by_any_rrid_mention():
    repeated = "Images were processed in ImageJ. Counts were also made in ImageJ."
    assert len(lint(repeated)) == 1

    identified_later = (
        "Images were processed in ImageJ. "
        "ImageJ (RRID:SCR_003070) was also used for counting."
    )
    assert lint(identified_later) == []


def test_one_sentence_can_hold_several_kinds():
    text = (
        "HeLa cells from ATCC were stained with anti-tubulin (Abcam, ab6046) "
        "and analysed in FlowJo."
    )
    kinds = sorted(f.message.split(" (")[0] for f in lint(text))
    assert kinds == ["Antibody", "Cell line source", "Software"]


def test_each_antibody_is_judged_on_its_own_description():
    text = (
        "Membranes were incubated with anti-Bax (Cell Signaling Technology, #2772) "
        "and anti-β-actin (Abcam, ab8227, RRID:AB_0000000) antibodies."
    )
    findings = lint(text)
    assert [f.message for f in findings] == ["Antibody (anti-Bax) described without an RRID."]

    both = "We used anti-Bax (Abcam, ab32503) and anti-Bcl-2 (Abcam, ab182858)."
    assert len(lint(both)) == 2


def test_supplier_before_antibody_is_still_flagged():
    assert len(lint("The Abcam anti-GAPDH reagent was diluted 1:1000.")) == 1


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Targets were retrieved from GeneCards and SwissTargetPrediction.", ["GeneCards", "SwissTargetPrediction"]),
        ("The PPI network was built in the STRING database (v11.5).", ["STRING"]),
        ("Enrichment was performed with DAVID (v6.8) using KEGG pathways.", ["DAVID", "KEGG"]),
        ("The PPI network was obtained from the String database V11.5 (https://string-db.org/).", ["STRING"]),
        ("Docking was run in PyRx and poses were viewed in Discovery Studio.", ["Discovery Studio", "PyRx"]),
        ("Structures were downloaded from the Protein Data Bank and PubChem.", ["Protein Data Bank", "PubChem"]),
        ("Ligands were prepared with the LigPrep module of Schr€odinger (Release 2020-4).", ["Schrödinger"]),
    ],
)
def test_flags_bioinformatics_tools_and_databases(text, expected):
    names = sorted(f.message.split("(")[1].split(")")[0] for f in lint(text))
    assert names == sorted(expected)


@pytest.mark.parametrize(
    "text",
    [
        "A string of amino acids was aligned.",
        "The method of David et al. was followed.",
        "Samples were stored in amber vials.",
        "The STRING database (RRID:SCR_000000) was queried.",
        "The proteins include POLK (UniProt: A0A0G2K4L7) and TACR2 (UniProt ID P21452).",
    ],
)
def test_database_lookalikes_are_ignored(text):
    assert lint(text) == [], [f.message for f in lint(text)]


def test_antibody_word_in_a_subheading_is_not_flagged():
    text = (
        "Cell culture reagents and antibodies\n"
        "Human breast cancer cell line MCF-7 was cultured in DMEM (Invitrogen Corporation)."
    )
    assert lint(text) == []
