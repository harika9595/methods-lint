import pytest

from methods_lint import data
from methods_lint.extract import split_sentences
from methods_lint.model import Document
from methods_lint.rules.cell_lines import ProblematicCellLine


def lint(text, index):
    doc = Document(source="test", text=text, sentences=split_sentences(text))
    return ProblematicCellLine(index=index).check(doc)


def test_index_holds_only_problematic_lines(sample_index):
    names = {line["name"] for line in sample_index["lines"]}
    assert names == {"HEp-2", "KB", "WISH", "Chang Liver", "Intestine 407", "SCLC-24H", "TESTLINE-9", "Hep-G2"}
    assert sample_index["entries_scanned"] == 10
    assert sample_index["source_version"] == "0.test"
    assert "Contaminated" in sample_index["lines"][0]["problem"]


def test_normalize():
    assert data.normalize("HEp-2") == data.normalize("Hep 2") == "hep2"


@pytest.mark.parametrize(
    "text, expected",
    [
        ("HEp-2 cells were cultured in RPMI.", "HEp-2"),
        ("Hep2 cells were cultured in RPMI.", "HEp-2"),
        ("The KB cell line was obtained from ATCC.", "KB"),
        ("WISH cells were seeded at 5000 per well.", "WISH"),
        ("Chang liver cells were treated for 24 h.", "Chang Liver"),
        ("Bacterial invasion was measured in Int-407 monolayers.", "Intestine 407"),
        ("We used the human line INT 407 for adhesion assays.", "Intestine 407"),
        ("SCLC-24H cells were grown in RPMI.", "SCLC-24H"),
        ("H2 cells were used as a control.", "TESTLINE-9"),
    ],
)
def test_flags_problematic_lines(sample_index, text, expected):
    findings = lint(text, sample_index)
    assert len(findings) == 1
    finding = findings[0]
    assert finding.rule_id == "ML001"
    assert expected in finding.message
    assert finding.sentence == text
    assert text[finding.start : finding.end] in finding.message


@pytest.mark.parametrize(
    "text",
    [
        "HeLa and MCF-7 cells were cultured in DMEM.",       # not problematic
        "Images were saved as files of about 500 KB each.",  # unit, no cell context
        "We wish to thank the cells facility.",              # lower-case verb
        "Data were analysed as described by Chang et al.",   # author name
        "The sample was diluted 1:407 in buffer.",           # bare number
        "Rat BMSCs were initially cultured in 24-well cell plates for 24 h.",   # time, not "24H"
        "Cells were incubated for 24 H before lysis.",                          # time in capitals
        "It has the capacity to be an excellent drug for RAW264.7 cells.",      # words, not "BEAN"
        "Be an early adopter of authenticated cells.",                          # sentence-initial words
        "Cells were treated with H2 O2 and then washed; H2 gas was not used.",  # chemistry, not line "H2"
    ],
)
def test_ignores_non_matches(sample_index, text):
    assert lint(text, sample_index) == []


def test_each_line_reported_once(sample_index):
    text = "HEp-2 cells were cultured. HEp-2 cells were then lysed."
    assert len(lint(text, sample_index)) == 1


def test_rule_unavailable_without_data(tmp_path, monkeypatch):
    monkeypatch.setenv("METHODS_LINT_DATA", str(tmp_path / "empty"))
    rule = ProblematicCellLine()
    ok, reason = rule.available()
    assert not ok
    assert "update-data" in reason


def test_severity_depends_on_the_kind_of_problem(sample_index):
    contaminated = lint("HEp-2 cells were cultured in RPMI.", sample_index)[0]
    misclassified = lint("HepG2 cells were cultured in DMEM.", sample_index)[0]
    assert contaminated.severity == "warning"
    assert misclassified.severity == "info"


def test_cell_line_in_a_flattened_table_is_not_reported(sample_index):
    row = "Capsaicin Chili peppers Anti-lipogenic in HepG2 cells Activation of AMPK (144) "
    table = "Compounds Source Effects Mechanism References " + row * 12
    assert len(table) > 700
    assert lint(table, sample_index) == []
    assert len(lint("HepG2 cells were cultured in DMEM.", sample_index)) == 1


@pytest.mark.parametrize(
    "text",
    [
        # a surname before "et al.", even with "cells" close by
        "Following the procedure reported in Delle Chang et al.62 cells were harvested and washed.",
        "Groups differed in effector cells, functional Chang et al. 10.3389/fimmu annotations.",
        # a short name inside the name of an instrument
        "After washing, the cells were imaged on an EVOS KB Cell Imaging System (Thermo).",
    ],
)
def test_surnames_and_instrument_names_are_not_cell_lines(sample_index, text):
    assert lint(text, sample_index) == []


def test_short_name_next_to_cells_is_still_flagged(sample_index):
    assert len(lint("KB cells were imaged on a confocal microscope.", sample_index)) == 1


def test_rule_declines_review_articles(sample_index):
    text = "Poncirin exerts antiproliferative effects on KB cells [74]."
    doc = Document(source="t", text=text, sentences=split_sentences(text), is_review=True)
    ok, reason = ProblematicCellLine(index=sample_index).applies(doc)
    assert not ok and "review" in reason
