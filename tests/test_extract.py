from methods_lint.extract import find_methods, load_document, split_sentences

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
