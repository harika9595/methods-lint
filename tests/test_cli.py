import json
from pathlib import Path

from methods_lint import data
from methods_lint.cli import main

FIXTURES = Path(__file__).parent / "fixtures"

PAPER = """Methods
HEp-2 cells were cultured in RPMI. MCF-7 cells were cultured in DMEM.
Results
Fine.
"""


def write_paper(tmp_path, text=PAPER):
    path = tmp_path / "paper.txt"
    path.write_text(text, encoding="utf-8")
    return path


def test_check_reports_and_exits_1(tmp_path, data_home, capsys):
    code = main([str(write_paper(tmp_path))])  # shorthand without "check"
    out = capsys.readouterr().out
    assert code == 1
    assert "ML001" in out and "HEp-2" in out
    assert "1 finding." in out


def test_check_json(tmp_path, data_home, capsys):
    code = main(["check", str(write_paper(tmp_path)), "--format", "json"])
    payload = json.loads(capsys.readouterr().out)
    assert code == 1
    assert payload["methods_found"] is True
    assert [f["rule_id"] for f in payload["findings"]] == ["ML001"]


def test_clean_paper_exits_0(tmp_path, data_home, capsys):
    path = write_paper(tmp_path, "Methods\nMCF-7 cells were cultured in DMEM.\n")
    assert main([str(path)]) == 0
    assert "No findings." in capsys.readouterr().out


def test_exit_zero_and_output_file(tmp_path, data_home):
    report = tmp_path / "report.md"
    code = main([str(write_paper(tmp_path)), "-f", "markdown", "-o", str(report), "--exit-zero"])
    assert code == 0
    assert "ML001" in report.read_text(encoding="utf-8")


def test_missing_data_is_reported_not_fatal(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("METHODS_LINT_DATA", str(tmp_path / "none"))
    code = main([str(write_paper(tmp_path))])
    out = capsys.readouterr().out
    assert code == 0
    assert "skipped" in out and "update-data" in out


def test_no_methods_heading_is_noted(tmp_path, data_home, capsys):
    path = write_paper(tmp_path, "HEp-2 cells were cultured in RPMI.\n")
    assert main([str(path)]) == 1
    assert "No methods heading found" in capsys.readouterr().out


def test_update_data_from_file(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("METHODS_LINT_DATA", str(tmp_path / "data"))
    code = main(["update-data", "--from-file", str(FIXTURES / "cellosaurus_sample.txt")])
    assert code == 0
    assert "Indexed 5 problematic cell lines out of 7 entries" in capsys.readouterr().out
    assert data.load_index() is not None


def test_update_data_rejects_wrong_file(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("METHODS_LINT_DATA", str(tmp_path / "data"))
    wrong = tmp_path / "wrong.txt"
    wrong.write_text("not a cellosaurus file\n", encoding="utf-8")
    assert main(["update-data", "--from-file", str(wrong)]) == 2


def test_unknown_rule_and_missing_file(tmp_path, data_home, capsys):
    assert main([str(write_paper(tmp_path)), "--select", "nope"]) == 2
    assert main([str(tmp_path / "absent.txt")]) == 2


def test_rules_command(capsys):
    assert main(["rules"]) == 0
    assert "ML001  problematic-cell-line" in capsys.readouterr().out


def test_report_says_how_much_was_checked(tmp_path, data_home, capsys):
    main([str(write_paper(tmp_path))])
    assert "Checked the section headed 'Methods' (2 sentences)." in capsys.readouterr().out
