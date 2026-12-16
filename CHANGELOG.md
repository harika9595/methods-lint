# Changelog

## Unreleased

- **Evaluation:** `labelling.py fresh` runs the installed version on papers
  that no earlier labelling sheet used, so a later version can be measured on
  papers it has not seen.
- **Evaluation:** version 0.1.0a2 measured on 80 papers it had not seen:
  373 findings labelled by hand. Results are in the README and in
  `docs/evaluation.md`.
- **Evaluation:** the labeller's whole-paper search for a sample-size
  statement no longer matches "power" in other senses, such as laser power.

## 0.1.0a2

Fixes found by labelling 126 findings from 30 papers by hand. The results
are in the README and in `docs/evaluation.md`.

- **ML002:** a sentence that lists several antibodies now gives one finding
  that names all of them. Before, only the antibodies next to a supplier or a
  catalogue number were reported, and the rest of the list was missed.
- **ML002:** antibodies written without a hyphen ("antibeclin 1 (ab62557)",
  "mouse antiglial fibrillary acidic protein") are recognised.
- **ML002:** a Cellosaurus accession next to a cell line (`CVCL_0525`) counts
  as an identifier, with or without the `RRID:` prefix.
- **ML002:** "PubChem CID", "PubChem Fingerprint" and AMBER force fields
  ("AMBER99SB") are no longer reported as use of the database or program.
- **ML001, ML002:** tables that a PDF turns into one very long line are
  skipped, because their rows usually summarise other people's work.
- **ML003:** no findings for work the authors did not do themselves: review
  articles, sentences reporting other people's studies, tables, tools that
  predict toxicity in cell lines, and patients taken from a registry or a
  public dataset.
- Review articles are recognised from a "REVIEW" label or the abstract on
  the first page, or from methods that describe a literature search. The
  report says so in a note, and the JSON report has an `is_review` field.
- A heading line that occurs three times or more ("Experimental" at the top
  of each page of a table) is no longer taken for the methods heading.
- An article-type label printed above the abstract ("METHODOLOGY") is no
  longer taken for the methods heading. Before, the introduction of such a
  paper was checked as if it were methods.
- **ML003:** randomisation of embryos, larvae, litters, cages or tanks counts.
- **ML002:** more tools are recognised: RDKit, Biopython, Meta-DiSc, PyBioMed,
  survminer, limma in any phrasing, Zeiss ZEN, Gene Ontology, The Cancer
  Genome Atlas (TCGA), ADMETlab, and the Protein Data Bank written as "the PDB".
- **Evaluation:** for a "paper does not mention ..." finding, the labeller
  searches the whole paper and shows the sentences with related words. A
  skipped finding keeps its own number.
- **Evaluation:** recall is shown only for a rule that has misses recorded.
  Before, a rule with none recorded showed 100%.

## 0.1.0a1

First alpha release.

- **ML001 problematic-cell-line:** flags cell lines that Cellosaurus marks as
  misidentified, contaminated or otherwise problematic.
- **ML002 missing-rrid:** flags antibodies, cell lines, animal strains,
  software and databases described without an RRID.
- **ML003 rigor-statements:** reports missing statements on randomisation,
  blinding, sample size, sex, ethics, consent, cell line authentication and
  mycoplasma testing.
- Reads `.docx`, `.pdf`, `.txt` and `.md`; reports as text, JSON or Markdown.
- `methods-lint update-data` downloads Cellosaurus and builds the index used
  by ML001.
- `evaluation/labelling.py` builds, labels and scores a sample of findings.

Accuracy has not been measured yet. Treat every finding as a prompt to check.
