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

Alpha. Three rules work:

| Rule | Name | Flags |
|---|---|---|
| ML001 | problematic-cell-line | Cell lines that Cellosaurus marks as misidentified or contaminated |
| ML002 | missing-rrid | Antibodies, cell lines, animal strains, software and databases described without an RRID |
| ML003 | rigor-statements | Rigor statements the paper never makes, such as randomisation, blinding, sample size, ethics, cell line authentication |

A first check on 30 hand-labelled papers found ML002 right in 92% of its
findings and ML003 in 76%, with too few ML001 findings to judge. The check is
small and has limits; see [evaluation](evaluation.md#results-so-far).

## In one minute

```bash
pip install --pre methods-lint
methods-lint update-data
methods-lint paper.docx
```
