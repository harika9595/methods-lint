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


# --- Cases found by labelling real papers (December 2026) -------------------


def applies(methods, front=""):
    from methods_lint.extract import looks_like_review

    full = front + "\n" + methods
    doc = Document(source="test", text=methods, sentences=split_sentences(methods),
                   full_text=full, is_review=looks_like_review(full, methods))
    return RigorStatements().applies(doc)


def test_registry_report_is_not_a_study_with_participants():
    methods = (
        "Incidence data were obtained from population-based cancer registries. "
        "All patients were followed through 2021."
    )
    assert lint(methods) == []


def test_followed_patients_still_count_without_a_registry():
    methods = "All patients were followed for two years after surgery."
    assert missing(lint(methods)) == [
        "ethical approval for the work with human participants or samples",
        "informed consent",
    ]


def test_recruited_patients_count_even_when_a_registry_is_mentioned():
    methods = (
        "Patients were recruited from the oncology clinic. "
        "Outcomes were compared with the national cancer registry."
    )
    assert "informed consent" in missing(lint(methods))


def test_predicting_toxicity_in_cell_lines_is_not_cell_culture():
    methods = (
        "CLC-Pred (Cell Line Cytotoxicity Predictor) 2.0 was used to assess the "
        "cytotoxic effect of the selected compounds in non-transformed and cancer "
        "cell lines."
    )
    assert lint(methods) == []


def test_other_peoples_animal_studies_are_not_the_authors_own():
    methods = (
        "Various cellular and animal studies reveal that GPA exhibits significant "
        "anti-inflammatory activity (Tamura et al. 2022; Wang et al. 2023)."
    )
    assert lint(methods) == []


def test_a_summary_table_is_not_evidence_of_cell_culture():
    row = "Mus musculus (ICR strain) Ehrlich ascitic tumor cells were implanted 100 mg/kg (Hsu et al. 1997) "
    methods = "Species Dose Route Duration References " + row * 10
    assert len(methods) > 700
    assert lint(methods) == []


def test_review_is_recognised_from_its_methods():
    ok, reason = applies(
        "A literature search was carried out in PubMed, Scopus and Web of Science "
        "for articles published up to 2025."
    )
    assert not ok and "review" in reason
    assert applies("Scopus and Embase were searched using the terms below.")[0] is False
    assert applies(ANIMAL)[0] is True
    assert applies("Targets were retrieved from GeneCards and PubChem.")[0] is True


def test_review_is_recognised_from_its_first_page():
    label = "Archives of Pharmacology https://doi.org/10.1000/x REVIEW Unveiling the landscape of GPA"
    assert applies(ANIMAL, front=label)[0] is False
    abstract = "Abstract The aim of this review is to summarize the available information."
    assert applies(ANIMAL, front=abstract)[0] is False
    research = (
        "RESEARCH ARTICLE Effects of GPA in rats. Edited by A. Reviewed by B. "
        "Abstract We studied GPA. Peer review information is available online."
    )
    assert applies(ANIMAL, front=research)[0] is True
    # Only the top of the paper counts: a late mention of a review does not.
    late = "x " * 2000 + "as discussed in a recent systematic review"
    assert applies(ANIMAL, front=late)[0] is True


def test_randomisation_of_embryos_counts():
    methods = (
        "Adult zebrafish were housed in 3.5 L tanks. Animal experiments were "
        "approved by the ethics committee. A random number generator was used to "
        "assign the order in which the rows of embryos were plated."
    )
    assert "how animals were allocated to groups (randomisation)" not in missing(lint(methods))


def test_a_paper_that_says_no_animals_were_used_is_not_an_animal_study():
    assert lint("No animals were used.") == []
    # the statement can sit anywhere in the paper
    assert lint("Animal experiments followed the protocol.",
                rest="No animals were used in this work.") == []


def test_no_animals_were_excluded_is_still_an_animal_study():
    text = ANIMAL + " No animals were excluded from the analysis."
    assert "blinding" in missing(lint(text))


@pytest.mark.parametrize(
    "text",
    [
        "The model was developed using the DrugCombDB database, which includes cancer "
        "drug combinations tested on various cancer cell lines (Liu et al., 2020).",
        "We downloaded gene expression profiles of cell lines from the Cancer Cell Line "
        "Encyclopedia database (CCLE).",
    ],
)
def test_data_about_cell_lines_is_not_cell_culture(text):
    assert lint(text) == []


def test_sex_is_not_asked_of_embryos_and_larvae():
    text = "Zebrafish were injected at the one-cell stage and embryos were imaged at 3 dpf."
    reported = missing(lint(text))
    assert "the sex of the animals" not in reported
    assert "how the sample size was decided" in reported


def test_sex_is_still_asked_when_mammals_are_described():
    text = "Mice were injected with the compound. Embryos were collected at day 12."
    assert "the sex of the animals" in missing(lint(text))
