# Changelog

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
