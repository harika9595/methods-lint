# Measuring accuracy

Automated tests show that the rules do what they were written to do. They do
not show how often a finding is right on a paper nobody looked at while
writing the rules. That needs a labelled set: a sample of papers, with every
finding judged by a person.

## 1. Produce reports for a folder of papers

Run the tool on each PDF and keep the JSON reports. On macOS or Linux:

```bash
mkdir -p reports
ls ~/papers/*.pdf | while IFS= read -r f; do
  methods-lint check -f json -o "reports/$(basename "$f" .pdf).json" --exit-zero "$f"
done
```

## 2. Make the labelling sheet

```bash
python evaluation/labelling.py make reports/ --papers 30
```

This keeps the reports that look like single research papers (a methods
section of 15 to 700 sentences, no second copies, no theses, books or
protocols by file name), draws a random sample, and writes two files next to
the reports:

- `labelling.csv`: one row per finding, with an empty `verdict` column.
- `labelling_misses.csv`: empty, for problems the tool did not report.

The sample is random but reproducible: the same `--seed` gives the same
papers. Use `--skip` to leave out papers that were used while developing the
rules, since the rules were tuned until those came out right:

```bash
python evaluation/labelling.py make reports/ --papers 30 --skip "paper-one|paper-two"
```

## 3. Label

The quickest way is in the terminal:

```bash
python evaluation/labelling.py label reports/labelling.csv
```

It shows one finding at a time: the paper, the claim and the sentence. Type
`c` (correct), `w` (wrong) or `u` (unsure) and press Enter. `s` skips a
finding for now and `q` stops. Every answer is saved at once, so you can stop
and carry on later from where you left off. To add a note, type it after the
letter: `w RRID is given in the next sentence`.

When a finding says the paper does not mention something (ML003), one sentence
cannot show that. The labeller then searches the whole paper for related
words and lists the sentences it finds, so that you can judge whether the
statement is there in other words. This works while the papers are still
where they were when the reports were made.

You can instead open `labelling.csv` in a spreadsheet program and type one
word in the `verdict` column of each row. Save it as CSV under the same name.

The verdicts mean:

| Verdict | Meaning |
|---|---|
| `correct` | The finding is true of this paper |
| `wrong` | The finding is false: not a cell line, not an antibody, the statement is in fact made, the resource does have an RRID in the text, and so on |
| `unsure` | You cannot tell |

A paper with no findings has one row saying so. Nothing needs labelling
there, but it is a prompt to look for misses.

To estimate recall as well, read the methods of each sampled paper and add a
row to `labelling_misses.csv` for every problem the tool should have reported
and did not (`paper`, `rule_id`, `what_was_missed`).

## 4. Score

```bash
python evaluation/labelling.py score reports/labelling.csv
```

For each rule this prints the counts, the precision (correct divided by
correct plus wrong) with a 95% interval, and the recall if misses were
recorded. Rows left blank or marked `unsure` are counted but do not enter the
precision.

## Reading the result

- Precision answers: when the tool reports something, how often is it right?
- Recall answers: of the problems that exist, how many does it report? It is
  only as good as the search for misses.
- Thirty papers give wide intervals. Report the interval, not just the
  percentage.
- The sample comes from whatever papers were in the folder. It describes
  those fields and journals, not the whole literature.

## Measuring a later version

Fixes are built from the papers of an earlier round, so those papers cannot
measure the fixed version fairly. `fresh` runs the installed version on the
research papers that no earlier sheet used, and writes a new sheet:

```
python evaluation/labelling.py fresh reports/ --already reports/labelling.csv --not-files dev-paper.pdf
```

`--already` names the sheets whose papers must not be used again.
`--not-files` names copies of papers to leave out whatever they are called,
such as the ones the rules were developed on. The new reports and the sheet
go into `reports/fresh/`. Label and score that sheet as before.

## Results so far

Version 0.1.0a1, December 2026. Thirty papers were sampled at random (seed
2026) from 110 research papers with a methods section; the three papers used
while writing the rules were left out. All 126 findings were labelled by one
person, guided by the tool's author.

| Rule | Correct | Wrong | Unsure | Precision | 95% interval | Recall |
|---|---|---|---|---|---|---|
| ML001 | 2 | 2 | 0 | 50.0% | 15.0–85.0% | not measured |
| ML002 | 80 | 7 | 0 | 92.0% | 84.3–96.0% | 80.8% (upper limit) |
| ML003 | 26 | 8 | 1 | 76.5% | 60.0–87.6% | not measured |
| All | 108 | 17 | 1 | 86.4% | 79.3–91.3% | |

What the wrong findings were:

- **ML001 (2):** a cell line named in a review's summary table of other
  people's studies.
- **ML002 (7):** background text read as methods in one paper (3); a cell
  line given with a `CVCL_` accession but no `RRID:` prefix (1); "PubChem
  CID" and "PubChem Fingerprint" read as use of the database (2); an AMBER
  force field read as the AMBER program (1).
- **ML003 (8):** a review article (3); a registry statistics report with no
  participants recruited (2); a computational paper that only predicted
  toxicity in cell lines (2); randomisation of zebrafish embryos that the rule
  did not recognise (1).

What was missed (ML002, 19 recorded): tools not in the rule's list, such as
Gene Ontology, TCGA, limma, RDKit and Biopython (11), and antibodies in a
list whose supplier is named once at the end, or written without a hyphen (8).
Misses were looked for only in sentences that already had a finding, so the
true recall is lower than 80.8%.

Limits of this check: one labeller, not independent of the author; papers
from one person's collection; ML003 verdicts rest on a keyword search of each
paper's text; and 4 findings say almost nothing about ML001.

## Keep the sheet private

The sheet quotes sentences from the papers. Keep `reports/` out of version
control; the project's `.gitignore` already does.
