# methods-lint

An offline linter for the methods section of biomedical manuscripts. It reads
a `.docx`, `.pdf`, `.txt` or `.md` file, finds the methods section and reports
reporting problems with the sentence each one came from.

**Status: pre-alpha.** One rule works today. Precision and recall have not
been measured yet, so treat every finding as a prompt to check, not a verdict.

| Rule | Name | What it flags | Status |
|---|---|---|---|
| ML001 | problematic-cell-line | Cell lines that Cellosaurus marks as misidentified or contaminated | Working |
| ML002 | missing-rrid | Antibodies, cell lines, organisms and software without an RRID | Planned |
| ML003 | rigor-statements | No mention of randomisation, blinding, sample-size calculation, sex, ethics approval, or cell line authentication | Planned |

## Install

```bash
git clone https://github.com/harika9595/methods-lint.git
cd methods-lint
pip install -e ".[dev]"
```

## Set up the reference data (once)

methods-lint does not bundle Cellosaurus. This command downloads the flat
file and stores a small index of the problematic cell lines:

```bash
methods-lint update-data
```

If the download fails, or you already have the file, fetch `cellosaurus.txt`
from the Cellosaurus download page and run:

```bash
methods-lint update-data --from-file path/to/cellosaurus.txt
```

After this, checks run without a network connection. Read the Cellosaurus
licence terms before redistributing the file or the index.

## Use

```bash
methods-lint paper.docx                      # text report
methods-lint paper.pdf --format markdown -o report.md
methods-lint paper.txt --format json         # for scripts and CI
methods-lint paper.docx --whole-document     # do not restrict to the methods section
methods-lint rules                           # list the rules
```

Example output:

```
paper.docx

  ML001 [warning] problematic-cell-line
    'HEp-2' matches HEp-2 (CVCL_xxxx), which Cellosaurus lists as a problematic cell line: Contaminated. ...
    > HEp-2 cells were cultured in RPMI.
    fix: Check the entry at https://www.cellosaurus.org/CVCL_xxxx, authenticate the line ...

1 finding.
```

Exit codes: `0` no findings, `1` findings, `2` error. Pass `--exit-zero` to
always exit `0` on a successful run.

## How ML001 decides

- Names and synonyms are compared ignoring case, spaces and punctuation, so
  `Hep2`, `HEp 2` and `HEp-2` are the same name.
- Short names (four characters or fewer) and purely alphabetic names such as
  `KB`, `WISH` or `Chang` are only flagged when a cell-culture word (`cells`,
  `cell line`, `monolayers`, `ATCC`, ...) appears within 60 characters.
- All-lower-case words are never flagged, so the verb "wish" is ignored.
- Each cell line is reported once per document.

## Known limits

- The methods section is located by its heading. If none is found, the whole
  document is checked and the report says so.
- PDF text extraction loses layout; two-column PDFs can produce broken
  sentences. Prefer `.docx` when you have it.
- The Cellosaurus parser has been tested against a hand-written sample in the
  flat-file layout, not yet against a full Cellosaurus release.

## Development

```bash
pytest
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for how to add a rule.

## Licence

MIT. Cellosaurus is a separate resource with its own terms.
