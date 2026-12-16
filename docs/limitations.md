# How it reads a paper, and its limits

## Steps

1. **Read the file.** Word files are read paragraph by paragraph, including
   tables. PDFs go through the PDF steps below. Text and Markdown files are
   read as they are.
2. **Find the methods section.** The tool looks for a heading such as
   "Methods", "Materials and Methods", "Experimental Section" or
   "STAR Methods", with or without numbering ("2.", "2 |", "II."), and takes
   the text up to the next main heading (Results, Discussion, References, ...).
3. **Split into sentences.** Abbreviations such as "Fig." and "et al." do not
   end a sentence. A citation number after a full stop ("...processes.47 The")
   does.
4. **Run the rules** on those sentences and report the findings in the order
   they appear in the text.

## Finding the methods section

- A paper can contain several methods headings. A structured abstract has its
  own short "Methods" paragraph. The longest section wins.
- A heading must be short and start with a capital letter or a number. This
  stops a word from a wrapped title ("... and computational / methods") from
  being read as a heading.
- A heading that comes before the abstract is ignored. Some journals print
  the article type ("METHODOLOGY") above the title, and it looks like a
  methods heading.
- A heading line that occurs three times or more is ignored. A table headed
  "Experimental model" can put the word "Experimental" alone on a line at the
  top of every page it runs over.
- If no heading is found, the whole document is checked, without the
  reference list, and the report says so.
- `--whole-document` checks everything except the reference list. Expect more
  findings from the introduction and results, where tools and cell lines are
  mentioned in passing.

Always read the `note:` line at the top of the report. It names the heading
that was used and the number of sentences checked, which is the quickest way
to see that the right part of the paper was read.

## PDFs

A PDF stores where characters sit on the page, not sentences, so text has to
be reconstructed.

- **Two extraction libraries.** pypdf is tried first because it follows the
  reading order of two-column pages well. In some layouts it drops the spaces
  between words ("EXPERIMENTALSECTION"). When the tool sees many run-together
  words, it switches to pdfminer, which keeps the spaces.
- **Line joining.** Lines broken by the page layout are joined back into
  sentences. A word split by a hyphen at a line end is put back together
  ("computa-" + "tional"). A hyphen before a capital or a digit is kept
  ("HEp-" + "2", "anti-" + "Bax").
- **Sub-headings** are kept on their own line, so that a title such as
  "Cell culture reagents and antibodies" is not read as part of the first
  sentence under it.
- **Extra spaces** from justified text are collapsed.

## Known limits

- **Sub-headings in PDFs.** A short sub-heading such as "Cell culture" or
  "Western blot analysis" is recognised by its shape (a short line that
  starts a paragraph, with no verb and no end punctuation) and kept apart
  from the text. A long sub-heading that wraps over two lines is not
  recognised and is glued to the start of the next sentence.
- **Figure captions, tables, page headers.** These sit between paragraphs in
  a PDF and end up inside the text that is checked.
- **Reading order.** In two-column PDFs a paragraph can land in the wrong
  place, occasionally outside the methods section.
- **Special characters.** Some PDFs split accented letters ("Schr€odinger").
  A few common cases are handled; others can cause a miss.
- **Scanned PDFs** contain images, not text, and cannot be read. The report
  says so when no text was found.
- **Documents that are not research papers.** Review articles, protocols and
  books usually have no methods heading, so the whole text is checked. ML001
  and ML002 can then flag cell lines and tools from work the document merely
  cites. ML003 is skipped in that case.
- **Language.** Only English is supported.
- **Lists are finite.** The RRID rule recognises a fixed list of suppliers,
  repositories, strains, programs and databases. A resource that is not on
  the list is not flagged.
- **Accuracy figures are preliminary.** Two labelled sets, of 30 and 80
  papers, have been scored (see [evaluation](evaluation.md#results-so-far)).
  Both were labelled by one person. ML001 was wrong more often than right.

When you have the Word file, use it. It avoids every PDF problem above.

## Privacy

The manuscript is read on your computer. The only network access is
`methods-lint update-data`, which downloads the public Cellosaurus file.
