import pytest

from methods_lint.extract import split_sentences
from methods_lint.model import Document
from methods_lint.rules.rigor import RigorStatements


def lint(methods, rest=""):
    """``methods`` is the methods section; ``rest`` is text elsewhere in the paper."""
    doc = Document(
        source="test",
        text=methods,
        sentences=split_sentences(methods),
        full_text=methods + "\n" + rest,
    )
    return RigorStatements().check(doc)


def missing(findings):
    return sorted(f.message.split("does not mention ")[1].rstrip(".") for f in findings)


ANIMAL = "Twenty female rats were obtained from the Laboratory Animal Center."
CELLS = "RAW264.7 cells were cultured in DMEM with 10% FBS."


def test_animal_study_with_nothing_reported():
    findings = lint("Twenty rats were obtained from the Laboratory Animal Center.")
    assert missing(findings) == [
        "blinding",
        "ethical approval for the animal work",
        "how animals were allocated to groups (randomisation)",
        "how the sample size was decided",
        "the sex of the animals",
    ]
    assert all(f.rule_id == "ML003" for f in findings)
    assert all("rats were obtained" in f.sentence for f in findings)


def test_animal_study_fully_reported():
    text = (
        ANIMAL + " The rats were randomly divided into four groups. "
        "Outcome assessors were blinded to group allocation. "
        "The sample size was based on a power calculation. "
        "All procedures were approved by the Institutional Animal Care and Use Committee."
    )
    assert lint(text) == []


def test_statement_elsewhere_in_the_paper_counts():
    findings = lint(ANIMAL, rest="Ethics statement. The study was approved by the IACUC (No. 2023-17).")
    assert "ethical approval for the animal work" not in missing(findings)


def test_negative_statements_count_as_reported():
    text = ANIMAL + " Animals were not randomised and investigators were not blinded."
    reported = missing(lint(text))
    assert "blinding" not in reported
    assert "how animals were allocated to groups (randomisation)" not in reported


def test_random_fields_of_view_is_not_randomisation():
    text = ANIMAL + " Five random fields were imaged and cells were randomly selected for counting."
    assert "how animals were allocated to groups (randomisation)" in missing(lint(text))


def test_cell_culture_items():
    assert missing(lint(CELLS)) == ["cell line authentication", "mycoplasma testing"]
    ok = CELLS + " Cell lines were authenticated by STR profiling and tested for mycoplasma."
    assert lint(ok) == []


def test_human_study_items():
    text = "Patients were recruited from the oncology clinic between 2020 and 2022."
    assert missing(lint(text)) == [
        "ethical approval for the work with human participants or samples",
        "informed consent",
    ]
    ok = text + " The study was approved by the institutional review board and all gave written consent."
    assert lint(ok) == []


@pytest.mark.parametrize(
    "text",
    [
        # computational work: no animals, people or cultures
        "Targets were retrieved from GeneCards. Docking was performed with AutoDock Vina.",
        # animal words that are not animal experiments
        "Membranes were incubated with goat anti-rabbit IgG and mouse monoclonal anti-actin.",
        "Rat tail collagen was used to coat the plates.",
        "Genes associated with breast cancer patients were collected from DisGeNET.",
        # background statements about animals, not experiments
        "Female zebrafish can be mated weekly and produce 100-200 progeny per clutch.",
        # chemistry
        "The nanoparticles were synthesised by a hydrothermal method and washed with ethanol.",
    ],
)
def test_no_study_no_findings(text):
    assert lint(text) == [], [f.message for f in lint(text)]


def test_falls_back_to_checked_text_without_full_text():
    doc = Document(source="t", text=ANIMAL, sentences=split_sentences(ANIMAL))
    assert len(RigorStatements().check(doc)) == 4  # sex is reported ("female")


def test_old_style_animal_sentence_is_recognised():
    findings = lint("Male Wistar rats were starved for 24 h, killed by decapitation.")
    assert "blinding" in missing(findings)
    assert "the sex of the animals" not in missing(findings)


def test_rule_declines_documents_without_a_methods_section():
    doc = Document(source="t", text=ANIMAL, sentences=split_sentences(ANIMAL), methods_found=False)
    ok, reason = RigorStatements().applies(doc)
    assert not ok and "no methods section" in reason
