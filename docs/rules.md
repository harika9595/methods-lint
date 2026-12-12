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
- Each cell line is reported once per document.

**What it does not do.** It does not flag cell lines that are fine, and it
does not check whether authentication or mycoplasma testing is reported.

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
CellProfiler, OriginPro, SAS, Stata, R, Image Lab, FACSDiva, CellQuest,
ModFit, Cytoscape, PyMOL, AutoDock, GROMACS, SnapGene, BioRender, CompuSyn,
Discovery Studio, PyRx, Schrödinger, UCSF Chimera, VMD, AMBER, Open Babel,
ChemDraw, LigPlot, Bioconductor, clusterProfiler, ggplot2, limma, DESeq2,
edgeR, Seurat.

**Databases and web tools recognised:** STRING, DAVID, STITCH, GeneCards,
SwissTargetPrediction, SwissADME, SwissDock, KEGG, UniProt, PubChem, DrugBank,
ChEMBL, BindingDB, Protein Data Bank, cBioPortal, GEPIA, UALCAN, Kaplan-Meier
Plotter, Human Protein Atlas, Gene Expression Omnibus, DisGeNET, OMIM,
Therapeutic Target Database, TCMSP, PharmMapper, Metascape, Enrichr, ShinyGO,
pkCSM, ProTox, Venny, CB-Dock.

To add a program, database or supplier, see
[CONTRIBUTING.md](../CONTRIBUTING.md); the lists live in
`src/methods_lint/rules/rrid.py`.

**What it does not do.**

- It does not check that an RRID is the correct one for the resource.
- It does not flag an antibody or cell line that is mentioned with no
  supplier, catalogue number or repository at all. Reporting that missing
  detail is the job of the planned ML003 rule.

## ML003: rigor-statements (planned)

Will report when the methods never mention randomisation, blinding,
sample-size calculation, sex of animals or subjects, ethics approval, or cell
line authentication and mycoplasma testing.
