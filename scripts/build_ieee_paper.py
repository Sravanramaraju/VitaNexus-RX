from pathlib import Path
import docx
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

DOCS_DIR = Path(__file__).resolve().parents[1] / "docs"


def set_cell_shading(cell, fill_hex):
    properties = cell._tc.get_or_add_tcPr()
    shading = properties.find(qn("w:shd"))
    if shading is None:
        shading = OxmlElement("w:shd")
        properties.append(shading)
    shading.set(qn("w:fill"), fill_hex)


def set_cell_margins(cell, top=70, start=90, bottom=70, end=90):
    properties = cell._tc.get_or_add_tcPr()
    margins = properties.first_child_found_in("w:tcMar")
    if margins is None:
        margins = OxmlElement("w:tcMar")
        properties.append(margins)
    for edge, value in (("top", top), ("start", start), ("bottom", bottom), ("end", end)):
        element = margins.find(qn(f"w:{edge}"))
        if element is None:
            element = OxmlElement(f"w:{edge}")
            margins.append(element)
        element.set(qn("w:w"), str(value))
        element.set(qn("w:type"), "dxa")


def set_table_borders(table, color="D3D3D3"):
    tblPr = table._tbl.tblPr
    borders = tblPr.first_child_found_in("w:tblBorders")
    if borders is None:
        borders = OxmlElement("w:tblBorders")
        tblPr.append(borders)
    for border_name in ["top", "left", "bottom", "right", "insideH"]:
        border = OxmlElement(f"w:{border_name}")
        border.set(qn("w:val"), "single")
        border.set(qn("w:sz"), "4")
        border.set(qn("w:space"), "0")
        border.set(qn("w:color"), color)
        borders.append(border)
    insideV = OxmlElement("w:insideV")
    insideV.set(qn("w:val"), "none")
    borders.append(insideV)


def format_cell(cell, text, bold=False, italic=False, font_size=7.8, color=(0, 0, 0), align=WD_ALIGN_PARAGRAPH.LEFT):
    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
    p = cell.paragraphs[0]
    p.alignment = align
    p.paragraph_format.space_before = Pt(1)
    p.paragraph_format.space_after = Pt(1)
    p.paragraph_format.line_spacing = 1.05
    run = p.add_run(text)
    run.font.name = "Times New Roman"
    run.font.size = Pt(font_size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = RGBColor(*color)


def build_paper():
    doc = docx.Document()

    normal_style = doc.styles["Normal"]
    normal_style.font.name = "Times New Roman"
    normal_style.font.size = Pt(10)
    normal_style.font.color.rgb = RGBColor(0, 0, 0)

    # SECTION 0: Single-Column Title & Author Header (Standard IEEE two-column front matter)
    sec0 = doc.sections[0]
    sec0.page_width = Inches(8.5)
    sec0.page_height = Inches(11.0)
    sec0.top_margin = Inches(0.75)
    sec0.bottom_margin = Inches(0.75)
    sec0.left_margin = Inches(0.65)
    sec0.right_margin = Inches(0.65)

    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title.paragraph_format.space_before = Pt(0)
    p_title.paragraph_format.space_after = Pt(8)
    r_title = p_title.add_run(
        "VitaNexus-RX: An Evidence-Bounded Clinical Decision Support System for Safety-Aware Same-Indication Alternative Recommendation"
    )
    r_title.font.name = "Times New Roman"
    r_title.font.size = Pt(21)
    r_title.font.bold = True

    p_author = doc.add_paragraph()
    p_author.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_author.paragraph_format.space_before = Pt(0)
    p_author.paragraph_format.space_after = Pt(10)

    r_name = p_author.add_run(
        "Ramaraju Naga Eswara Sravan, Rajana Ashok, Yadala Hari Prasad, Salimetti Lokesh\n"
    )
    r_name.font.name = "Times New Roman"
    r_name.font.size = Pt(10.5)
    r_name.font.bold = True

    r_affil = p_author.add_run(
        "Department of Computer Science and Engineering\n"
        "Vignan's Lara Institute of Technology and Science\n"
        "Guntur, India\n"
        "sravantatikonda123@gmail.com"
    )
    r_affil.font.name = "Times New Roman"
    r_affil.font.size = Pt(9.5)

    # SECTION 1: Two-Column Body (Abstract + Index Terms at top of left column per IEEE style)
    sec1 = doc.add_section(docx.enum.section.WD_SECTION.CONTINUOUS)
    sec1.page_width = Inches(8.5)
    sec1.page_height = Inches(11.0)
    sec1.top_margin = Inches(0.75)
    sec1.bottom_margin = Inches(0.75)
    sec1.left_margin = Inches(0.65)
    sec1.right_margin = Inches(0.65)

    sectPr1 = sec1._sectPr
    cols = sectPr1.xpath("./w:cols")
    if cols:
        cols[0].set(qn("w:num"), "2")
        cols[0].set(qn("w:space"), "300")
    else:
        col_elem = OxmlElement("w:cols")
        col_elem.set(qn("w:num"), "2")
        col_elem.set(qn("w:space"), "300")
        sectPr1.append(col_elem)

    # Abstract
    p_abs = doc.add_paragraph()
    p_abs.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p_abs.paragraph_format.space_before = Pt(2)
    p_abs.paragraph_format.space_after = Pt(4)
    p_abs.paragraph_format.line_spacing = 1.05

    r_abs_bold = p_abs.add_run("Abstract—")
    r_abs_bold.font.name = "Times New Roman"
    r_abs_bold.font.size = Pt(9)
    r_abs_bold.font.bold = True

    r_abs_text = p_abs.add_run(
        "VitaNexus-RX is an implemented clinical decision support system that couples curated pharmacological safety registries "
        "with calibrated machine learning to support structured clinician review of same-indication alternative medications. "
        "At consultation intake, candidate drugs and active medicines are checked against DDInter 2.0 (130,246 interactions), "
        "while resolvable comorbidities are evaluated against DrugCentral (27,730 drug-disease and 12,019 indication links after "
        "correcting upstream struct_id join provenance). The runtime strictly separates a completed negative lookup from an "
        "unresolved or failed lookup. To reconcile disparate naming schemes across clinical databases, Indian branded "
        "formularies (7,465 products), and frozen FDA Adverse Event Reporting System (FAERS) vocabularies without retraining, a "
        "pre-inference seven-level terminology bridge resolves combination products, systemic salts, MedDRA inversions, "
        "orthographic variants, and unique DrugCentral synonyms, boosting vocabulary recall across DrugCentral indications "
        "(15.39% to 19.29%) and Indian generic formulations (36.35% to 44.58%, or 46.68% to 55.78% brand-weighted). Its primary "
        "learned engine is an isotonic-calibrated LightGBM model trained on 4,910,268 FAERS reports (2022Q1–2025Q2) to classify "
        "report-level serious outcomes, paired with 20 CASEID-bootstrap replicas and split conformal sets. Candidates with major "
        "interactions or high disease contraindications are excluded prior to ML scoring; eligible alternatives follow a deterministic "
        "50/30/20 composite risk policy. On an untouched 2026Q1–Q2 holdout of 696,604 reports, LightGBM achieved AUROC 0.8177, "
        "AUPRC 0.8212, F1 0.7823, sensitivity 90.18%, specificity 54.04%, Brier score 0.1743, and ECE 0.0358, alongside a "
        "supplementary epoch-20 heterogeneous graph neural network (HGNN) validation micro-AUPRC of 0.1560. This study documents "
        "system architecture, evidence contracts, and artifact evaluations without claiming clinical efficacy or patient-incidence prediction."
    )
    r_abs_text.font.name = "Times New Roman"
    r_abs_text.font.size = Pt(9)

    # Index Terms
    p_terms = doc.add_paragraph()
    p_terms.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p_terms.paragraph_format.space_before = Pt(2)
    p_terms.paragraph_format.space_after = Pt(8)
    p_terms.paragraph_format.line_spacing = 1.05

    r_terms_bold = p_terms.add_run("Index Terms—")
    r_terms_bold.font.name = "Times New Roman"
    r_terms_bold.font.size = Pt(9)
    r_terms_bold.font.bold = True

    r_terms_text = p_terms.add_run(
        "clinical decision support, conformal prediction, DDInter, DrugCentral, FAERS, heterogeneous graph neural network, "
        "LightGBM, medication recommendation, terminology resolution."
    )
    r_terms_text.font.name = "Times New Roman"
    r_terms_text.font.size = Pt(9)
    r_terms_text.font.italic = True

    def add_h1(text):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(10)
        p.paragraph_format.space_after = Pt(4)
        p.paragraph_format.keep_with_next = True
        run = p.add_run(text)
        run.font.name = "Times New Roman"
        run.font.size = Pt(10)
        run.font.bold = True
        return p

    def add_h2(text):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before = Pt(7)
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.keep_with_next = True
        run = p.add_run(text)
        run.font.name = "Times New Roman"
        run.font.size = Pt(9.5)
        run.font.italic = True
        run.font.bold = True
        return p

    def add_p(text):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(3.5)
        p.paragraph_format.line_spacing = 1.05
        run = p.add_run(text)
        run.font.name = "Times New Roman"
        run.font.size = Pt(9.5)
        return p

    def add_equation(expr_text, eq_num):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        p.paragraph_format.space_before = Pt(3)
        p.paragraph_format.space_after = Pt(4)
        p.paragraph_format.tab_stops.add_tab_stop(Inches(1.70), WD_TAB_ALIGNMENT.CENTER)
        p.paragraph_format.tab_stops.add_tab_stop(Inches(3.40), WD_TAB_ALIGNMENT.RIGHT)
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        r1 = p.add_run(f"\t{expr_text}\t({eq_num})")
        r1.font.name = "Times New Roman"
        r1.font.size = Pt(9.0)
        r1.font.italic = False
        return p

    def add_figure(img_path, caption_text, width_in=3.45):
        if Path(img_path).exists():
            p_img = doc.add_paragraph()
            p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p_img.paragraph_format.space_before = Pt(5)
            p_img.paragraph_format.space_after = Pt(2)
            p_img.paragraph_format.keep_with_next = True
            run_img = p_img.add_run()
            run_img.add_picture(str(img_path), width=Inches(width_in))

            p_cap = doc.add_paragraph()
            p_cap.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            p_cap.paragraph_format.space_before = Pt(1.5)
            p_cap.paragraph_format.space_after = Pt(6)

            parts = caption_text.split(".", 1)
            r_bold = p_cap.add_run(parts[0] + ".")
            r_bold.font.name = "Times New Roman"
            r_bold.font.size = Pt(8.5)
            r_bold.font.bold = True

            if len(parts) > 1:
                r_desc = p_cap.add_run(parts[1])
                r_desc.font.name = "Times New Roman"
                r_desc.font.size = Pt(8.5)

    def add_table_caption(table_num, title_text):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(7)
        p.paragraph_format.space_after = Pt(3)
        p.paragraph_format.keep_with_next = True

        r_num = p.add_run(f"TABLE {table_num}\n")
        r_num.font.name = "Times New Roman"
        r_num.font.size = Pt(8.5)
        r_num.font.bold = True

        r_title = p.add_run(title_text.upper())
        r_title.font.name = "Times New Roman"
        r_title.font.size = Pt(8.0)

    def populate_table(headers, rows_data, center_cols=(1,), highlight_row=None):
        tbl = doc.add_table(rows=len(rows_data) + 1, cols=len(headers))
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        set_table_borders(tbl)
        for j, h in enumerate(headers):
            format_cell(tbl.cell(0, j), h, bold=True, color=(255, 255, 255), align=WD_ALIGN_PARAGRAPH.CENTER)
            set_cell_shading(tbl.cell(0, j), "17395D")
            set_cell_margins(tbl.cell(0, j))
        for r_idx, row in enumerate(rows_data, start=1):
            is_hi = highlight_row is not None and r_idx == highlight_row
            bg = "EBF8FF" if is_hi else ("F7FAFC" if r_idx % 2 == 1 else "FFFFFF")
            for c_idx, val in enumerate(row):
                cell = tbl.cell(r_idx, c_idx)
                align = WD_ALIGN_PARAGRAPH.CENTER if c_idx in center_cols else WD_ALIGN_PARAGRAPH.LEFT
                format_cell(cell, val, bold=is_hi, font_size=7.6, align=align)
                set_cell_shading(cell, bg)
                set_cell_margins(cell)
        return tbl

    # -------------------------------------------------------------------------
    # I. INTRODUCTION
    # -------------------------------------------------------------------------
    add_h1("I. INTRODUCTION")
    add_p(
        "Medication recommendation and review within clinical decision support systems (CDSS) require balancing therapeutic "
        "efficacy with multifaceted patient safety constraints. Clinicians frequently evaluate whether an alternative agent "
        "sharing the same therapeutic indication can replace an existing prescription that is poorly tolerated, contraindicated, "
        "or subject to adverse interaction risks. Prior computational studies have advanced this domain through diverse paradigms: "
        "message propagation architectures with drug-drug interaction (DDI) gating [1], molecular graph representations "
        "with atomic 3D encodings [2], hierarchical prescription inference [3], [7], [8], causal medication selection [9], and "
        "multi-source clinical foundation models [10]. While these computational frameworks demonstrate strong predictive metrics, "
        "they frequently obscure the operational boundaries and provenance of individual safety signals, yielding opaque scores "
        "that clinicians cannot readily audit."
    )
    add_p(
        "The primary engineering challenge addressed in this work is rigorous, provenance-preserving system integration. "
        "A practical clinician-facing decision support tool must maintain explicit boundaries: it must preserve authoritative "
        "pharmacological evidence from DDInter [14] and DrugCentral [15], prevent unresolved clinical concepts from being quietly "
        "treated as safe, ensure that documented severe contraindications are never overridden by favorable statistical risk scores, "
        "and provide a deterministic, auditable rationale for alternative rankings. VitaNexus-RX addresses these requirements by "
        "coupling curated knowledge tables with gradient-boosted serious-outcome estimation (LightGBM [16]), conformal uncertainty "
        "quantification, and supplementary heterogeneous graph event profiling."
    )
    add_p(
        "The learned component maintains a strictly bounded epidemiological meaning. LightGBM [16] estimates the probability "
        "that a spontaneous FDA Adverse Event Reporting System (FAERS) report matching the patient's encoded clinical context "
        "belongs to the serious-outcome class. Because FAERS lacks an exposed-population denominator in this workflow, this score "
        "cannot be interpreted as prospective patient-level adverse reaction incidence or causal drug toxicity."
    )
    add_p(
        "The contributions of this paper are:\n"
        "1) A provenance-preserving tri-state safety contract separating documented evidence, completed negative lookups, and "
        "unresolved or failed lookups, supported by corrected DrugCentral struct_id join ingestion.\n"
        "2) A pre-inference seven-level clinical terminology bridge that resolves combination drugs, systemic salt forms, "
        "MedDRA word inversions, orthographic spelling variants, and unique DrugCentral synonyms onto frozen ML vocabularies "
        "without model retraining.\n"
        "3) End-to-end integration of isotonic-calibrated LightGBM [16] risk estimation with 20 CASEID-bootstrap replicas and "
        "split-conformal classification sets as an advisory layer beneath hard safety gates.\n"
        "4) A deterministic 50/30/20 same-indication alternative ranking policy with chunked batch ML inference (<=30 requests per call).\n"
        "5) Honest empirical benchmarking of both LightGBM (2026Q1–Q2 holdout) and the supplementary epoch-20 heterogeneous "
        "graph neural network (HGNN) baseline across 100 MedDRA event categories (2025Q1–Q2 validation)."
    )

    # -------------------------------------------------------------------------
    # II. RELATED WORK AND DESIGN MOTIVATION
    # -------------------------------------------------------------------------
    add_h1("II. RELATED WORK AND DESIGN MOTIVATION")
    add_p(
        "The interpretation boundaries stated in Section I govern all downstream components. Prescribing safety spans orthogonal "
        "evidence layers: indication appropriateness, pairwise DDIs, disease contraindications, pharmacovigilance patterns, and "
        "predictive uncertainty. In hospital CDSS deployments, conflating missing database coverage with negative safety evidence "
        "creates silent blind spots, whereas uncalibrated alerts drive clinician alert fatigue [26], [31]."
    )
    add_p(
        "A. Interaction Modeling and Medication Recommendation: Recent AI medication recommenders rely heavily on graph neural "
        "architectures. Ren et al. [1] introduced DDI gating within message propagation; molecular graph models infer chemical "
        "interactions from structural graphs [2], [5], [11]; and inductive neighborhood aggregators such as GraphSAGE [24] and "
        "GCNs [25] embed multi-relational biomedical networks. Longitudinal EHR recommenders including GAMENet [22], SafeDrug [21], "
        "MICRON [23], visit-similarity networks [8], hierarchical models [3], and multi-view self-attention [7] model polypharmacy "
        "histories. Rather than delegating life-safety exclusions to learned link predictors, VitaNexus-RX enforces curated DDInter [14] "
        "and DrugCentral [15] gates ahead of neural models."
    )
    add_p(
        "B. Pharmacovigilance, Calibration, and Conformal Uncertainty: FAERS aggregates millions of post-marketing reports [12], "
        "[13], [30] affected by duplicate case versions and reporting biases. To prevent uncalibrated overconfidence, isotonic "
        "regression and Platt scaling [20], [29], [32] align scores to empirical frequencies, non-parametric CASEID bootstrapping [27] "
        "captures model parameter variance, and split conformal prediction [17], [18], [19] constructs distribution-free label sets "
        "(used previously in clinical imaging [4] and dosing [6])."
    )
    add_p(
        "C. Cross-Source Terminology Discordance: Real-world formularies mix MedDRA [28] Preferred Terms, BAN/rINN vs. USAN spellings "
        "(e.g., Indian Medicine Dataset vs. U.S. FAERS), and DrugCentral identifiers [15]. Table I positions prior literature relative "
        "to VitaNexus-RX."
    )

    add_table_caption("I", "Prior Literature and Design Context Positioning")
    populate_table(
        ["Research Context", "Key References", "Role in VitaNexus-RX Design"],
        [
            ("DDI-Gated Recommendation", "[1], [21], [22], [23]", "Motivates explicit pre-scoring interaction gating."),
            ("Graph Interaction Reasoning", "[2], [5], [11], [24], [25]", "Informs GraphSAGE [24] HGNN event profiler; never bypasses gates."),
            ("EHR Prescription Modeling", "[3], [7], [8], [9], [10]", "Guides indication provenance and longitudinal consultation model."),
            ("Calibration & Conformal Sets", "[4], [6], [17]–[20], [27], [32]", "Establishes isotonic calibration, bootstrap upper bound, conformal sets."),
            ("VitaNexus-RX (This Work)", "Implemented Artifact", "Integrates tri-state gates, 7-tier bridge, LightGBM, and HGNN cleanly."),
        ],
        center_cols=(1,),
        highlight_row=5,
    )

    # -------------------------------------------------------------------------
    # III. SYSTEM SCOPE AND PROBLEM FORMULATION
    # -------------------------------------------------------------------------
    add_h1("III. SYSTEM SCOPE AND PROBLEM FORMULATION")
    add_p(
        "Consultations require structured clinical intake: patient age, sex, active medications, recorded comorbidities (with "
        "common checkboxes mapped to UMLS CUI identifiers), and a mandatory therapeutic indication grounded in DrugCentral [15] "
        "by immutable record identifier and normalized concept text. Free-text indications are rejected at the API boundary so "
        "same-indication candidate retrieval remains pharmacologically verifiable."
    )
    add_p(
        "Allergy entries and disease duration fields remain clinician reference signals visible in the interface and persisted in "
        "PostgreSQL, but are excluded from automated LightGBM features and composite ranking because automated chemical cross-reactivity "
        "mapping is outside the verified dataset scope. Table II summarizes component roles."
    )

    add_table_caption("II", "Runtime System Components and Operational Roles")
    populate_table(
        ["Component", "Operational Role", "Verification Status"],
        [
            ("DrugCentral Provenance [15]", "Enforces verified indication & UMLS CUI disease matching (11012023).", "Implemented & Enforced"),
            ("DDInter 2.0 DDI Gate [14]", "Evaluates candidate x active drugs across 130,246 DDI pairs.", "Implemented & Enforced"),
            ("Drug-Disease Gate", "Evaluates candidate x comorbidities across 27,730 DrugCentral pairs.", "Implemented & Enforced"),
            ("7-Level Terminology Bridge", "Resolves BAN/USAN, combos, salts, and MedDRA inversions pre-ML.", "Implemented & Active"),
            ("LightGBM Risk Engine [16]", "Calibrated serious-outcome probability + 20 bootstrap + conformal.", "Frozen Full Bundle"),
            ("Same-Indication Ranker", "Deterministic 50/30/20 policy over safety-eligible candidates.", "Implemented & Deterministic"),
            ("Supplementary HGNN", "Epoch-20 SAGEConv [24] profiler over 100 MedDRA event categories.", "Baseline / AUDIT_PENDING"),
        ],
        center_cols=(2,),
    )

    # -------------------------------------------------------------------------
    # IV. SYSTEM ARCHITECTURE AND UPSTREAM ETL INTEGRITY
    # -------------------------------------------------------------------------
    add_h1("IV. SYSTEM ARCHITECTURE AND ETL INTEGRITY")
    add_p(
        "VitaNexus-RX follows a decoupled service topology: a React 19 / Vite single-page client communicates over REST with an "
        "Express 5 / Node.js API gateway backed by PostgreSQL via Prisma ORM (adapter-pg). The gateway persists both patient/audit "
        "records and ingested reference tables—7,465 Indian Medicine brand-to-generic mappings, 130,246 DDInter 2.0 interaction rows, "
        "12,019 DrugCentral indication links, and 27,730 DrugCentral drug-disease links—while delegating inference to an internal "
        "Python FastAPI service. Fig. 1 and Fig. 2 illustrate the end-to-end clinical workflow and component topology."
    )

    add_figure(DOCS_DIR / "fig1_workflow.png", "Fig. 1. Implemented VitaNexus-RX evidence and recommendation workflow across five consultation stages.")
    add_figure(DOCS_DIR / "fig2_architecture.png", "Fig. 2. Service topology connecting the React 19 client, Express 5 gateway, PostgreSQL knowledge tables, and FastAPI ML microservice.")

    add_p(
        "During empirical dataset verification, an upstream ETL defect was identified in DrugCentral ingestion: joining OMOP "
        "indication/disease records by table surrogate cd_id instead of chemical structures.id (struct_id) mislinked drugs to "
        "arbitrary conditions and dropped valid associations. Correcting the join key to struct_id during deterministic reprocessing "
        "and transactionally remapping persisted consultation references recovered 12,019 indication records (2,566 distinct "
        "normalized positive indications) and 27,730 drug-disease contraindications with zero orphaned consultations (restoring "
        "clinical pairs such as B. Fragilis Infections -> metronidazole and Pain analgesics). At the API layer, prefix-weighted "
        "terminology indexing prevents substring brand matches from crowding out generic prefixes, and /api/v1/patients?include=full "
        "eliminates N+1 client loading."
    )

    # -------------------------------------------------------------------------
    # V. CROSS-SOURCE TERMINOLOGY RESOLUTION
    # -------------------------------------------------------------------------
    add_h1("V. CROSS-SOURCE TERMINOLOGY RESOLUTION")
    add_h2("A. Vocabulary Mismatch Bottleneck")
    add_p(
        "Because the deployed LightGBM bundle uses a permanently frozen 15,369-feature sparse matrix (4,358 candidate tokens, "
        "4,999 indication tokens, 1,000 concomitant drug tokens, and 5,001 interaction tokens, plus category UNKNOWN entries), "
        "vocabulary gaps cannot be solved by silent ad-hoc retraining without invalidating temporal calibration and audit hashes. "
        "Inspection revealed four systematic causes of mismatch: (1) multi-ingredient Indian brands formatted with mixed "
        "synonyms (e.g., 'Paracetamol/Acetaminophen + Tramadol' vs. FAERS 'ACETAMINOPHEN TRAMADOL'); (2) regional British/US "
        "or BAN/USAN conventions (Salbutamol vs. Albuterol, Diarrhoea vs. Diarrhea, Sulphamethoxazole vs. Sulfamethoxazole); "
        "(3) systemic salt differences (Metformin vs. Metformin Hydrochloride); and (4) MedDRA [28] inverted Preferred Terms "
        "('Abscess of liver' vs. 'LIVER ABSCESS', 'Type 2 diabetes mellitus' vs. 'DIABETES MELLITUS TYPE 2')."
    )
    add_h2("B. Seven-Level Resolution Hierarchy & Safety Contract")
    add_p(
        "To preserve exact train-serving parity in FeatureBuilder, the ClinicalTerminologyBridge runs strictly at pre-inference "
        "runtime in FastAPI (and parallel BAN/USAN + systemic-salt adapters govern DDInter/DrugCentral queries in Node.js). As "
        "diagrammed in Fig. 3, terms cascade through ordered tiers: L1 Exact match; L2 Curated lexical aliases; L3 Orthographic "
        "substitutions (ph/f, sulph/sulf, ae/e, oe/e, metason/methason); L4 Combination ingredient canonicalization and sorted "
        "MedDRA token-set reordering; L5 Systemic salt-suffix stripping (blocked whenever topical, ophthalmic, nasal, or inhaled route "
        "qualifiers appear) and preposition stopword reordering; L6 Unambiguous DrugCentral struct_id synonym crosswalk (excluding "
        "synonyms shared by multiple chemical structures); and L7 Fail-closed terminal states returning UNRESOLVED or AMBIGUOUS "
        "(when multiple salt variants exist without a parent token, e.g., Metformin in HGNN where both hydrochloride and pamoate "
        "exist). Unsupported entities trigger OUT_OF_VOCABULARY or DEGRADED_COVERAGE rather than fabricated safe scores."
    )

    add_figure(DOCS_DIR / "fig3_bridge.png", "Fig. 3. Pre-inference seven-level terminology bridge resolving inputs onto frozen FAERS vocabularies with fail-closed L7 gates.")

    # -------------------------------------------------------------------------
    # VI. SOURCE-BASED CLINICAL SAFETY ANALYSIS
    # -------------------------------------------------------------------------
    add_h1("VI. SOURCE-BASED CLINICAL SAFETY ANALYSIS")
    add_p(
        "Before statistical risk is consulted, candidates traverse two sequential source gates (Fig. 4). First, DDInter 2.0 [14] "
        "evaluates the candidate drug (split ingredient-by-ingredient for combinations) against every active patient medication: "
        "MAJOR triggers irreversible NOT_RECOMMENDED exclusion; MODERATE or MINOR remain ELIGIBLE with assigned penalties (0.50 / 0.10); "
        "completed negative resolution returns NO_DOCUMENTED_INTERACTION (0.30 baseline penalty so unknown absence is never treated "
        "as zero risk); and unresolved or failed lookups enforce REQUIRES_CLINICAL_REVIEW. Second, DrugCentral [15] evaluates "
        "resolved patient conditions (via canonical disease name, concept/SNOMED alias, or UMLS CUI): HIGH triggers exclusion prior "
        "to ML, MODERATE/LOW/empty proceed analogously, and unresolved conditions block scoring (Table III)."
    )

    add_table_caption("III", "Tri-State Source Evidence States and Gate Outcomes")
    populate_table(
        ["Source Evidence Tier", "Operational Semantics", "Eligibility & Penalty"],
        [
            ("MAJOR DDI / HIGH Disease", "Documented severe interaction or contraindication.", "NOT_RECOMMENDED (excluded pre-ML)."),
            ("MODERATE DDI / Disease", "Documented moderate clinical caution.", "ELIGIBLE; normalized penalty = 0.50."),
            ("MINOR DDI / LOW Disease", "Documented minor pharmacological interaction.", "ELIGIBLE; normalized penalty = 0.10."),
            ("NO DOCUMENTED RECORD", "Completed lookup confirms absence of record.", "ELIGIBLE; baseline penalty = 0.30."),
            ("UNRESOLVED / FAILED", "Missing identifier, ambiguity, or query error.", "REQUIRES_REVIEW (scoring blocked)."),
        ],
        center_cols=(2,),
    )

    add_figure(DOCS_DIR / "fig4_safety_gate.png", "Fig. 4. Non-crossing two-stage safety gate pipeline preceding LightGBM scoring and deterministic composite ranking.")

    # -------------------------------------------------------------------------
    # VII. ADVERSE RISK PREDICTION AND CONFORMAL UNCERTAINTY
    # -------------------------------------------------------------------------
    add_h1("VII. ADVERSE RISK PREDICTION AND RELIABILITY")
    add_p(
        "The FAERS pipeline ingests 18 chronological quarters (2022Q1–2026Q2), applying global CASEID/CASEVERSION deduplication "
        "by primary suspect drug to isolate 6,309,764 unique report cases. Strict chronological boundaries isolate every phase (Fig. 5): "
        "4,910,268 cases (2022Q1–2025Q2) train the final LightGBM model [16] and 20 CASEID-level bootstrap replicas; 375,893 cases "
        "(2025Q3) fit post-hoc isotonic probability calibration [20], reducing 2025Q3 Brier score from 0.1560 to 0.1515 and ECE "
        "from 0.0534 to ~0; 326,999 cases (2025Q4) divide cleanly by CASEID into conformal calibration (163,500) and operating "
        "threshold tuning (163,499) halves; and 696,604 cases (2026Q1–Q2) remain an untouched future holdout."
    )

    add_figure(DOCS_DIR / "fig5_timeline.png", "Fig. 5. Chronological 18-quarter FAERS partitioning distinguishing the deployed LightGBM bundle from the epoch-20 baseline HGNN.")

    add_p(
        "To quantify reliability at inference time, 20 bootstrap replicas provide a conservative 90th-percentile upper risk bound "
        "Risk_LGBM, while split conformal classification [18], [19] forms prediction sets C(x) at target coverage 1 - alpha = 0.90 "
        "using threshold qHat = 0.7083 calibrated on 2025Q4:"
    )
    add_equation("C(x) = { y in {0, 1} : s(x, y) = 1 - p_cal(y | x) <= qHat }", "1")

    # -------------------------------------------------------------------------
    # VIII. DETERMINISTIC COMPOSITE RANKING POLICY
    # -------------------------------------------------------------------------
    add_h1("VIII. SAME-INDICATION COMPOSITE RANKING POLICY")
    add_p(
        "For up to 60 DrugCentral same-indication candidates per query, safety-eligible alternatives are scored by FastAPI /v1/predict-batch "
        "(automatically chunked into requests of <=30 candidates to respect API bounds) and ordered deterministically by:"
    )
    add_equation("FinalRisk = 0.50 * Risk_LGBM + 0.30 * Risk_DDI + 0.20 * Risk_Disease", "2")
    add_p(
        "When concomitant active medications fall outside LightGBM's 1,000-term medication vocabulary (DEGRADED_COVERAGE), the policy "
        "reduces learned weight and applies a maximal 25% coverage penalty so missing data never lowers composite risk:"
    )
    add_equation("FinalRisk_deg = 0.25 * Risk_LGBM + 0.30 * Risk_DDI + 0.20 * Risk_Disease + 0.25 * 1.0", "3")
    add_p(
        "Deterministic tie-breaking (FinalRisk, Risk_LGBM, Risk_DDI, Risk_Disease, alphabetical generic name) guarantees bit-exact "
        "reproducibility. Conformal prediction sets inform clinicians without independently re-weighting ranks."
    )

    # -------------------------------------------------------------------------
    # IX. SUPPLEMENTARY HGNN EVENT PROFILING
    # -------------------------------------------------------------------------
    add_h1("IX. SUPPLEMENTARY HGNN EVENT PROFILE")
    add_p(
        "While LightGBM classifies report-level seriousness, clinicians also benefit from event-specific reaction context. "
        "VitaNexus-RX serves a supplementary HeterogeneousAdrNetwork (hidden_channels=96, output_channels=100 MedDRA reaction labels) "
        "built with PyTorch Geometric GraphSAGE (SAGEConv) [24] convolutions across four node types (report, drug, indication, adr) "
        "and ten directed relation types with target-edge leakage exclusion. Crucially, the deployed runtime artifact is the "
        "epoch-20 selection checkpoint trained on 2022Q1–2024Q4 and evaluated on the 2025Q1–Q2 validation cohort (638,284 rows); "
        "the 5-epoch final refit over 2022Q1–2025Q4 remains incomplete and unpromoted, so the service explicitly marks HGNN as "
        "BASELINE / AUDIT_PENDING with rankingInfluence = none."
    )

    # -------------------------------------------------------------------------
    # X. EXPERIMENTAL EVALUATION & TERMINOLOGY ABLATION
    # -------------------------------------------------------------------------
    add_h1("X. EVALUATION RESULTS AND ABLATIONS")
    add_h2("A. Shared Development Validation Benchmarks")
    add_p(
        "Table IV compares classifiers trained identically on 2022Q1–2024Q4 (4,271,984 rows) and evaluated on 2025Q1–Q2 (638,284 rows). "
        "LightGBM outperformed Linear Logistic (SGD) and Complement Naive Bayes in AUROC (0.8597), AUPRC (0.8766), and specificity "
        "(64.43%), with measured hardware benchmark memory of 0.62 GB (2.91 GB projected full peak RAM)."
    )

    add_table_caption("IV", "Classifier Comparison on 2025Q1–Q2 Validation Cohort (638,284 Rows)")
    populate_table(
        ["Model Architecture", "AUROC", "AUPRC", "F1 Score", "Sensitivity", "Specificity"],
        [
            ("Complement Naive Bayes", "0.8390", "0.8383", "0.7948", "88.19%", "60.73%"),
            ("Linear Logistic (SGD)", "0.8508", "0.8687", "0.7925", "87.23%", "61.66%"),
            ("LightGBM (Selected)", "0.8597", "0.8766", "0.7994", "86.91%", "64.43%"),
        ],
        center_cols=(1, 2, 3, 4, 5),
        highlight_row=3,
    )

    add_h2("B. 2026 Temporal Holdout, Calibration, and Conformal Breakdown")
    add_p(
        "Evaluating the frozen LightGBM model on the untouched 696,604-row 2026Q1–Q2 holdout yields threshold-independent AUROC "
        "0.8177, AUPRC 0.8212, Brier 0.1743, and ECE 0.0358 (Table V). At the calibrated 0.389 operating point (selected on "
        "2025Q4 to maximize specificity under sensitivity >= 0.90), holdout sensitivity reached 90.18% with specificity 54.04% (+1.45 "
        "pp over the legacy 0.35 cutoff's 52.59% specificity). Split conformal evaluation (Fig. 6(a)) yielded marginal empirical coverage "
        "of 87.39% (average set size 1.3183, 68.17% singletons, 31.83% ambiguous sets, 0.0% empty sets), with class-conditional "
        "coverage of 93.06% for SERIOUS_OUTCOME vs. 80.95% for NO_DOCUMENTED_SERIOUS_OUTCOME under 2026 temporal shift."
    )

    add_table_caption("V", "Frozen LightGBM Performance on 2026Q1–Q2 Holdout (n = 696,604)")
    populate_table(
        ["Metric (Threshold = 0.389)", "Holdout Value", "Metric / Uncertainty Diagnostic", "Holdout Value"],
        [
            ("AUROC / AUPRC", "0.8177 / 0.8212", "Brier Score / ECE", "0.1743 / 0.0358"),
            ("Sensitivity / Specificity", "90.18% / 54.04%", "Conformal Marginal Coverage", "87.39% (target 90%)"),
            ("Precision / F1 Score", "69.07% / 0.7823", "Serious / Non-Serious Cov.", "93.06% / 80.95%"),
            ("Accuracy / Bal. Accuracy", "73.28% / 72.11%", "Singleton / Empty Set Rate", "68.17% / 0.00%"),
        ],
        center_cols=(1, 3),
    )

    add_h2("C. HGNN Baseline Comparison (2025Q1–Q2 Validation)")
    add_p(
        "Table VI compares the deployed epoch-20 HGNN against development baselines on 2025Q1–Q2 validation (638,284 rows). HGNN "
        "achieved highest micro-AUPRC (0.1560) and macro-AUPRC (0.1295) as well as 62.19% micro-precision, while Multi-label MLP "
        "retained higher micro-F1 (0.0839 vs. 0.0670) due to HGNN's conservative recall (0.0354)—confirming why HGNN remains a "
        "supplementary profiler outside composite ranking."
    )

    add_table_caption("VI", "Supplementary HGNN vs. Baselines on 2025Q1–Q2 Validation (100 Labels)")
    populate_table(
        ["Model (2025Q1–Q2 Val)", "micro-AUPRC", "macro-AUPRC", "micro-F1", "Precision / Recall"],
        [
            ("Training Prevalence", "0.0305", "0.0124", "0.0000", "0.0000 / 0.0000"),
            ("One-vs-Rest Logistic (SGD)", "0.0275", "0.0517", "0.0562", "0.0292 / 0.7358"),
            ("Multi-label MLP", "0.1342", "0.1095", "0.0839", "0.4746 / 0.0460"),
            ("HGNN (Epoch-20 Baseline)", "0.1560", "0.1295", "0.0670", "0.6219 / 0.0354"),
        ],
        center_cols=(1, 2, 3, 4),
        highlight_row=4,
    )

    add_h2("D. Cross-Source Terminology Bridge Ablation")
    add_p(
        "Table VII and Fig. 6(b) quantify exact vocabulary coverage before (L1) vs. after (L1–L6) enabling the terminology bridge "
        "across frozen LightGBM vocabularies without altering a single weight. DrugCentral indication recall rises from 15.39% to "
        "19.29% (+100 concepts, +25.3% relative, 0 false ambiguities via 50 MedDRA token reorders, 26 preposition reorders, 23 "
        "orthographic fixes, and 1 curated alias). Indian Medicine distinct generic coverage improves +22.7% relatively on candidate "
        "drugs (36.35% to 44.58%), corresponding to 4,164/7,465 brand formulations (+679 brands, 46.68% to 55.78%), while DrugCentral "
        "drug coverage rises from 54.61% to 62.21% (+207 drugs, with 28 ambiguous salt variants held safely behind L7)."
    )

    add_figure(DOCS_DIR / "fig6_empirical_results.png", "Fig. 6. (a) 2025Q3 isotonic reliability curve vs. 2026Q1–Q2 calibration/conformal shift; (b) L1 exact vs. L1–L6 terminology bridge coverage uplift.")

    add_table_caption("VII", "Terminology Bridge Coverage Uplift Against Frozen LightGBM Vocabularies")
    populate_table(
        ["Source Dataset (Frozen Target)", "Exact (L1)", "Bridge (L1–L6)", "Relative Gain", "Gated Ambiguous"],
        [
            ("DrugCentral Ind. (n=2,566 vs 4,999)", "395 (15.39%)", "495 (19.29%)", "+25.3%", "0"),
            ("DrugCentral Drugs (n=2,723 vs 4,358)", "1,487 (54.61%)", "1,694 (62.21%)", "+13.9%", "28"),
            ("Indian Med. Generics (n=1,348 vs 4,358)", "490 (36.35%)", "601 (44.58%)", "+22.7%", "14"),
            ("Indian Med. Brands (n=7,465 vs 4,358)", "3,485 (46.68%)", "4,164 (55.78%)", "+19.5%", "64"),
            ("Indian Med. Brands vs Meds (n=7,465 vs 1,000)", "2,486 (33.30%)", "3,031 (40.60%)", "+21.9%", "8"),
        ],
        center_cols=(1, 2, 3, 4),
    )

    add_h2("E. End-to-End Consultation Verification Case Study")
    add_p(
        "To verify system integration, consider a 54-year-old female patient taking Metformin Hydrochloride and presenting for "
        "Hypertensive disorder, contrasted under two candidate therapies: (1) prescribing the Indian brand formulation Acuvin "
        "(Paracetamol/Acetaminophen + Tramadol) would previously fail with OUT_OF_VOCABULARY on candidate and indication; the "
        "terminology bridge resolves the combination at L4 ('ACETAMINOPHEN TRAMADOL'), the indication at L2 ('HYPERTENSION'), and "
        "concomitant Metformin Hydrochloride at L5 ('METFORMIN'), unlocking calibrated LightGBM + 20-bootstrap scoring with status=ok; "
        "(2) conversely, when evaluating Aspirin alongside concurrent Warfarin for the same patient, DDInter [14] resolves Aspirin to "
        "acetylsalicylic acid and flags a MAJOR bleeding interaction at Gate 1, issuing NOT_RECOMMENDED before LightGBM is consulted. "
        "Full automated regression verification (79 Python pytest checks, 62 Vitest API checks, ESLint, Vite build, Prisma schema "
        "validation, and live full-stack HTTP end-to-end execution returning 49 ranked Pain alternatives) passed cleanly."
    )

    # -------------------------------------------------------------------------
    # XI. DISCUSSION AND LIMITATIONS
    # -------------------------------------------------------------------------
    add_h1("XI. DISCUSSION AND LIMITATIONS")
    add_p(
        "VitaNexus-RX demonstrates that deterministic pharmacology gates and statistical ML can coexist cleanly without sacrificing "
        "auditability or clinical safety. Key limitations remain: First, FAERS is a spontaneous reporting repository without an exposed "
        "cohort denominator, so LightGBM predicts report severity rather than prospective incidence. Second, temporal distribution drift "
        "reduced split conformal empirical coverage from 90% nominal on 2025Q4 to 87.39% on 2026Q1–Q2 (with asymmetric class coverage "
        "of 93.06% vs. 80.95%), motivating periodic recalibration or Mondrian class-conditional thresholds. Third, the deployed HGNN "
        "remains an epoch-20 baseline with low recall (3.54%), excluded from ranking pending full refit completion and calibration. "
        "Fourth, 80.71% of DrugCentral indications remain genuinely unrepresented in FAERS's top 4,999 indication vocabulary—reflecting "
        "real corpus sparsity that is safely surfaced via OUT_OF_VOCABULARY rather than concealed."
    )

    # -------------------------------------------------------------------------
    # XII. CONCLUSION
    # -------------------------------------------------------------------------
    add_h1("XII. CONCLUSION")
    add_p(
        "VitaNexus-RX integrates corrected DrugCentral provenance, tri-state DDInter and DrugCentral safety gating, a fail-closed "
        "seven-level terminology bridge, calibrated LightGBM serious-outcome estimation (AUROC 0.8177, 90.18% sensitivity, 54.04% "
        "specificity on 696,604 temporal holdout reports), conformal reliability diagnostics, and a supplementary epoch-20 HGNN event "
        "profiler inside a deterministic 50/30/20 recommendation workflow. The framework bridges cross-source vocabularies without "
        "retraining frozen artifacts while preserving strict clinical transparency boundaries. Future work will explore Mondrian "
        "conformal calibration, completed HGNN refit calibration, and prospective clinician usability evaluation."
    )

    # -------------------------------------------------------------------------
    # ACKNOWLEDGMENT
    # -------------------------------------------------------------------------
    add_h1("ACKNOWLEDGMENT")
    add_p(
        "The authors acknowledge the public pharmacovigilance and pharmacology infrastructures supporting this implementation: FDA "
        "FAERS public quarterly releases, DDInter 2.0 [14], DrugCentral [15], and the Indian Medicine Dataset contributors."
    )

    # -------------------------------------------------------------------------
    # REFERENCES
    # -------------------------------------------------------------------------
    add_h1("REFERENCES")
    references = [
        "[1] Y. Ren, Y. Shi, K. Zhang, X. Wang, Z. Chen, and H. Li, \"A Drug Recommendation Model Based on Message Propagation and DDI Gating Mechanism,\" IEEE Journal of Biomedical and Health Informatics, vol. 26, no. 7, pp. 3478–3488, Jul. 2022, doi: 10.1109/JBHI.2022.3160840.",
        "[2] T. Luo, T. Lin, C. Yang, L. Fan, and W. Wang, \"A Drug-Drug Interaction Prediction Method Based on Atomic 3D Position Encoding and Elastic Message Passing Graph Neural Network,\" IEEE Journal of Biomedical and Health Informatics, vol. 29, no. 9, pp. 6915–6925, Sep. 2025, doi: 10.1109/JBHI.2025.3575916.",
        "[3] X. Li, X. Hou, F. Meng, H. Cui, and Y. Zhang, \"Collaborative Relation Augmentation With Hierarchical Prescription Inference for Medication Recommendation,\" IEEE Journal of Biomedical and Health Informatics, vol. 30, no. 7, p. 5530, Jul. 2026.",
        "[4] S. Pintawong et al., \"Conformal Prediction for Uncertainty Quantification and Reliable HER2 Status Classification in Breast Cancer IHC Images,\" IEEE Access, vol. 13, pp. 48729–48742, 2025, doi: 10.1109/ACCESS.2025.3552934.",
        "[5] I. N. Kundi, A. A. Sheikh, A. W. Malik, and G. A. Bhatti, \"DDI-KGAT: A Graph Attention Network on Biomedical Knowledge Graph for the Prediction of Drug-Drug Interactions,\" IEEE Access, vol. 12, pp. 165842–165855, 2024, doi: 10.1109/ACCESS.2024.3483993.",
        "[6] E. Daglarli, \"Drug and Dosage Recommendation Based on Explainable Generative AI Using Patient-Specific Modeling,\" IEEE Access, vol. 14, pp. 24810–24825, 2026, doi: 10.1109/ACCESS.2026.3657398.",
        "[7] Y. Meng, Y. Zhang, J. Shang, J. Tang, C. Li, Y. Zhang, H. Cui, R. Jin, Y. Xu, and F. Wang, \"FusionMVSA: Multi-View Fusion Strategy With Self-Attention for Enhancing Drug Recommendation,\" IEEE Journal of Biomedical and Health Informatics, vol. 30, no. 2, pp. 1120–1131, Feb. 2026.",
        "[8] Y. He, X. Dong, J. Lin, Y. Zheng, and Y. Hu, \"Pretraining-Based Relevance-Aware Visit Similarity Network for Drug Recommendation,\" IEEE Journal of Biomedical and Health Informatics, vol. 30, no. 7, p. 5542, Jul. 2026.",
        "[9] J. Zhang, Y. Zang, J. Chen, X. Yan, and J. Tang, \"Revisiting Drug Recommendation From a Causal Perspective,\" IEEE Journal of Biomedical and Health Informatics, vol. 29, no. 2, pp. 1525–1536, Feb. 2025, doi: 10.1109/JBHI.2024.3496030.",
        "[10] J. Wu, K. He, Z. Gao, X. Shang, and M. Feng, \"Towards Smarter Clinical Predictions: Foundation Models for Integrating Multi-Source Domain Knowledge in EHRs,\" IEEE Journal of Biomedical and Health Informatics, pp. 1–12, 2025, doi: 10.1109/JBHI.2025.3609064.",
        "[11] J. Cheng, Y. Zhang, Y. Zhang, S. Ji, and X. Lu, \"TransFOL: A Logical Query Model for Complex Relational Reasoning in Drug-Drug Interaction,\" IEEE Journal of Biomedical and Health Informatics, vol. 28, no. 8, pp. 4975–4986, Aug. 2024, doi: 10.1109/JBHI.2024.3401567.",
        "[12] T. Sakaeda, A. Tamon, K. Kadoyama, and Y. Okuno, \"Data mining of the public version of the FDA Adverse Event Reporting System,\" International Journal of Medical Sciences, vol. 10, no. 7, pp. 796–803, 2013, doi: 10.7150/ijms.6048.",
        "[13] J. M. Banda, L. Evans, R. S. Vanguri, N. H. Tatonetti, P. B. Ryan, and N. P. Shah, \"A curated and standardized adverse drug event resource to accelerate drug safety research,\" Scientific Data, vol. 3, no. 1, p. 160026, May 2016, doi: 10.1038/sdata.2016.26.",
        "[14] G. Xiong et al., \"DDInter: an online drug–drug interaction database towards improving clinical medication safety,\" Nucleic Acids Research, vol. 50, no. D1, pp. D1200–D1207, Jan. 2022, doi: 10.1093/nar/gkab880.",
        "[15] S. Avram et al., \"DrugCentral 2021: an extension to biotics and chemical compounds,\" Nucleic Acids Research, vol. 49, no. D1, pp. D1160–D1169, Jan. 2021, doi: 10.1093/nar/gkaa997.",
        "[16] G. Ke, Q. Meng, T. Finley, T. Wang, W. Chen, W. Ma, Q. Ye, and T.-Y. Liu, \"LightGBM: A Highly Efficient Gradient Boosting Decision Tree,\" in Advances in Neural Information Processing Systems (NeurIPS), vol. 30, pp. 3146–3154, 2017.",
        "[17] V. Vovk, A. Gammerman, and G. Shafer, Algorithmic Learning in a Random World. New York, NY, USA: Springer, 2005.",
        "[18] A. N. Angelopoulos and S. Bates, \"A Gentle Introduction to Conformal Prediction and Distribution-Free Uncertainty Quantification,\" Foundations and Trends in Machine Learning, vol. 16, no. 4, pp. 494–591, 2023, doi: 10.1561/2200000101.",
        "[19] Y. Romano, M. Sesia, and E. Candès, \"Classification with Valid and Adaptive Coverage,\" in Advances in Neural Information Processing Systems (NeurIPS), vol. 33, pp. 3581–3591, 2020.",
        "[20] B. Zadrozny and C. Elkan, \"Transforming classifier scores into accurate multiclass probability estimates,\" in Proceedings of the Eighth ACM SIGKDD International Conference on Knowledge Discovery and Data Mining (KDD), Edmonton, AB, Canada, pp. 694–699, 2002, doi: 10.1145/775047.775151.",
        "[21] C. Yang, C. Xiao, F. Ma, J. T. Lucas, and J. Sun, \"SafeDrug: Dual-Path Drug Recommendation with Multi-Level Interaction and Safe Supervision,\" in Proceedings of the 30th International Joint Conference on Artificial Intelligence (IJCAI), pp. 3735–3741, 2021, doi: 10.24963/ijcai.2021/514.",
        "[22] J. Shang, C. Xiao, T. Ma, H. Li, and J. Sun, \"GAMENet: Graph Augmented MEmory Networks for Recommending Medication Combination,\" in Proceedings of the 33rd AAAI Conference on Artificial Intelligence (AAAI), vol. 33, no. 1, pp. 1126–1133, 2019, doi: 10.1609/aaai.v33i01.33011126.",
        "[23] C. Yang, C. Xiao, P. Chaitanya, and J. Sun, \"MICRON: Accompanying Medication Recommendation with Causal Drug-Drug Interaction Control,\" in International Conference on Learning Representations (ICLR), 2021.",
        "[24] W. L. Hamilton, R. Ying, and J. Leskovec, \"Inductive Representation Learning on Large Graphs,\" in Advances in Neural Information Processing Systems (NeurIPS), vol. 30, pp. 1024–1034, 2017.",
        "[25] T. N. Kipf and M. Welling, \"Semi-Supervised Classification with Graph Convolutional Networks,\" in International Conference on Learning Representations (ICLR), 2017.",
        "[26] R. T. Sutton, D. Pincock, D. C. Baumgart, D. C. Sadowski, R. N. Fedorak, and K. I. Bhandari, \"An overview of clinical decision support systems: benefits, risks, and strategies for success,\" NPJ Digital Medicine, vol. 3, no. 1, p. 17, 2020, doi: 10.1038/s41746-020-0221-y.",
        "[27] B. Efron and R. J. Tibshirani, An Introduction to the Bootstrap. Boca Raton, FL, USA: CRC Press, Chapman & Hall, 1993.",
        "[28] E. G. Brown, L. Wood, and S. Wood, \"The Medical Dictionary for Regulatory Activities (MedDRA),\" Drug Safety, vol. 20, no. 2, pp. 109–117, 1999, doi: 10.2165/00002018-199920020-00002.",
        "[29] C. Guo, G. Pleiss, Y. Sun, and K. Q. Weinberger, \"On Calibration of Modern Neural Networks,\" in Proceedings of the 34th International Conference on Machine Learning (ICML), vol. 70, pp. 1321–1330, 2017.",
        "[30] A. Bate and S. J. Evans, \"Quantitative signal detection using spontaneous ADR reporting,\" Pharmacoepidemiology and Drug Safety, vol. 18, no. 6, pp. 427–436, Jun. 2009, doi: 10.1002/pds.1742.",
        "[31] D. W. Bates, G. J. Kuperman, S. Wang, T. Gandhi, A. Kittler, L. Volk, C. Spurr, R. Khorasani, M. Tsurikova, and J. M. Teich, \"Ten commandments for effective clinical decision support: making the practice of evidence-based medicine a reality,\" Journal of the American Medical Informatics Association, vol. 10, no. 6, pp. 523–530, Nov. 2003, doi: 10.1197/jamia.M1370.",
        "[32] J. C. Platt, \"Probabilistic outputs for support vector machines and comparisons to regularized likelihood methods,\" in Advances in Large Margin Classifiers, A. J. Smola, P. Bartlett, B. Schölkopf, and D. Schuurmans, Eds. Cambridge, MA, USA: MIT Press, 1999, pp. 61–74.",
    ]

    for ref in references:
        p_ref = doc.add_paragraph()
        p_ref.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p_ref.paragraph_format.left_indent = Inches(0.25)
        p_ref.paragraph_format.first_line_indent = Inches(-0.25)
        p_ref.paragraph_format.space_before = Pt(0)
        p_ref.paragraph_format.space_after = Pt(1.5)
        p_ref.paragraph_format.line_spacing = 1.02
        r_ref = p_ref.add_run(ref)
        r_ref.font.name = "Times New Roman"
        r_ref.font.size = Pt(8.0)

    out_file2 = DOCS_DIR / "VitaNexus-RX IEEE 2.docx"
    doc.save(out_file2)
    print(f"Successfully generated {out_file2}")

    out_file_orig = DOCS_DIR / "VitaNexus-RX IEEE.docx"
    doc.save(out_file_orig)
    print(f"Successfully updated {out_file_orig}")


if __name__ == "__main__":
    build_paper()
