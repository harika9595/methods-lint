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
    assert names == {"HEp-2", "KB", "WISH", "Chang Liver", "Intestine 407"}
    assert sample_index["entries_scanned"] == 7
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
