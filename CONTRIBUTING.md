# Contributing

## Add a rule

1. Create `src/methods_lint/rules/<your_rule>.py`:

   ```python
   from typing import List

   from ..model import Document, Finding
   from .base import Rule, register


   @register
   class MyRule(Rule):
       id = "ML0xx"                 # next free number
       name = "short-kebab-name"
       description = "One sentence saying what it flags."

       def check(self, doc: Document) -> List[Finding]:
           findings = []
           for sentence in doc.sentences:
               if "something" in sentence.text:
                   findings.append(
                       self.finding(
                           "What is wrong.",
                           sentence=sentence.text,
                           start=sentence.start,
                           end=sentence.end,
                           suggestion="How to fix it.",
                       )
                   )
           return findings
   ```

2. Import the module in `src/methods_lint/rules/__init__.py`.
3. Add `tests/test_<your_rule>.py` with at least:
   - sentences the rule must flag, and
   - near-miss sentences it must not flag.
4. Add a row to the rule table in `README.md`.

A rule that needs reference data should override `available()` and return
`(False, reason)` when the data is missing, so the run continues and the
report says the rule was skipped.

## Ground rules

- Every rule is deterministic and runs offline.
- A false positive costs more than a miss: authors stop reading a noisy
  report. When in doubt, require more context before flagging.
- Report the sentence that triggered the finding.

## Run the tests

```bash
pip install -e ".[dev]"
pytest
```
