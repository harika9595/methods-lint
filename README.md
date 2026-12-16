# methods-lint

An offline linter for the methods section of biomedical manuscripts. It reads
a `.docx`, `.pdf`, `.txt` or `.md` file, finds the methods section and reports
reporting problems with the sentence each one came from.

**Status: alpha.** Three rules work today. Two hand-labelled checks, on 30
and 80 papers, are reported under [Accuracy](#accuracy). About 13% of the
findings were wrong, so treat every finding as a prompt to check, not a verdict.

| Rule | Name | What it flags | Status |
|---|---|---|---|
| ML001 | problematic-cell-line | Cell lines that Cellosaurus marks as misidentified or contaminated | Working |
| ML002 | missing-rrid | Antibodies, cell lines, animal strains and software described without an RRID | Working |
| ML003 | rigor-statements | Rigor statements the paper never makes: randomisation, blinding, sample size, sex, ethics, consent, cell line authentication, mycoplasma testing | Working |

## Accuracy

Measured twice, each time by judging every finding by hand as correct or
wrong. The second round used version 0.1.0a2 on 80 papers that were not used
to write or fix the rules.

| Rule | Findings judged | Correct | Precision | 95% interval | Recall |
|---|---|---|---|---|---|
| ML002 missing-rrid | 256 (2 more unsure) | 231 | 90% | 86–93% | at most 93% |
| ML003 rigor-statements | 90 (10 more unsure) | 78 | 87% | 78–92% | not measured |
| ML001 problematic-cell-line | 15 | 4 | 27% | 11–52% | not measured |

Precision is how often a reported finding was right. Recall is how many of the
real problems were reported.

The first round (version 0.1.0a1, 30 papers, 126 findings) gave 92% for
ML002, 76% for ML003 and 50% for ML001. The intervals of the two rounds
overlap for every rule, so these figures do not show that 0.1.0a2 is better
or worse than 0.1.0a1.

How far to trust these figures:

- One person labelled the findings, guided by the tool's author. Nobody
  independent has checked the labels.
- The papers come from the labeller's own collection, mostly pharmacology,
  cancer biology and computational chemistry.
- ML001 is wrong more often than right. Treat an ML001 finding as a reason to
  look the cell line up, nothing more.
- The recall figure for ML002 is an upper limit: misses were looked for only
  in sentences that already had a finding. For the other rules nobody looked.
- For ML003, "the paper does not mention X" was judged from a keyword search
  of the paper's text, not from reading each paper in full.
- Findings marked unsure (12 in the second round) are left out of the
  percentages.
- Version 0.1.0a3 contains fixes that came from the second round's labels
  (see the changelog). It has not been measured, and every paper in the
  collection has now been used, so measuring it needs new papers.

Most wrong findings in the second round had one cause: the text was about
work the authors did not do themselves. One review article's summary tables
produced 23 of the 48 wrong findings. The method, the full results and how to
repeat this on your own papers are in [docs/evaluation.md](https://github.com/harika9595/methods-lint/blob/main/docs/evaluation.md).

## Documentation

Full documentation is in the [docs](https://github.com/harika9595/methods-lint/blob/main/docs/index.md) folder:
[getting started](https://github.com/harika9595/methods-lint/blob/main/docs/getting-started.md), [rules](https://github.com/harika9595/methods-lint/blob/main/docs/rules.md) and
[how it reads a paper, and its limits](https://github.com/harika9595/methods-lint/blob/main/docs/limitations.md).

## Install

```bash
pip install --pre methods-lint
```

To work on the code instead:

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

After this, checks run without a network connection. If a later version
reports that the cell line data is from an older version, run
`methods-lint update-data` again; it rebuilds the index from the copy already
downloaded. Read the Cellosaurus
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
- A match must contain a capital letter, so "wish" and "be an" are ignored,
  and must not be a number with a unit, so "24 h" is not read as the line
  `24H`.
- A space in the text is accepted only where the name has a separator:
  `Hep 2` fits `HEp-2`, but `be an` does not fit `BEAN`.
- Very short names (three characters or fewer, such as `KB`) are flagged only
  when directly followed by `cells` or `cell line`. Other short or purely
  alphabetic names such as `WISH` or `Chang` need a cell-culture word
  (`cells`, `monolayers`, `ATCC`, ...) within 60 characters.
- Each cell line is reported once per document.

## How ML002 decides

A resource is flagged only when the sentence shows that a specific,
identifiable resource is being described and no RRID of the right kind is
present:

- **Antibodies:** an antibody is named (`anti-...`, `antibody`, `mAb`) and the
  sentence also gives a supplier or a catalogue number. Words such as
  `anti-inflammatory` or `anti-cancer` are ignored.
- **Cell lines:** cells are mentioned together with a repository (ATCC, DSMZ,
  ECACC, JCRB, NCCS, ...). A Cellosaurus accession in the sentence
  (`CVCL_0525`) counts as an identifier, with or without `RRID:`.
- **Animal strains:** a strain (BALB/c, C57BL/6, Wistar, ...) is mentioned
  together with a supplier.
- **Software and databases:** a known program (GraphPad Prism, ImageJ, FlowJo,
  R, AutoDock, ...) or database (STRING, GeneCards, KEGG, PubChem, ...) is
  named and none of its mentions in the document carries an RRID. Each one is
  reported once. Not every tool has an RRID; the finding asks you to check.

A sentence that lists several antibodies gives one finding that names every
antibody without an RRID. Each antibody is judged on its own description, so
a sentence listing two antibodies with one RRID still reports the other. The
rule does not yet check that an RRID is the correct one for the resource.

ML001 and ML002 skip text that looks like a table read out of a PDF (one very
long line, or a line full of bullets and arrows), because such rows usually
summarise other people's work.

## How ML003 decides

The rule first works out from the methods what kind of study it is, then
searches the whole paper for the statements that kind of study needs:

- **Animal experiments:** randomisation, blinding, how the sample size was
  decided, sex of the animals, ethical approval.
- **Human participants or samples:** ethical approval, informed consent.
- **Cell culture:** cell line authentication, mycoplasma testing.

A statement counts whether positive or negative ("animals were not
randomised" is a report). A computational paper with no animals, people or
cultures gets no ML003 findings. The rule checks that a topic is mentioned,
not that the statement is adequate. If no methods section is found, the rule
is skipped, because the kind of study cannot be judged reliably.

The work must be the authors' own. Sentences about other people's studies,
tables, predictions of toxicity in cell lines and patients from a registry do
not count. A review article is skipped: one labelled "REVIEW" on its first
page, one whose abstract says it is a review, or one whose methods describe a
literature search. The report then carries a note saying so.

## Known limits

- The methods section is located by its heading. If none is found, the whole
  document is checked and the report says so.
- PDF text extraction loses layout. Two extraction libraries are used
  (pypdf first, pdfminer when pypdf runs words together) and broken lines are
  re-joined, but two-column pages, tables and figure captions can still
  produce garbled or misplaced sentences. Prefer `.docx` when you have it.
- With `--whole-document`, the reference list is left out so that titles of
  cited papers are not checked.
- The Cellosaurus parser has been tested against a hand-written sample in the
  flat-file layout, not yet against a full Cellosaurus release.

## Development

```bash
pytest
```

See [CONTRIBUTING.md](https://github.com/harika9595/methods-lint/blob/main/CONTRIBUTING.md) for how to add a rule.

## Licence

MIT. Cellosaurus is a separate resource with its own terms.
