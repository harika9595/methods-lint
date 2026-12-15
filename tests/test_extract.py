from methods_lint.extract import (
    find_methods,
    load_document,
    _spacing_ok,
    reflow,
    split_sentences,
    strip_references,
)

MANUSCRIPT = """Title of the paper

Abstract
We studied things.

1. Introduction
Background text mentioning HEp-2 cells that must not be linted.

2. Materials and Methods
2.1 Cell culture
KB cells were grown in DMEM. Cells were counted (Fig. 2) every day.

3. Results
The results were good.

References
1. Someone et al. 2020.
"""


def test_find_methods_returns_only_the_methods_section():
    body, heading = find_methods(MANUSCRIPT)
    assert heading == "2. Materials and Methods"
    assert "KB cells were grown" in body
    assert "Background text" not in body
    assert "The results were good" not in body


def test_find_methods_without_heading_returns_everything():
    text = "KB cells were grown in DMEM."
    body, heading = find_methods(text)
    assert body == text
    assert heading is None


def test_methods_heading_variants():
    for heading in ["Methods", "METHODS", "Experimental Section", "STAR Methods",
                    "Patients and Methods", "Materials & Methods:"]:
        body, found = find_methods(f"Intro\n{heading}\nBody text.\nResults\nR.")
        assert found == heading, heading
        assert body == "Body text."


def test_split_sentences_keeps_offsets_and_abbreviations():
    text = "KB cells were grown in DMEM. Cells were counted (Fig. 2) every day."
    sentences = split_sentences(text)
    assert [s.text for s in sentences] == [
        "KB cells were grown in DMEM.",
        "Cells were counted (Fig. 2) every day.",
    ]
    for s in sentences:
        assert text[s.start : s.end] == s.text


def test_load_document_txt(tmp_path):
    path = tmp_path / "paper.txt"
    path.write_text(MANUSCRIPT, encoding="utf-8")
    doc = load_document(path)
    assert doc.methods_found
    assert all("Background" not in s.text for s in doc.sentences)

    whole = load_document(path, whole_document=True)
    assert any("Background" in s.text for s in whole.sentences)


def test_load_document_docx(tmp_path):
    import docx

    document = docx.Document()
    document.add_heading("Methods", level=1)
    document.add_paragraph("HEp-2 cells were cultured in RPMI.")
    document.add_heading("Results", level=1)
    document.add_paragraph("Nothing here.")
    path = tmp_path / "paper.docx"
    document.save(str(path))

    doc = load_document(path)
    assert doc.methods_found
    assert [s.text for s in doc.sentences] == ["HEp-2 cells were cultured in RPMI."]


def test_structured_abstract_does_not_hide_the_real_methods():
    text = """Abstract
Background
Something is unknown.
Methods
We used network pharmacology.
Results
Targets were found.

1 | INTRODUCTION
Long introduction.

2 | MATERIALS AND METHODS
Targets were collected from public databases. Networks were drawn in Cytoscape.
Docking was performed with AutoDock Vina.

3 | RESULTS
Many targets.
"""
    body, heading = find_methods(text)
    assert heading == "2 | MATERIALS AND METHODS"
    assert "AutoDock Vina" in body
    assert "network pharmacology" not in body


def test_wrapped_title_word_is_not_a_heading():
    text = """Tracing pathways using bioinformatics tools and computational
methods
Abstract
Short abstract.
Materials and Methods
Real methods text about docking.
Results
Findings.
"""
    body, heading = find_methods(text)
    assert heading == "Materials and Methods"
    assert body == "Real methods text about docking."


def test_reflow_joins_wrapped_lines():
    raw = """Materials and Methods
HEp-2 cells were obtained from
ATCC and cultured in DMEM. Membranes were probed with anti-
Bax (Abcam, ab32503) and visua-
lised by chemiluminescence.
Results
Done."""
    assert reflow(raw).splitlines() == [
        "Materials and Methods",
        "HEp-2 cells were obtained from ATCC and cultured in DMEM. "
        "Membranes were probed with anti-Bax (Abcam, ab32503) and "
        "visualised by chemiluminescence.",
        "Results",
        "Done.",
    ]


def test_strip_references_only_cuts_a_late_reference_list():
    text = "Intro text. " * 40 + "\nReferences\n1. Tea catechins in KB-C2 cells.\n"
    assert "KB-C2" not in strip_references(text)
    early = "References\n" + "Body text. " * 40
    assert strip_references(early) == early


def test_whole_document_mode_skips_reference_list(tmp_path):
    path = tmp_path / "paper.txt"
    path.write_text(
        "Body sentence one. " * 30 + "\nReferences\n1. Function in KB-C2 cells.\n",
        encoding="utf-8",
    )
    doc = load_document(path, whole_document=True)
    assert all("KB-C2" not in s.text for s in doc.sentences)


def test_reflow_does_not_break_at_a_colon():
    raw = "The proteins include POLK (UniProt:\nA0A0G2K4L7) and TACR2."
    assert reflow(raw) == "The proteins include POLK (UniProt: A0A0G2K4L7) and TACR2."


def test_reflow_collapses_runs_of_spaces():
    raw = "The  ChEMBL  database  was\nutilized  to  identify  targets."
    assert reflow(raw) == "The ChEMBL database was utilized to identify targets."


def test_spacing_check_detects_glued_words():
    good = "Cells were cultured in DMEM and treated for 24 h. " * 20
    glued = "experimentalsectionsynthesisofnanoflowers andcellcultureconditionsweredescribed " * 10
    assert _spacing_ok(good)
    assert not _spacing_ok(glued)
    assert not _spacing_ok("   ")


SUBHEADING_PAGE = """apoptosis induced by the compound in human breast cancer cells.
Materials and Methods
Cell culture reagents and antibodies
Human breast cancer cell line MCF-7 was cultured in Dulbecco's
modified Eagle's medium (DMEM) (Invitrogen Corporation, Grand
Island, NY) supplemented with 10% fetal bovine serum (Invitrogen).
All other chemicals were from Sigma, unless indicated otherwise.
Western blot analysis
Cells were lysed in buffer and proteins were separated by SDS-
PAGE before transfer to membranes for overnight incubation here.
Results"""


def test_reflow_keeps_subheadings_on_their_own_line():
    lines = reflow(SUBHEADING_PAGE).splitlines()
    assert "Cell culture reagents and antibodies" in lines
    assert "Western blot analysis" in lines
    assert any(line.startswith("Human breast cancer cell line MCF-7 was cultured") for line in lines)
    # A wrapped line inside a paragraph is still joined, even when short.
    assert not any(line == "Island, NY) supplemented with 10% fetal bovine serum (Invitrogen)." for line in lines)


def test_repeated_table_header_is_not_a_methods_heading():
    from methods_lint.extract import find_methods

    table_page = "Experimental\nmodel Dose Route Duration References Mus musculus 100 mg/kg\n"
    text = "Introduction\nGPA is an iridoid.\n" + table_page * 4 + "Conclusion\nDone.\n"
    body, heading = find_methods(text)
    assert heading is None and body == text
    # A heading that appears once or twice is still a heading.
    paper = "Abstract\nShort.\nExperimental\nRats were housed in cages.\nResults\nNone.\n"
    assert find_methods(paper) == ("Rats were housed in cages.", "Experimental")


def test_article_type_label_above_the_abstract_is_not_the_methods_heading():
    from methods_lint.extract import find_methods

    paper = (
        "Bento et al. J Cheminform (2020) 12:51\n"
        "METHODOLOGY\n"
        "An open source pipeline. Abstract Background: ChEMBL is a database.\n"
        "Introduction\n" + "ChEMBL contains data from BindingDB and PubChem.\n" * 20 +
        "Methods\n"
        "Three components were developed using RDKit.\n"
        "Results and discussion\n"
        "It works.\n"
    )
    assert find_methods(paper) == ("Three components were developed using RDKit.", "Methods")


def test_label_without_an_abstract_gives_way_to_a_later_methods_heading():
    from methods_lint.extract import find_methods

    paper = (
        "METHODOLOGY\n" + "Background text about databases.\n" * 20 +
        "Methods\nCells were cultured in DMEM.\nResults\nNone.\n"
    )
    assert find_methods(paper) == ("Cells were cultured in DMEM.", "Methods")
    # A file that holds only a methods section still starts with its heading.
    only = "Methods\nCells were cultured in DMEM.\nResults\nNone.\n"
    assert find_methods(only) == ("Cells were cultured in DMEM.", "Methods")
