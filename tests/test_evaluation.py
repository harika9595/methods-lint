import importlib.util
import json
from pathlib import Path

import pytest

_PATH = Path(__file__).parent.parent / "evaluation" / "labelling.py"
_spec = importlib.util.spec_from_file_location("labelling", _PATH)
labelling = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(labelling)


def report(sentences=60, findings=1, heading="Methods", found=True):
    return {
        "methods_found": found,
        "methods_heading": heading,
        "sentences_checked": sentences,
        "findings": [
            {"rule_id": "ML002", "severity": "warning", "message": f"m{i}", "sentence": f"s{i}"}
            for i in range(findings)
        ],
    }


def test_eligible_keeps_only_single_research_papers():
    reports = {
        "paper-a": report(60, 2),
        "paper-a (1)": report(60, 2),            # second copy
        "paper-b": report(80, 0),
        "no-methods": report(found=False, heading=None),
        "A big textbook": report(5000, 9),       # book length
        "tiny": report(3, 0),                    # too short
        "Sweta thesis draft": report(70, 4),     # excluded by name
    }
    assert labelling.eligible(reports) == ["paper-a", "paper-b"]


def test_sample_is_reproducible_and_bounded():
    names = [f"p{i:02d}" for i in range(50)]
    first = labelling.sample(names, 10, seed=1)
    assert first == labelling.sample(names, 10, seed=1)
    assert len(first) == 10 and set(first) <= set(names)
    assert labelling.sample(names[:3], 10, seed=1) == names[:3]


def test_rows_include_papers_without_findings():
    reports = {"a": report(60, 2), "b": report(60, 0)}
    rows = labelling.rows_for(reports, ["a", "b"])
    assert [r["rule_id"] for r in rows] == ["ML002", "ML002", "(none)"]
    assert all(r["verdict"] == "" for r in rows)


def test_score_counts_and_precision():
    rows = (
        [{"rule_id": "ML001", "verdict": "correct"}] * 3
        + [{"rule_id": "ML001", "verdict": "Wrong "}]
        + [{"rule_id": "ML002", "verdict": "unsure"}, {"rule_id": "ML002", "verdict": ""}]
        + [{"rule_id": "(none)", "verdict": ""}]
    )
    result = labelling.score(rows)
    assert result["ML001"]["precision"] == pytest.approx(0.75)
    assert result["ML002"]["precision"] is None
    assert result["ML002"]["unsure"] == 1 and result["ML002"]["blank"] == 1
    assert result["ALL"]["correct"] == 3 and result["ALL"]["wrong"] == 1
    assert result["ALL"]["recall"] is None

    with_misses = labelling.score(rows, [{"rule_id": "ML001", "what_was_missed": "KB cells"}])
    assert with_misses["ML001"]["recall"] == pytest.approx(0.75)
    assert "ML001" in labelling.format_score(with_misses)
    # A rule with no misses recorded gets no recall, and neither does the total.
    assert with_misses["ML002"]["recall"] is None
    assert with_misses["ALL"]["recall"] is None
    assert "No misses were recorded for ML002" in labelling.format_score(with_misses)


def test_wilson_interval():
    low, high = labelling.wilson(9, 10)
    assert 0.59 < low < 0.60 and 0.98 < high < 0.99
    assert labelling.wilson(0, 0) == (0.0, 0.0)


def test_make_and_score_end_to_end(tmp_path, capsys):
    folder = tmp_path / "reports"
    folder.mkdir()
    for name, rep in {"a": report(60, 2), "b": report(70, 1), "dev-paper": report(90, 5)}.items():
        (folder / f"{name}.json").write_text(json.dumps(rep), encoding="utf-8")
    assert labelling.main(["make", str(folder), "--papers", "5", "--skip", "dev-paper"]) == 0
    sheet = folder / "labelling.csv"
    rows = labelling.read_csv(sheet)
    assert len(rows) == 3 and {r["paper"] for r in rows} == {"a", "b"}
    assert (folder / "labelling_misses.csv").exists()

    for row, verdict in zip(rows, ["correct", "correct", "wrong"]):
        row["verdict"] = verdict
    labelling.write_csv(sheet, labelling.COLUMNS, rows)
    capsys.readouterr()
    assert labelling.main(["score", str(sheet)]) == 0
    out = capsys.readouterr().out
    assert "66.7%" in out and "Recall is not shown" in out


def _sheet(tmp_path):
    reports = {"a": report(60, 3), "b": report(70, 0)}
    sheet = tmp_path / "labelling.csv"
    labelling.write_csv(sheet, labelling.COLUMNS, labelling.rows_for(reports, ["a", "b"]))
    return sheet


def test_label_interactively_saves_each_answer_and_resumes(tmp_path):
    sheet = _sheet(tmp_path)
    answers = iter(["c", "x", "w RRID is in the next sentence", "q"])
    shown = []
    count = labelling.label_interactively(sheet, ask=lambda _: next(answers), show=shown.append)
    assert count == 2
    rows = labelling.read_csv(sheet)
    assert [r["verdict"] for r in rows] == ["correct", "wrong", "", ""]
    assert rows[1]["notes"] == "RRID is in the next sentence"
    assert any("Please type" in line for line in shown)
    assert any("2 of 3 findings labelled" in line for line in shown)

    # A second session starts at the first unlabelled finding.
    shown = []
    assert labelling.label_interactively(sheet, ask=lambda _: "u", show=shown.append) == 1
    assert any("Finding 3 of 3" in line for line in shown)
    assert labelling.label_interactively(sheet, ask=lambda _: "c", show=shown.append) == 0


def test_label_skip_and_end_of_input(tmp_path):
    sheet = _sheet(tmp_path)
    answers = iter(["s", "c"])

    def ask(_):
        try:
            return next(answers)
        except StopIteration:
            raise EOFError

    assert labelling.label_interactively(sheet, ask=ask, show=lambda _: None) == 1
    assert [r["verdict"] for r in labelling.read_csv(sheet)] == ["", "correct", "", ""]


def test_evidence_terms_follow_the_claim():
    claim = "The methods describe cell culture, but the paper does not mention {}."
    assert "mycoplasma" in labelling.evidence_terms(claim.format("mycoplasma testing"))
    assert "random" in labelling.evidence_terms(
        claim.format("how animals were allocated to groups (randomisation)"))
    assert "consent" in labelling.evidence_terms(claim.format("informed consent"))
    assert labelling.evidence_terms("Software (ImageJ) named without an RRID.") is None


def test_search_paper_finds_near_misses_and_ignores_references():
    text = (
        "Methods\nCells were grown in DMEM. Their identity was verified by the supplier.\n"
        "Results\nNothing else.\n" + "Filler line.\n" * 30 +
        "References\n1. Smith J. Cell line authentication. Nature 2010.\n"
    )
    count, sentences = labelling.search_paper(text, labelling.evidence_terms(
        "The methods describe cell culture, but the paper does not mention cell line authentication."))
    assert count == 1
    assert sentences == ["Their identity was verified by the supplier."]


def test_label_shows_what_a_search_of_the_paper_found(tmp_path):
    paper = tmp_path / "paper.txt"
    paper.write_text(
        "Methods\nMice were housed in cages. Mice were allocated to groups by weight.\n"
        "Results\nNone.\n", encoding="utf-8")
    report = {"source": str(paper), "findings": []}
    (tmp_path / "p.json").write_text(json.dumps(report), encoding="utf-8")
    rows = [
        {"paper": "p", "rule_id": "ML003", "severity": "warning", "sentence": "Mice were housed in cages.",
         "message": "The methods describe animal experiments, but the paper does not "
                    "mention how animals were allocated to groups (randomisation).",
         "verdict": "", "notes": ""},
        {"paper": "p", "rule_id": "ML003", "severity": "warning", "sentence": "Mice were housed in cages.",
         "message": "The methods describe animal experiments, but the paper does not mention blinding.",
         "verdict": "", "notes": ""},
        {"paper": "gone", "rule_id": "ML003", "severity": "warning", "sentence": "Cells.",
         "message": "The methods describe cell culture, but the paper does not mention mycoplasma testing.",
         "verdict": "", "notes": ""},
        {"paper": "p", "rule_id": "ML002", "severity": "warning", "sentence": "ImageJ was used.",
         "message": "Software (ImageJ) named without an RRID.", "verdict": "", "notes": ""},
    ]
    sheet = tmp_path / "labelling.csv"
    labelling.write_csv(sheet, labelling.COLUMNS, rows)
    shown = []
    answers = iter(["w", "s", "s", "c"])
    labelling.label_interactively(sheet, ask=lambda _: next(answers), show=shown.append)
    text = "\n".join(shown)
    assert "related words: 1 sentence(s)." in text
    assert "  - Mice were allocated to groups by weight." in text
    assert "related words: nothing found." in text
    assert "could not be opened" in text
    assert text.count("Correct only if") == 3  # not shown for the ImageJ finding
    # A skipped finding keeps its own number.
    assert "Finding 2 of 4" in text and "Finding 3 of 4" in text and "Finding 4 of 4" in text


def test_a_publishing_licence_is_not_ethics_evidence():
    pattern = labelling.evidence_terms(
        "The methods describe animal experiments, but the paper does not mention "
        "ethical approval for the animal work.")
    text = ("This is an open access article under the Creative Commons License. "
            "Work was done under a Home Office project licence.")
    assert labelling.search_paper(text, pattern) == (
        1, ["Work was done under a Home Office project licence."])


def test_fresh_uses_only_unseen_papers_and_real_run(tmp_path, capsys):
    import argparse

    old = tmp_path / "reports"
    old.mkdir()
    papers = tmp_path / "papers"
    papers.mkdir()
    for i, name in enumerate(["used", "dev", "new-a", "new-b", "gone"]):
        source = papers / f"{name}.txt"
        if name != "gone":
            source.write_text(
                "Methods\nImages were analysed with ImageJ. " + "Filler sentence here. " * (20 + i)
                + "\nResults\nNone.\n", encoding="utf-8")
        data = report(sentences=40 + i, findings=1 + i)
        data["source"] = str(source)
        (old / f"{name}.json").write_text(json.dumps(data), encoding="utf-8")
    first = old / "labelling.csv"
    labelling.write_csv(first, labelling.COLUMNS, [
        {"paper": "used", "rule_id": "ML002", "severity": "warning", "message": "m",
         "sentence": "s", "verdict": "correct", "notes": ""}])
    dev_copy = tmp_path / "test-paper.txt"
    dev_copy.write_bytes((papers / "dev.txt").read_bytes())

    args = argparse.Namespace(
        reports=str(old), already=[str(first)], not_files=[str(dev_copy), "missing.pdf"],
        papers=0, seed=2027, exclude=labelling.DEFAULT_EXCLUDE,
        min_sentences=15, max_sentences=700, output=None)
    assert labelling.cmd_fresh(args) == 0
    out = old / "fresh"
    assert sorted(p.stem for p in out.glob("*.json")) == ["new-a", "new-b"]
    rows = labelling.read_csv(out / "labelling.csv")
    assert {row["paper"] for row in rows} == {"new-a", "new-b"}
    assert all("ImageJ" in row["message"] for row in rows)
    assert (out / "labelling_misses.csv").exists()
    printed = capsys.readouterr().out
    assert "1 no longer on disk" in printed and "2 to check now" in printed
    # The first round's reports and sheet are left as they were.
    assert labelling.read_csv(first)[0]["verdict"] == "correct"
    assert json.loads((old / "new-a.json").read_text())["findings"] != []


def test_laser_power_is_not_sample_size_evidence():
    pattern = labelling.evidence_terms(
        "The methods describe animal experiments, but the paper does not mention "
        "how the sample size was decided.")
    text = ("Solutions were exposed to 808-nm light at a power density of 0.6 W cm-2. "
            "A power analysis showed that six mice per group were needed.")
    assert labelling.search_paper(text, pattern) == (
        1, ["A power analysis showed that six mice per group were needed."])
