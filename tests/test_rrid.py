import pytest

from methods_lint.extract import split_sentences
from methods_lint.model import Document
from methods_lint.rules.rrid import MissingRRID


def lint(text):
    doc = Document(source="test", text=text, sentences=split_sentences(text))
    return MissingRRID().check(doc)


@pytest.mark.parametrize(
    "text, expected",
    [
        # antibodies: a named antibody plus a supplier or catalogue number
        ("Membranes were probed with anti-β-actin (Abcam, ab8227).", "Antibody"),
        ("Primary antibodies against Bax (Cell Signaling Technology, #2772) were used.", "Antibodies listed"),
        ("Sections were stained with anti-Ki67 antibody (cat. no. 9129).", "Antibody"),
        ("HRP-conjugated anti-rabbit IgG was purchased from Santa Cruz.", "Antibody"),
        # cell lines: a repository named in the same sentence
        ("MCF-7 cells were obtained from ATCC.", "Cell line"),
        ("4T1 cells were procured from the National Centre for Cell Science, Pune.", "Cell line"),
        # animals: strain plus supplier
        ("Female BALB/c mice were purchased from Charles River.", "Animal strain"),
        # software
        ("Data were analysed with GraphPad Prism 9.", "GraphPad Prism"),
        ("Band intensity was quantified in ImageJ.", "ImageJ"),
        ("Statistics were computed in R version 4.3.1.", "(R)"),
        ("Flow data were analysed using FlowJo v10.", "FlowJo"),
        ("Images were processed using ImagePro Plus (Media Cybernetics).", "Image-Pro Plus"),
    ],
)
def test_flags_missing_rrid(text, expected):
    findings = lint(text)
    assert len(findings) == 1, [f.message for f in findings]
    finding = findings[0]
    assert finding.rule_id == "ML002"
    assert expected in finding.message
    assert finding.sentence == text
    assert 0 <= finding.start < finding.end <= len(text)


@pytest.mark.parametrize(
    "text",
    [
        # RRID present
        "Membranes were probed with anti-β-actin (Abcam, ab8227, RRID:AB_0000000).",
        "MCF-7 cells (RRID:CVCL_0031) were obtained from ATCC.",
        "Female BALB/c mice (RRID:IMSR_CRL:000) were purchased from Charles River.",
        "Data were analysed with GraphPad Prism 9 (RRID:SCR_002798).",
        # effects, not reagents
        "The compound showed anti-inflammatory and anti-cancer activity (Sigma).",
        "Slides were mounted in anti-fade medium (Invitrogen, cat. no. P36930).",
        "A dental implant for Anti-Infection and enhanced osteoimmunomodulation (Merck).",
        "The hydrogel showed anti-adhesion and anti-aging effects (Sigma, cat. no. 12345).",
        # generic mentions with nothing identifiable
        "Secondary antibodies were incubated for 1 h at room temperature.",
        "Cells were seeded at 5000 cells per well in 96-well plates.",
        "Mice were housed under a 12 h light/dark cycle.",
        "DMEM was purchased from Sigma (cat. no. D5796).",
        # look-alikes
        "The R group was varied across the series.",
        "The origin of the signal was unclear.",
        "Prism-shaped crystals were obtained.",
    ],
)
def test_ignores(text):
    assert lint(text) == [], [f.message for f in lint(text)]


def test_software_reported_once_and_cleared_by_any_rrid_mention():
    repeated = "Images were processed in ImageJ. Counts were also made in ImageJ."
    assert len(lint(repeated)) == 1

    identified_later = (
        "Images were processed in ImageJ. "
        "ImageJ (RRID:SCR_003070) was also used for counting."
    )
    assert lint(identified_later) == []


def test_one_sentence_can_hold_several_kinds():
    text = (
        "HeLa cells from ATCC were stained with anti-tubulin (Abcam, ab6046) "
        "and analysed in FlowJo."
    )
    kinds = sorted(f.message.split(" (")[0] for f in lint(text))
    assert kinds == ["Antibody", "Cell line source", "Software"]


def test_each_antibody_is_judged_on_its_own_description():
    text = (
        "Membranes were incubated with anti-Bax (Cell Signaling Technology, #2772) "
        "and anti-β-actin (Abcam, ab8227, RRID:AB_0000000) antibodies."
    )
    findings = lint(text)
    assert [f.message for f in findings] == ["Antibody (anti-Bax) described without an RRID."]

    both = "We used anti-Bax (Abcam, ab32503) and anti-Bcl-2 (Abcam, ab182858)."
    assert [f.message for f in lint(both)] == [
        "Antibodies (anti-Bax, anti-Bcl-2) described without an RRID."
    ]


def test_supplier_before_antibody_is_still_flagged():
    assert len(lint("The Abcam anti-GAPDH reagent was diluted 1:1000.")) == 1


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Targets were retrieved from GeneCards and SwissTargetPrediction.", ["GeneCards", "SwissTargetPrediction"]),
        ("The PPI network was built in the STRING database (v11.5).", ["STRING"]),
        ("Enrichment was performed with DAVID (v6.8) using KEGG pathways.", ["DAVID", "KEGG"]),
        ("The PPI network was obtained from the String database V11.5 (https://string-db.org/).", ["STRING"]),
        ("Docking was run in PyRx and poses were viewed in Discovery Studio.", ["Discovery Studio", "PyRx"]),
        ("Structures were downloaded from the Protein Data Bank and PubChem.", ["Protein Data Bank", "PubChem"]),
        ("Ligands were prepared with the LigPrep module of Schr€odinger (Release 2020-4).", ["Schrödinger"]),
    ],
)
def test_flags_bioinformatics_tools_and_databases(text, expected):
    names = sorted(f.message.split("(")[1].split(")")[0] for f in lint(text))
    assert names == sorted(expected)


@pytest.mark.parametrize(
    "text",
    [
        "A string of amino acids was aligned.",
        "The method of David et al. was followed.",
        "Samples were stored in amber vials.",
        "The STRING database (RRID:SCR_000000) was queried.",
        "The proteins include POLK (UniProt: A0A0G2K4L7) and TACR2 (UniProt ID P21452).",
    ],
)
def test_database_lookalikes_are_ignored(text):
    assert lint(text) == [], [f.message for f in lint(text)]


def test_antibody_word_in_a_subheading_is_not_flagged():
    text = (
        "Cell culture reagents and antibodies\n"
        "Human breast cancer cell line MCF-7 was cultured in DMEM (Invitrogen Corporation)."
    )
    assert lint(text) == []


# --- Cases found by labelling real papers (December 2026) -------------------


def test_antibody_list_with_one_supplier_at_the_end_is_reported_whole():
    text = (
        "Anti-AIF (113306), anti-BAX (109683), anti-histone (122148) and z-VAD-FMK "
        "were purchased from GeneTex; anti-caspase-8 (ab138485), antibeclin 1 "
        "(ab62557) and anti-P62 (ab155686) were purchased from Abcam."
    )
    messages = [f.message for f in lint(text)]
    assert messages == [
        "Antibodies (Anti-AIF, anti-BAX, anti-histone, anti-caspase-8, antibeclin, "
        "anti-P62) described without an RRID."
    ]


def test_antibody_written_without_a_hyphen_after_a_host_species():
    text = (
        "The primary antibodies were rabbit anti-HMGB1 (1:500, Proteintech) and "
        "mouse antiglial fibrillary acidic protein (GFAP, 1:2000, Sigma-Aldrich)."
    )
    messages = [f.message for f in lint(text)]
    assert messages == ["Antibodies (anti-HMGB1, antiglial) described without an RRID."]


def test_named_antibody_is_reported_by_name_not_as_antibody():
    text = (
        "The cells were stained with the following primary antibodies: rabbit "
        "anti-RAGE antibody (1:200, Proteintech) and rat anti-F4/80 (1:200, Bio-Rad)."
    )
    messages = [f.message for f in lint(text)]
    assert messages == ["Antibodies (anti-RAGE, anti-F4/80) described without an RRID."]


@pytest.mark.parametrize(
    "text",
    [
        "An antimicrobial coating (Sigma, cat. no. 12345) was applied.",
        "The anticoagulant heparin was purchased from Sigma-Aldrich.",
        "Antibiotics (Thermo Fisher, cat. no. 15140122) were added to the medium.",
    ],
)
def test_adjectives_without_a_hyphen_are_not_antibodies(text):
    assert not any("ntibod" in f.message for f in lint(text))


def test_cellosaurus_accession_counts_as_an_identifier():
    text = (
        "SK-Hep-1 cells (CVCL_0525) were purchased from the Cell Bank of the "
        "Chinese Academy of Sciences (Shanghai, China)."
    )
    assert lint(text) == []


@pytest.mark.parametrize(
    "text",
    [
        "GPA (CAS No. 27741-01-1; PubChem CID 443354) is an iridoid glycoside.",
        "We evaluated ECFP4, PubChem Fingerprint and MACCS keys for prediction.",
        "Parameters were taken from the AMBER99SB-ILDN force field.",
        "The AMBER14 force field was applied to the protein.",
    ],
)
def test_names_that_are_not_the_database_or_program(text):
    assert lint(text) == []


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Structures were downloaded from the PubChem database.", "PubChem"),
        ("Simulations were run with the AMBER 18 package.", "AMBER"),
        ("Trajectories were analysed with AmberTools.", "AMBER"),
    ],
)
def test_the_database_or_program_itself_is_still_reported(text, expected):
    assert any(expected in f.message for f in lint(text))


def test_a_flattened_table_is_not_read_as_a_sentence():
    row = "Capsaicin Chili peppers Anti-lipogenic in HepG2 cells obtained from ATCC (144) "
    table = "Compounds Source Effects Mechanism References " + row * 12
    assert len(table) > 700
    assert lint(table + "Data were plotted in GraphPad Prism 9.") == []
    bullets = (
        "Mus musculus n = 10 per group \u2022 \u2193 Tumor growth \u2022 \u2191 Bone marrow "
        "\u2022 anti-Bax (Abcam, ab32503) (Hsu et al. 1997)"
    )
    assert lint(bullets) == []


@pytest.mark.parametrize(
    "text, expected",
    [
        ("DEGs were identified via the R \u201climma\u201d package.", "limma"),
        ("Kaplan-Meier analysis was performed via the survminer package.", "survminer"),
        ("CTD descriptors were computed with the PyProtein module of PyBioMed.", "PyBioMed"),
        ("Fluorescence was quantified using ImageJ software (NIH) and zeiss zen software.", "(ZEN)"),
        ("Images were processed in ZEN blue 3.1.", "(ZEN)"),
        ("Enrichment analysis of Gene Ontology (GO) terms was conducted.", "Gene Ontology"),
        ("RNA-seq data were obtained from The Cancer Genome Atlas (TCGA).", "The Cancer Genome Atlas"),
        ("Expression data were downloaded from TCGA.", "The Cancer Genome Atlas"),
        ("Toxicity was assessed using ProTox 3.0 and ADMELab3.0.", "ADMETlab"),
        ("ADMET properties were predicted with ADMETlab 2.0.", "ADMETlab"),
        ("Sequence indexes in the PDB were aligned with those used in training.", "Protein Data Bank"),
    ],
)
def test_tools_missed_in_the_first_labelled_sample(text, expected):
    assert any(expected in f.message for f in lint(text))


@pytest.mark.parametrize(
    "text",
    [
        "The PDB ID of EGFR is 1M17.",
        "Ligands were saved in the PDB format.",
        "A zen garden was not involved.",
    ],
)
def test_words_that_only_look_like_those_tools(text):
    assert lint(text) == []


def messages(text, **kwargs):
    doc = Document(source="test", text=text, sentences=split_sentences(text), **kwargs)
    return [f.message for f in MissingRRID().check(doc)]


@pytest.mark.parametrize(
    "text",
    [
        # the word "antibodies" in a washing step; the supplier is the cytometer's
        "After the removal of unbound antibodies by extensive washing, the fluorescence "
        "was measured by a flow cytometer (BD Biosciences, San Jose, CA).",
        # a staining procedure; the catalogue number belongs to a blocking reagent
        "For antibody staining, cells were incubated with Fc block (BioLegend, 422302) "
        "and then incubated with antibodies in ice-cold buffer.",
    ],
)
def test_the_bare_word_antibody_needs_a_description(text):
    assert not any("ntibod" in m for m in messages(text))


@pytest.mark.parametrize(
    "text",
    [
        "Cells were analysed with the following antibody and stain panel: CD3-BV510 "
        "(BioLegend, 317332) and CD31-PE-Cy7 (BioLegend, 303118).",
        "Monoclonal antibodies to DUSP1, phospho-JNK and JNK were purchased from Santa Cruz Biotechnology.",
        "The antibodies included ACSL4 (22401-1-AP, Proteintech, 1:8000) and GPX4 (30388-1-AP, Proteintech).",
        "The secondary antibody Alexafluor 488 was from Invitrogen (Carlsbad, CA).",
        "SLC7A11 (1:200, HA) and ETS2 (1:200, Proteintech) primary antibodies were diluted in 3% BSA.",
        "Proteins were measured using p44/42 MAPK (Cell Signaling Technology, 9102) rabbit mAb.",
    ],
)
def test_lists_of_antibodies_named_by_target_are_flagged(text):
    assert messages(text) == ["Antibodies listed without an RRID."]


@pytest.mark.parametrize(
    "text",
    [
        # ATCC inside the name of a standard
        "The COS-7 cell line was authenticated by STR profiling (ANSI/ATCC ASN-0002-2011).",
        # a bacterial strain is not a cell line
        "Staphylococcus aureus cells (ATCC; 25,923) were incubated in tryptic soy broth.",
    ],
)
def test_standards_and_bacterial_strains_are_not_cell_line_sources(text):
    assert messages(text) == []


def test_cell_line_source_beside_a_standard_is_still_flagged():
    text = "COS-7 cells were obtained from ATCC and authenticated (ANSI/ATCC ASN-0002-2011)."
    assert messages(text) == ["Cell line source (ATCC) given without an RRID."]


@pytest.mark.parametrize(
    "text, name",
    [
        ("The graphic was prepared on the ESPript 3.0 server.", "ESPript"),
        ("Data were searched using Spectronaut (v.18.7; Biognosys).", "Spectronaut"),
        ("Images were deconvoluted using SoftWorx (Applied Precision).", "SoftWoRx"),
        ("Illustrations were created using Adobe Illustrator 26.0.2.", "Adobe Illustrator"),
        ("Figures were assembled in CorelDraw Graphics Suite 2023.", "CorelDRAW"),
        ("ADME properties were predicted with the admetSAR 2.0 server.", "admetSAR"),
        ("Targets were taken from DrugCentral (Ursu et al., 2017).", "DrugCentral"),
        ("Batch effects were removed with the “Sva” package in R.", "sva"),
        ("Gene sets were taken from the MsigDB database.", "MSigDB"),
        ("SMILES were uploaded to the “Swiss-Target Prediction” server.", "SwissTargetPrediction"),
        ("The Swiss-ADME web tool was used.", "SwissADME"),
        ("Docking was inspected in UCSF CHIMERA (version 1.16).", "UCSF Chimera"),
        ("Enrichment was run with the R package clusterProfile.", "clusterProfiler"),
        ("Enrichment profiling for gene ontology (GO) terms was performed.", "Gene Ontology"),
        ("Renderings were generated with discovery studio.", "Discovery Studio"),
    ],
)
def test_more_tools_and_spellings_are_recognised(text, name):
    assert any(f"({name})" in m for m in messages(text)), messages(text)


def test_imagej_fiji_is_one_program():
    assert messages("Images were processed using ImageJ Fiji (https://fiji.sc/).") == [
        "Software (Fiji) named without an RRID."
    ]
    assert messages("Images were processed using Fiji (ImageJ).") == [
        "Software (Fiji) named without an RRID."
    ]
    assert messages("Band intensity was measured with ImageJ.") == [
        "Software (ImageJ) named without an RRID."
    ]


def test_table_cells_in_a_review_are_not_the_authors_tools():
    text = (
        "PubChem, GeneCards, STRING, TCMSP, Cytoscape, GO, KEGG. "
        "Molecular docking (AutoDock); MD simulation. "
        "The meta-analysis was performed using Meta-DiSc 1.4."
    )
    assert messages(text, is_review=True) == ["Software (Meta-DiSc) named without an RRID."]
    # in a research paper the same fragments are still read
    assert len(messages(text)) > 1
