# methods-lint documentation

methods-lint reads the methods section of a biomedical manuscript and points
out reporting problems, with the sentence each one came from. It runs on your
own computer and does not send your manuscript anywhere.

It is meant for authors checking a draft before submission, and for reviewers
and editors who want a quick first pass. Every finding is a prompt to check,
not a verdict.

## Pages

| Page | What it covers |
|---|---|
| [Getting started](getting-started.md) | Installing, downloading the reference data, running your first check, reading the report |
| [Rules](rules.md) | What each rule flags, what it ignores, and how to fix a finding |
| [How it reads a paper, and its limits](limitations.md) | Finding the methods section, PDF handling, and known weaknesses |
| [Measuring accuracy](evaluation.md) | Building a labelled set of papers and computing precision and recall |

To add a rule or fix a bug, see [CONTRIBUTING.md](../CONTRIBUTING.md).

## Status

Pre-alpha. Three rules work:

| Rule | Name | Flags |
|---|---|---|
| ML001 | problematic-cell-line | Cell lines that Cellosaurus marks as misidentified or contaminated |
| ML002 | missing-rrid | Antibodies, cell lines, animal strains, software and databases described without an RRID |
| ML003 | rigor-statements | Rigor statements the paper never makes, such as randomisation, blinding, sample size, ethics, cell line authentication |

Accuracy has not been measured yet. The rules have automated tests and have
been tried on a small number of real papers, which is enough to find bugs but
not enough to quote precision or recall.

## In one minute

```bash
pip install git+https://github.com/harika9595/methods-lint.git
methods-lint update-data
methods-lint paper.docx
```
