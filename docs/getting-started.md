# Getting started

## 1. Install

You need Python 3.9 or newer.

To use the tool:

```bash
pip install --pre methods-lint
```

`--pre` is needed while the only releases are alpha versions; pip skips
those unless asked.

To work on the code:

```bash
git clone https://github.com/harika9595/methods-lint.git
cd methods-lint
pip install -e ".[dev]"
pytest
```

## 2. Download the reference data (once)

The cell line rule compares your text with Cellosaurus, a public catalogue of
cell lines. methods-lint does not bundle it. This command downloads the
Cellosaurus file (about 120 MB) and builds a small index of the cell lines
marked as problematic:

```bash
methods-lint update-data
```

It can take a few minutes and shows no progress bar. When it finishes it
prints how many problematic cell lines were indexed.

- If the download fails, download `cellosaurus.txt` from the Cellosaurus
  website yourself and run
  `methods-lint update-data --from-file path/to/cellosaurus.txt`.
- Running `methods-lint update-data` again reuses the file already
  downloaded. Add `--refresh` to download a newer release.
- The data is stored in `~/.cache/methods-lint/` on macOS and Linux and in
  `%LOCALAPPDATA%\methods-lint` on Windows, or in the folder named by the
  `METHODS_LINT_DATA` environment variable.

After this step, checks need no network connection.

## 3. Check a manuscript

```bash
methods-lint paper.docx
```

Supported files: `.docx`, `.pdf`, `.txt` and `.md`. Use the Word file when you
have it; PDFs lose layout information (see [limits](limitations.md)).

If the file name contains spaces, put it in quotes:

```bash
methods-lint "my paper draft 3.docx"
```

## 4. Read the report

An example report:

```
paper.docx
  note: Checked the section headed 'Materials and Methods' (64 sentences).

  ML001 [warning] problematic-cell-line
    'HEp-2' matches HEp-2 (CVCL_1906), which Cellosaurus lists as a problematic cell line: Contaminated. Shown to be a HeLa derivative ...
    > HEp-2 cells and MCF-7 cells were cultured in DMEM.
    fix: Check the entry at https://www.cellosaurus.org/CVCL_1906, authenticate the line (for example by STR profiling) and state its true identity in the text.

1 finding.
```

- The `note:` line says which section was checked and how many sentences it
  held. If it says no methods heading was found, the whole document was
  checked. A very small or very large count is a sign the wrong part of the
  paper was read.
- Each finding gives the rule, what was found, the sentence (after `>`) and a
  suggested fix.
- A rule that cannot run (for example because the reference data is missing)
  is listed as skipped, with the reason.

## Options

| Option | Effect |
|---|---|
| `-f text` / `json` / `markdown` | Report format. Default: `text` |
| `-o FILE` | Write the report to a file instead of the screen |
| `--whole-document` | Check the full text, not only the methods section. The reference list is left out |
| `--select ML001` | Run only the named rules (ids or names, comma-separated) |
| `--ignore ML002` | Skip the named rules |
| `--exit-zero` | Exit with code 0 even when there are findings |

Other commands:

| Command | Effect |
|---|---|
| `methods-lint rules` | List the rules |
| `methods-lint update-data` | Download and index the reference data |
| `methods-lint --version` | Show the version |

## Exit codes

| Code | Meaning |
|---|---|
| 0 | No findings |
| 1 | At least one finding |
| 2 | Error (file not found, unsupported file type, unknown rule) |

This makes the tool usable in scripts and continuous integration: a
manuscript repository can fail a check when new findings appear.

## JSON output

`methods-lint paper.docx -f json` prints one object:

| Field | Content |
|---|---|
| `tool`, `version` | `methods-lint` and its version |
| `source` | The file that was checked |
| `methods_found` | `false` if no methods heading was found |
| `methods_heading` | The heading of the section that was checked |
| `sentences_checked` | Number of sentences checked |
| `skipped_rules` | Rules that could not run, each with a `reason` |
| `findings` | One entry per finding: `rule_id`, `rule_name`, `severity`, `message`, `sentence`, `start`, `end`, `suggestion` |

`start` and `end` are character positions of the matched text within the
checked section.
