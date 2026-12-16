# Rules

Each rule is deterministic: the same text always gives the same findings. The
rules prefer missing a problem to raising a false alarm, because a noisy
report stops being read.

## ML001: problematic-cell-line

**What it flags.** A cell line named in the text that Cellosaurus marks with
"Problematic cell line", meaning it is misidentified, contaminated or
otherwise not what its name suggests. Well-known examples are HEp-2, KB and
Chang Liver, which are HeLa derivatives.

**Why it matters.** Results obtained in a misidentified line are attributed
to the wrong tissue or disease.

**How to fix a finding.** Open the Cellosaurus entry given in the finding,
read the note, authenticate your stock (for example by STR profiling), and
either replace the line or state its true identity in the manuscript.

**How it decides.**

- Names and synonyms are compared ignoring case, spaces and punctuation, so
  `Hep2`, `HEp 2` and `HEp-2` are the same name.
- A match must contain a capital letter. The verb "wish" and the words
  "be an" are never flagged.
- A number followed by a unit is not a cell line: "24 h" is not the line
  `24H`.
- A space in the text is accepted only where the name has a separator:
  `Hep 2` fits `HEp-2`, but `be an` does not fit `BEAN`.
- Very short names (three characters or fewer, such as `KB`) are flagged only
  when directly followed by `cells` or `cell line`, as in "KB cells".
- Other short or purely alphabetic names (`WISH`, `Chang`) need a
  cell-culture word (`cells`, `cell line`, `monolayers`, `ATCC`, ...) within
  60 characters.
- A name followed by "et al." is a surname ("Chang et al."), and a short
  name followed by "Cell Imaging System", "cell sorter" and the like is part
  of an instrument's name. Neither is flagged.
- Each cell line is reported once per document.
- Severity follows the Cellosaurus note. Contaminated or misidentified lines
  are a `warning`. Lines noted as misclassified (HepG2, for example), or as
  only possibly or partially affected, are `info`.

**What it does not do.** It does not flag cell lines that are fine, and it
does not check whether authentication or mycoplasma testing is reported. It
does not run on a review article, which names cell lines that other people
used; the report says the rule was skipped.

**Needs.** The Cellosaurus index built by `methods-lint update-data`. Without
it the rule is skipped and the report says so.

## ML002: missing-rrid

**What it flags.** A research resource that is described specifically enough
to be identified, but without a Research Resource Identifier (RRID).

**Why it matters.** A supplier and catalogue number can change or be
discontinued. An RRID is a stable identifier that lets another lab find
exactly the same antibody, cell line, animal strain or software.

**How to fix a finding.** Look the resource up and add the identifier in
parentheses after it, for example `(RRID:AB_...)`.

| Resource | Where to look |
|---|---|
| Antibodies | https://www.antibodyregistry.org |
| Cell lines | https://www.cellosaurus.org |
| Animal strains, software, databases | https://rrid.site |

**How it decides.** A resource is flagged only when the sentence shows that a
specific resource is being described and no RRID of the right kind is present.

| Kind | Flagged when | Not flagged |
|---|---|---|
| Antibody | An antibody is named (`anti-...`, `antibody`, `mAb`) and its description gives a supplier or a catalogue number | Effect words such as `anti-inflammatory`, `anti-cancer`, `anti-infection`; generic sentences such as "secondary antibodies were incubated for 1 h" |
| Cell line | Cells are mentioned together with a repository (ATCC, DSMZ, ECACC, JCRB, NCCS, ...) | Cells mentioned with no source |
| Animal strain | A strain (BALB/c, C57BL/6, Wistar, Sprague-Dawley, ...) is mentioned together with a supplier | Animals mentioned with no strain or no supplier |
| Software | A program on the list below is named and none of its mentions in the document has an RRID | Programs not on the list |
| Database or web tool | A database on the list below is named and none of its mentions has an RRID | An accession citation such as `UniProt: P12345` |

Details:

- Each antibody is judged on its own description. In "anti-A (Abcam, ab1)
  and anti-B (Abcam, ab2, RRID:AB_2)", only anti-A is flagged.
- Each program or database is reported once per document, at its first
  mention.
- Not every program or database has an RRID. The finding asks you to check.

**Software recognised:** GraphPad Prism, ImageJ, Fiji, FlowJo, SPSS, MATLAB,
CellProfiler, OriginPro, SAS, Stata, R, Image Lab, Image-Pro Plus, FACSDiva, CellQuest,
ModFit, Cytoscape, PyMOL, AutoDock, GROMACS, SnapGene, BioRender, CompuSyn,
Discovery Studio, PyRx, Schrödinger, UCSF Chimera, VMD, AMBER, Open Babel,
ChemDraw, LigPlot, Bioconductor, clusterProfiler, ggplot2, limma, DESeq2,
edgeR, Seurat, sva, ESPript, Spectronaut, SoftWoRx, Adobe Illustrator, CorelDRAW.

**Databases and web tools recognised:** STRING, DAVID, STITCH, GeneCards,
SwissTargetPrediction, SwissADME, SwissDock, KEGG, UniProt, PubChem, DrugBank,
ChEMBL, BindingDB, Protein Data Bank, cBioPortal, GEPIA, UALCAN, Kaplan-Meier
Plotter, Human Protein Atlas, Gene Expression Omnibus, DisGeNET, OMIM,
Therapeutic Target Database, TCMSP, PharmMapper, Metascape, Enrichr, ShinyGO,
pkCSM, ProTox, Venny, CB-Dock, admetSAR, DrugCentral, MSigDB.

To add a program, database or supplier, see
[CONTRIBUTING.md](../CONTRIBUTING.md); the lists live in
`src/methods_lint/rules/rrid.py`.

**What it does not do.**

- It does not check that an RRID is the correct one for the resource.
- It does not flag an antibody or cell line that is mentioned with no
  supplier, catalogue number or repository at all. That missing detail is
  not checked yet.
- In a review article, a fragment with no verb ("PubChem, GeneCards, STRING,
  GO, KEGG") is taken to be a cell of a summary table and is not read for
  programs and databases.
- A bacterial or fungal strain from a culture collection is not a cell line
  and is not flagged.

## ML003: rigor-statements

**What it flags.** Statements about rigor that the paper never makes. Unlike
the other rules, it reports what is absent.

**Why it matters.** Without these statements a reader cannot judge the risk
of bias (was allocation random, were assessors blinded), the basis of the
group sizes, or whether the cells and approvals were in order.

**How it decides.** It works in two steps.

1. *What kind of study is it?* Judged from the methods section only, so that
   animals or patients mentioned in the introduction do not count.
2. *Is each required statement made anywhere in the paper?* Judged from the
   whole paper without the reference list, because ethics statements often
   sit in their own section at the end.

| Study type | Recognised by, for example | Statements looked for |
|---|---|---|
| Animal experiments | "rats were obtained", "female BALB/c mice", "mice (n = 6)", "animal experiments" | Randomisation, blinding, how the sample size was decided, sex, ethical approval |
| Human participants or samples | "patients were recruited", "informed consent", "samples were collected from patients" | Ethical approval, informed consent |
| Cell culture | "cells were cultured", "cell line", "maintained in DMEM" | Cell line authentication, mycoplasma testing |

Details:

- A statement counts whether it is positive or negative. "Animals were not
  randomised" is a report, and reporting is what is checked.
- Randomisation must refer to animals, groups or participants (or embryos,
  larvae, litters, cages or tanks). "Five random fields were imaged" does not
  count.
- Animal words that are not experiments are ignored: "goat anti-rabbit IgG",
  "mouse monoclonal", "rat tail collagen".
- A paper with no animals, people or cultures in its methods gets no ML003
  findings.
- The work must be the authors' own. These do not count as evidence of a
  study: a sentence that reports other people's studies ("animal studies
  reveal that ..."), a table read out of a PDF, and a sentence about
  predicting an effect in cell lines.
- "Patients were included" or "were followed" counts as a study with
  participants only when the methods do not mention a registry or a public
  dataset. "Recruited", "enrolled" and "informed consent" always count.
- Each finding quotes the sentence that showed the study type, so you can
  see why the rule applied.

**How to fix a finding.** Add the statement to the methods. For animal work
the suggestions point to the matching ARRIVE 2.0 items.

**What it does not do.**

- It checks that a topic is mentioned, not that the statement is adequate.
  "Mice were randomly divided" satisfies it without a method being given.
- Authentication is asked for whenever cell culture is described. For
  primary cells it does not apply in the same way; treat that finding as a
  prompt.
- A paper that states "No animals were used" is not treated as an animal
  study, and a database or dataset about cell lines (CCLE, DrugCombDB) is
  not treated as cell culture.
- The sex of the animals is not asked for when the methods describe only
  embryos or larvae.
- A review article is not checked. A paper is taken to be a review when its
  first page carries the label "REVIEW", when its abstract says so ("the aim
  of this review", "systematic review", "meta-analysis"), or when its methods
  describe a search of the literature (PubMed, Scopus, "search strategy",
  PRISMA). The report says the rule was skipped.
- If no methods section is found, the rule does not run and the report says
  it was skipped. Without a methods section the kind of study cannot be
  judged reliably: review articles describe other people's animals and cells.
- With `--whole-document`, the study type is judged from the whole text, so
  animals or cells mentioned in the introduction can trigger it.
