import matplotlib.pyplot as plt
import matplotlib.patches as patches
from pathlib import Path

# Configure matplotlib for publication-quality IEEE rendering
plt.rcParams["font.sans-serif"] = "Arial"
plt.rcParams["font.family"] = "sans-serif"
plt.rcParams["font.size"] = 9
plt.rcParams["axes.edgecolor"] = "#4A5568"
plt.rcParams["axes.linewidth"] = 0.8

DOCS_DIR = Path(__file__).resolve().parents[1] / "docs"
DOCS_DIR.mkdir(parents=True, exist_ok=True)


def generate_fig1():
    fig, ax = plt.subplots(figsize=(7.6, 2.65), dpi=300)
    ax.axis("off")
    ax.set_xlim(0, 10.2)
    ax.set_ylim(0, 3.6)

    stages = [
        ("1. Intake & Bridge", "Patient Context\nDrugCentral Ind.\nTerminology Bridge", "#EBF8FF", "#2B6CB0"),
        ("2. Safety Gates", "DDInter 2.0 DDI\nDrugCentral Disease\nTri-State Logic", "#E6FFFA", "#2C7A7B"),
        ("3. Eligibility Gate", "Major/High -> Exclude\nUnresolved -> Review\nEligible -> Continue", "#FEFCBF", "#B7791F"),
        ("4. Learned Risk", "Calibrated LightGBM\nBootstrap + Conformal\nHGNN Event Profile", "#EDF2F7", "#4A5568"),
        ("5. Ranked Output", "50/30/20 Policy\nDeterministic Order\nAudit Rationale", "#EBF8FF", "#2B6CB0"),
    ]

    box_w = 1.68
    box_h = 2.45
    y_pos = 0.55

    for i, (title, content, bg_col, border_col) in enumerate(stages):
        x_pos = 0.25 + i * 2.0
        rect = patches.FancyBboxPatch(
            (x_pos, y_pos),
            box_w,
            box_h,
            boxstyle="round,pad=0.06,rounding_size=0.10",
            facecolor=bg_col,
            edgecolor=border_col,
            linewidth=1.4,
        )
        ax.add_patch(rect)

        header_rect = patches.FancyBboxPatch(
            (x_pos, y_pos + box_h - 0.55),
            box_w,
            0.55,
            boxstyle="round,pad=0.03,rounding_size=0.08",
            facecolor=border_col,
            edgecolor=border_col,
            linewidth=1.0,
        )
        ax.add_patch(header_rect)

        ax.text(
            x_pos + box_w / 2,
            y_pos + box_h - 0.27,
            title,
            ha="center",
            va="center",
            fontsize=8.2,
            fontweight="bold",
            color="white",
        )
        ax.text(
            x_pos + box_w / 2,
            y_pos + (box_h - 0.55) / 2,
            content,
            ha="center",
            va="center",
            fontsize=7.6,
            color="#1A202C",
            linespacing=1.38,
        )

        if i < len(stages) - 1:
            ax.annotate(
                "",
                xy=(x_pos + box_w + 0.30, y_pos + box_h / 2),
                xytext=(x_pos + box_w + 0.04, y_pos + box_h / 2),
                arrowprops=dict(arrowstyle="-|>", color="#4A5568", lw=1.6, mutation_scale=11),
            )

    plt.tight_layout()
    out_path = DOCS_DIR / "fig1_workflow.png"
    plt.savefig(out_path, dpi=300, bbox_inches="tight")
    plt.close()
    print(f"Generated {out_path}")


def generate_fig2():
    fig, ax = plt.subplots(figsize=(7.6, 3.5), dpi=300)
    ax.axis("off")
    ax.set_xlim(0, 10.2)
    ax.set_ylim(0, 4.7)

    # Tier 1: Client UI
    ui_rect = patches.FancyBboxPatch(
        (0.25, 1.55), 1.85, 2.35,
        boxstyle="round,pad=0.06,rounding_size=0.10",
        facecolor="#EBF8FF", edgecolor="#2B6CB0", linewidth=1.4,
    )
    ax.add_patch(ui_rect)
    ax.text(1.175, 3.55, "Clinician UI\n(React 19 / Vite)", ha="center", va="center", fontsize=8.6, fontweight="bold", color="#1A365D")
    ax.text(1.175, 2.40, "• Consultation Intake\n• Safety Gate Audit\n• ADR Risk & Conformal\n• HGNN Event Profile\n• Ranked Alternatives", ha="center", va="center", fontsize=7.3, color="#2D3748", linespacing=1.35)

    # Tier 2: Express 5 API Gateway
    api_rect = patches.FancyBboxPatch(
        (3.0, 1.35), 2.3, 2.95,
        boxstyle="round,pad=0.06,rounding_size=0.10",
        facecolor="#F7FAFC", edgecolor="#2D3748", linewidth=1.4,
    )
    ax.add_patch(api_rect)
    ax.text(4.15, 3.92, "Backend API Gateway\n(Express 5 / Node.js)", ha="center", va="center", fontsize=8.6, fontweight="bold", color="#1A202C")
    ax.text(4.15, 2.55, "• Auth & Zod Schemas\n• DDInter BAN/Salt Maps\n• Tri-State Safety Gates\n• 50/30/20 Batch Ranker\n  (Chunks <= 30 / req)\n• Audit & Provenance", ha="center", va="center", fontsize=7.2, color="#2D3748", linespacing=1.35)

    # Tier 3: PostgreSQL + Prisma
    db_rect = patches.FancyBboxPatch(
        (2.35, 0.15), 3.60, 0.80,
        boxstyle="round,pad=0.05,rounding_size=0.08",
        facecolor="#FEFCBF", edgecolor="#B7791F", linewidth=1.3,
    )
    ax.add_patch(db_rect)
    ax.text(4.15, 0.55, "PostgreSQL + Prisma ORM (adapter-pg)\nConsultations, Audit Logs & Knowledge Tables", ha="center", va="center", fontsize=7.3, fontweight="bold", color="#744210", linespacing=1.25)

    # Tier 4: Curated Sources stored in PostgreSQL
    kb1_rect = patches.FancyBboxPatch(
        (5.95, 3.35), 1.85, 0.95,
        boxstyle="round,pad=0.05,rounding_size=0.08",
        facecolor="#E6FFFA", edgecolor="#2C7A7B", linewidth=1.2,
    )
    ax.add_patch(kb1_rect)
    ax.text(6.875, 3.95, "DDInter 2.0 (130,246)", ha="center", va="center", fontsize=7.8, fontweight="bold", color="#234E52")
    ax.text(6.875, 3.60, "Pairwise DDI Pairs\n& BAN/Salt Lookup", ha="center", va="center", fontsize=6.8, color="#285E61", linespacing=1.2)

    kb2_rect = patches.FancyBboxPatch(
        (5.95, 2.15), 1.85, 0.95,
        boxstyle="round,pad=0.05,rounding_size=0.08",
        facecolor="#E6FFFA", edgecolor="#2C7A7B", linewidth=1.2,
    )
    ax.add_patch(kb2_rect)
    ax.text(6.875, 2.75, "DrugCentral (11012023)", ha="center", va="center", fontsize=7.8, fontweight="bold", color="#234E52")
    ax.text(6.875, 2.40, "12,019 Ind. | 27,730 Dis.\nCrosswalk Synonyms", ha="center", va="center", fontsize=6.8, color="#285E61", linespacing=1.2)

    # Tier 5: Python ML Microservice
    ml_rect = patches.FancyBboxPatch(
        (8.15, 0.40), 1.85, 3.90,
        boxstyle="round,pad=0.06,rounding_size=0.10",
        facecolor="#EDF2F7", edgecolor="#4A5568", linewidth=1.4,
    )
    ax.add_patch(ml_rect)
    ax.text(9.075, 4.02, "ML Service (FastAPI)", ha="center", va="center", fontsize=8.4, fontweight="bold", color="#1A202C")

    bridge_rect = patches.FancyBboxPatch(
        (8.28, 3.25), 1.59, 0.55,
        boxstyle="round,pad=0.03,rounding_size=0.06",
        facecolor="#C6F6D5", edgecolor="#22543D", linewidth=1.0,
    )
    ax.add_patch(bridge_rect)
    ax.text(9.075, 3.52, "7-Level Vocab Bridge\n(Pre-Inference Only)", ha="center", va="center", fontsize=6.6, fontweight="bold", color="#22543D")

    lgb_rect = patches.FancyBboxPatch(
        (8.28, 1.80), 1.59, 1.30,
        boxstyle="round,pad=0.03,rounding_size=0.06",
        facecolor="#FFFFFF", edgecolor="#3182CE", linewidth=1.1,
    )
    ax.add_patch(lgb_rect)
    ax.text(9.075, 2.90, "Frozen LightGBM", ha="center", va="center", fontsize=7.6, fontweight="bold", color="#2B6CB0")
    ax.text(9.075, 2.30, "• 15,369 Features\n• Isotonic + 20 Boot.\n• Split Conformal\n  (qHat = 0.7083)", ha="center", va="center", fontsize=6.5, color="#2D3748", linespacing=1.25)

    hgnn_rect = patches.FancyBboxPatch(
        (8.28, 0.55), 1.59, 1.10,
        boxstyle="round,pad=0.03,rounding_size=0.06",
        facecolor="#FFFFFF", edgecolor="#805AD5", linewidth=1.1,
    )
    ax.add_patch(hgnn_rect)
    ax.text(9.075, 1.45, "Baseline HGNN (Ep. 20)", ha="center", va="center", fontsize=7.3, fontweight="bold", color="#553C9A")
    ax.text(9.075, 0.96, "• 4 Nodes / 10 Edges\n• 100 MedDRA Events\n• rankingInfluence=none", ha="center", va="center", fontsize=6.4, color="#2D3748", linespacing=1.25)

    # Arrows cleanly routed with zero box intersections
    ax.annotate("", xy=(2.96, 2.72), xytext=(2.14, 2.72), arrowprops=dict(arrowstyle="<|-|>", color="#2B6CB0", lw=1.5))
    ax.text(2.55, 2.84, "HTTPS/REST", ha="center", va="bottom", fontsize=6.4, color="#2B6CB0")

    ax.annotate("", xy=(4.15, 0.98), xytext=(4.15, 1.32), arrowprops=dict(arrowstyle="<|-|>", color="#B7791F", lw=1.4))

    ax.annotate("", xy=(5.92, 3.82), xytext=(5.34, 3.55), arrowprops=dict(arrowstyle="<|-|>", color="#2C7A7B", lw=1.3))
    ax.annotate("", xy=(5.92, 2.62), xytext=(5.34, 2.62), arrowprops=dict(arrowstyle="<|-|>", color="#2C7A7B", lw=1.3))

    # ML RPC arrow routed cleanly below DrugCentral box (y=1.60 -> 1.60)
    ax.annotate("", xy=(8.12, 1.60), xytext=(5.34, 1.60), arrowprops=dict(arrowstyle="<|-|>", color="#4A5568", lw=1.5))
    ax.text(6.73, 1.38, "Internal Loopback HTTP (:8000)", ha="center", va="top", fontsize=6.8, color="#4A5568", fontweight="bold")

    plt.tight_layout()
    out_path = DOCS_DIR / "fig2_architecture.png"
    plt.savefig(out_path, dpi=300, bbox_inches="tight")
    plt.close()
    print(f"Generated {out_path}")


def generate_fig3():
    fig, ax = plt.subplots(figsize=(7.8, 3.65), dpi=300)
    ax.axis("off")
    ax.set_xlim(0, 10.6)
    ax.set_ylim(0, 4.9)

    in_rect = patches.FancyBboxPatch(
        (0.15, 2.0), 1.40, 1.25,
        boxstyle="round,pad=0.06,rounding_size=0.10",
        facecolor="#EBF8FF", edgecolor="#2B6CB0", linewidth=1.4,
    )
    ax.add_patch(in_rect)
    ax.text(0.85, 2.85, "Source Input", ha="center", va="center", fontsize=8.2, fontweight="bold", color="#1A365D")
    ax.text(0.85, 2.35, "DDInter /\nDrugCentral /\nIndian Medicine", ha="center", va="center", fontsize=7.0, color="#2D3748")

    norm_rect = patches.FancyBboxPatch(
        (1.85, 2.0), 1.30, 1.25,
        boxstyle="round,pad=0.06,rounding_size=0.10",
        facecolor="#F7FAFC", edgecolor="#4A5568", linewidth=1.2,
    )
    ax.add_patch(norm_rect)
    ax.text(2.50, 2.85, "Canonical\nNormalize", ha="center", va="center", fontsize=7.8, fontweight="bold", color="#2D3748")
    ax.text(2.50, 2.30, "• NFKC Unicode\n• Uppercase\n• Parity Intact", ha="center", va="center", fontsize=6.6, color="#4A5568")

    ax.annotate("", xy=(1.82, 2.62), xytext=(1.58, 2.62), arrowprops=dict(arrowstyle="-|>", color="#4A5568", lw=1.4))

    bridge_rect = patches.FancyBboxPatch(
        (3.45, 0.30), 3.60, 4.25,
        boxstyle="round,pad=0.08,rounding_size=0.12",
        facecolor="#EDF2F7", edgecolor="#2C7A7B", linewidth=1.5,
    )
    ax.add_patch(bridge_rect)
    ax.text(5.25, 4.30, "Vocabulary-Aware Terminology Bridge", ha="center", va="center", fontsize=8.6, fontweight="bold", color="#234E52")
    ax.text(5.25, 4.02, "(Pre-Inference 7-Tier Safety-Bounded Hierarchy)", ha="center", va="center", fontsize=7.0, fontstyle="italic", color="#285E61")

    levels = [
        ("L1. Exact Vocabulary Match", "Direct lookup against frozen model vocabulary"),
        ("L2. Curated Aliases", "BAN/USAN & concept aliases (Salbutamol -> Albuterol)"),
        ("L3. Orthographic Variants", "UK/US rules (Diarrhea <-> Diarrhoea; Sulph <-> Sulf)"),
        ("L4. Combo & MedDRA Reorder", "Combo split/token sigs & sorted MedDRA inversions"),
        ("L5. Safe Salt / Prepositions", "Route-guarded salt stripping; stopword reordering"),
        ("L6. DrugCentral Crosswalk", "Unique struct_id synonym map (no multi-struct noise)"),
    ]

    for idx, (ltitle, ldesc) in enumerate(levels):
        ly = 3.38 - idx * 0.56
        lrect = patches.FancyBboxPatch(
            (3.60, ly), 3.30, 0.45,
            boxstyle="round,pad=0.03,rounding_size=0.06",
            facecolor="#FFFFFF", edgecolor="#CBD5E0", linewidth=1.0,
        )
        ax.add_patch(lrect)
        ax.text(3.70, ly + 0.30, ltitle, ha="left", va="center", fontsize=7.0, fontweight="bold", color="#2B6CB0")
        ax.text(3.70, ly + 0.12, ldesc, ha="left", va="center", fontsize=6.1, color="#4A5568")

    ax.annotate("", xy=(3.42, 2.62), xytext=(3.18, 2.62), arrowprops=dict(arrowstyle="-|>", color="#4A5568", lw=1.4))

    froz_rect = patches.FancyBboxPatch(
        (7.35, 1.85), 1.35, 1.55,
        boxstyle="round,pad=0.06,rounding_size=0.10",
        facecolor="#FEFCBF", edgecolor="#B7791F", linewidth=1.4,
    )
    ax.add_patch(froz_rect)
    ax.text(8.025, 3.05, "Validate Frozen\nVocabularies", ha="center", va="center", fontsize=7.5, fontweight="bold", color="#744210")
    ax.text(8.025, 2.30, "• 4,358 Cand.\n• 4,999 Ind.\n• 1,000 Meds\n(15,369 Feats)", ha="center", va="center", fontsize=6.5, color="#744210", linespacing=1.25)

    ax.annotate("", xy=(7.32, 2.62), xytext=(7.08, 2.62), arrowprops=dict(arrowstyle="-|>", color="#4A5568", lw=1.4))

    res_rect = patches.FancyBboxPatch(
        (9.18, 2.95), 1.25, 1.15,
        boxstyle="round,pad=0.05,rounding_size=0.08",
        facecolor="#C6F6D5", edgecolor="#22543D", linewidth=1.3,
    )
    ax.add_patch(res_rect)
    ax.text(9.805, 3.78, "RESOLVED", ha="center", va="center", fontsize=7.6, fontweight="bold", color="#22543D")
    ax.text(9.805, 3.30, "FeatureBuilder\n-> LightGBM /\nHGNN Allowed", ha="center", va="center", fontsize=6.6, color="#22543D")

    unres_rect = patches.FancyBboxPatch(
        (9.18, 0.85), 1.25, 1.25,
        boxstyle="round,pad=0.05,rounding_size=0.08",
        facecolor="#FED7D7", edgecolor="#742A2A", linewidth=1.3,
    )
    ax.add_patch(unres_rect)
    ax.text(9.805, 1.75, "L7 FAIL-CLOSED", ha="center", va="center", fontsize=7.4, fontweight="bold", color="#742A2A")
    ax.text(9.805, 1.22, "UNRESOLVED /\nAMBIGUOUS ->\nNo Safe 0 Risk", ha="center", va="center", fontsize=6.5, color="#742A2A")

    ax.annotate("", xy=(9.14, 3.52), xytext=(8.74, 2.85), arrowprops=dict(arrowstyle="-|>", color="#22543D", lw=1.4))
    ax.text(8.88, 3.68, "Unique", ha="center", va="bottom", fontsize=6.3, color="#22543D", fontweight="bold")

    ax.annotate("", xy=(9.14, 1.48), xytext=(8.74, 2.38), arrowprops=dict(arrowstyle="-|>", color="#742A2A", lw=1.4))
    ax.text(8.78, 1.45, "None /\nMulti", ha="center", va="top", fontsize=6.2, color="#742A2A", fontweight="bold")

    plt.tight_layout()
    out_path = DOCS_DIR / "fig3_bridge.png"
    plt.savefig(out_path, dpi=300, bbox_inches="tight")
    plt.close()
    print(f"Generated {out_path}")


def generate_fig4():
    fig, ax = plt.subplots(figsize=(7.6, 3.15), dpi=300)
    ax.axis("off")
    ax.set_xlim(0, 10.2)
    ax.set_ylim(0, 3.9)

    c_rect = patches.FancyBboxPatch((0.20, 2.05), 1.35, 1.05, boxstyle="round,pad=0.06,rounding_size=0.10", facecolor="#EBF8FF", edgecolor="#2B6CB0", linewidth=1.4)
    ax.add_patch(c_rect)
    ax.text(0.875, 2.75, "Candidate\nAlternative", ha="center", va="center", fontsize=7.8, fontweight="bold", color="#1A365D")
    ax.text(0.875, 2.30, "DrugCentral\nIndication Match", ha="center", va="center", fontsize=6.6, color="#2D3748")

    ddi_rect = patches.FancyBboxPatch((1.90, 1.95), 1.85, 1.25, boxstyle="round,pad=0.06,rounding_size=0.10", facecolor="#F7FAFC", edgecolor="#2D3748", linewidth=1.4)
    ax.add_patch(ddi_rect)
    ax.text(2.825, 2.88, "Gate 1: DDInter DDI", ha="center", va="center", fontsize=7.8, fontweight="bold", color="#1A202C")
    ax.text(2.825, 2.35, "• Major -> Exclude\n• Unresolved -> Review\n• Minor/Mod/Empty -> Pass", ha="center", va="center", fontsize=6.4, color="#2D3748", linespacing=1.25)

    dis_rect = patches.FancyBboxPatch((4.15, 1.95), 1.85, 1.25, boxstyle="round,pad=0.06,rounding_size=0.10", facecolor="#F7FAFC", edgecolor="#2D3748", linewidth=1.4)
    ax.add_patch(dis_rect)
    ax.text(5.075, 2.88, "Gate 2: Drug-Disease", ha="center", va="center", fontsize=7.8, fontweight="bold", color="#1A202C")
    ax.text(5.075, 2.35, "• High -> Exclude\n• Incomplete -> Review\n• Low/Mod/None -> Pass", ha="center", va="center", fontsize=6.4, color="#2D3748", linespacing=1.25)

    ml_rect = patches.FancyBboxPatch((6.40, 1.95), 1.65, 1.25, boxstyle="round,pad=0.06,rounding_size=0.10", facecolor="#E6FFFA", edgecolor="#2C7A7B", linewidth=1.4)
    ax.add_patch(ml_rect)
    ax.text(7.225, 2.88, "ML Adverse Risk", ha="center", va="center", fontsize=7.8, fontweight="bold", color="#234E52")
    ax.text(7.225, 2.35, "• LightGBM Batch <= 30\n• Upper Bootstrap Bound\n• Conformal Set Context", ha="center", va="center", fontsize=6.4, color="#285E61", linespacing=1.25)

    rank_rect = patches.FancyBboxPatch((8.45, 1.85), 1.55, 1.45, boxstyle="round,pad=0.06,rounding_size=0.10", facecolor="#C6F6D5", edgecolor="#22543D", linewidth=1.5)
    ax.add_patch(rank_rect)
    ax.text(9.225, 2.95, "Composite Rank", ha="center", va="center", fontsize=7.8, fontweight="bold", color="#22543D")
    ax.text(9.225, 2.32, "0.50 * AdjLGBM\n+ 0.30 * DdiRisk\n+ 0.20 * DiseaseRisk\n(Deterministic Sort)", ha="center", va="center", fontsize=6.4, color="#22543D", linespacing=1.25)

    # Bottom terminal boxes aligned directly under gates with zero crossed lines
    notrec_rect = patches.FancyBboxPatch((2.15, 0.25), 2.50, 0.80, boxstyle="round,pad=0.05,rounding_size=0.08", facecolor="#FED7D7", edgecolor="#742A2A", linewidth=1.3)
    ax.add_patch(notrec_rect)
    ax.text(3.40, 0.77, "NOT RECOMMENDED", ha="center", va="center", fontsize=7.5, fontweight="bold", color="#742A2A")
    ax.text(3.40, 0.48, "Excluded prior to ML scoring", ha="center", va="center", fontsize=6.4, color="#742A2A")

    review_rect = patches.FancyBboxPatch((5.05, 0.25), 2.55, 0.80, boxstyle="round,pad=0.05,rounding_size=0.08", facecolor="#FEFCBF", edgecolor="#B7791F", linewidth=1.3)
    ax.add_patch(review_rect)
    ax.text(6.325, 0.77, "REQUIRES CLINICAL REVIEW", ha="center", va="center", fontsize=7.5, fontweight="bold", color="#744210")
    ax.text(6.325, 0.48, "Unresolved or failed lookup", ha="center", va="center", fontsize=6.4, color="#744210")

    # Main horizontal pass arrows
    ax.annotate("", xy=(1.86, 2.58), xytext=(1.58, 2.58), arrowprops=dict(arrowstyle="-|>", color="#4A5568", lw=1.4))
    ax.annotate("", xy=(4.11, 2.58), xytext=(3.78, 2.58), arrowprops=dict(arrowstyle="-|>", color="#22543D", lw=1.4))
    ax.annotate("", xy=(6.36, 2.58), xytext=(6.03, 2.58), arrowprops=dict(arrowstyle="-|>", color="#22543D", lw=1.4))
    ax.annotate("", xy=(8.41, 2.58), xytext=(8.08, 2.58), arrowprops=dict(arrowstyle="-|>", color="#22543D", lw=1.4))

    # Straight non-crossing down arrows to NOT RECOMMENDED
    ax.annotate("", xy=(2.75, 1.09), xytext=(2.75, 1.92), arrowprops=dict(arrowstyle="-|>", color="#742A2A", lw=1.3, linestyle="--"))
    ax.text(2.67, 1.50, "Major\nDDI", ha="right", va="center", fontsize=6.3, color="#742A2A", fontweight="bold")

    ax.annotate("", xy=(4.42, 1.09), xytext=(4.42, 1.92), arrowprops=dict(arrowstyle="-|>", color="#742A2A", lw=1.3, linestyle="--"))
    ax.text(4.35, 1.50, "High\nRestr.", ha="right", va="center", fontsize=6.3, color="#742A2A", fontweight="bold")

    # Non-crossing arrows to REQUIRES CLINICAL REVIEW (Gate 1 routed overhead; Gate 2 straight down)
    ax.annotate("", xy=(5.60, 1.09), xytext=(5.60, 1.92), arrowprops=dict(arrowstyle="-|>", color="#B7791F", lw=1.3, linestyle=":"))
    ax.plot([2.825, 2.825, 6.20], [3.23, 3.60, 3.60], color="#B7791F", lw=1.3, linestyle=":")
    ax.plot([6.20, 6.20], [3.60, 1.09], color="#B7791F", lw=1.3, linestyle=":")
    ax.annotate("", xy=(6.20, 1.09), xytext=(6.20, 1.40), arrowprops=dict(arrowstyle="-|>", color="#B7791F", lw=1.3, linestyle=":"))
    ax.text(4.50, 3.66, "Unresolved Term / Lookup Failure", ha="center", va="bottom", fontsize=6.3, color="#744210", fontweight="bold")

    plt.tight_layout()
    out_path = DOCS_DIR / "fig4_safety_gate.png"
    plt.savefig(out_path, dpi=300, bbox_inches="tight")
    plt.close()
    print(f"Generated {out_path}")


def generate_fig5():
    fig, ax = plt.subplots(figsize=(7.6, 2.75), dpi=300)
    ax.axis("off")
    ax.set_xlim(0, 10.2)
    ax.set_ylim(0, 3.7)

    ax.text(0.2, 3.35, "Chronological FAERS Data Partitions (18 Quarters: 2022Q1 - 2026Q2, 6,309,764 Unique Cases)", ha="left", va="center", fontsize=8.6, fontweight="bold", color="#1A365D")

    # LightGBM Bar
    ax.text(0.2, 2.58, "Primary LightGBM Pipeline (Deployed Production Bundle):", ha="left", va="center", fontsize=8.0, fontweight="bold", color="#2D3748")
    ax.add_patch(patches.Rectangle((0.2, 1.85), 5.6, 0.52, facecolor="#2B6CB0", edgecolor="#1A365D", linewidth=1.0))
    ax.text(3.0, 2.11, "Final Fit: 2022Q1–2025Q2 (4,910,268 Reports)", ha="center", va="center", fontsize=7.3, color="white", fontweight="bold")

    ax.add_patch(patches.Rectangle((5.8, 1.85), 1.05, 0.52, facecolor="#4299E1", edgecolor="#2B6CB0", linewidth=1.0))
    ax.text(6.325, 2.11, "Isotonic\n2025Q3", ha="center", va="center", fontsize=6.4, color="white", fontweight="bold")

    ax.add_patch(patches.Rectangle((6.85, 1.85), 1.15, 0.52, facecolor="#63B3ED", edgecolor="#3182CE", linewidth=1.0))
    ax.text(7.425, 2.11, "Conf/0.389\n2025Q4", ha="center", va="center", fontsize=6.4, color="#1A202C", fontweight="bold")

    ax.add_patch(patches.Rectangle((8.0, 1.85), 2.0, 0.52, facecolor="#38A169", edgecolor="#22543D", linewidth=1.0))
    ax.text(9.0, 2.11, "Locked Holdout\n2026Q1–Q2 (696K)", ha="center", va="center", fontsize=6.6, color="white", fontweight="bold")

    # HGNN Bar (Accurate epoch-20 status)
    ax.text(0.2, 1.25, "Supplementary HGNN Event Profile (Epoch-20 Baseline, AUDIT_PENDING, rankingInfluence=none):", ha="left", va="center", fontsize=8.0, fontweight="bold", color="#2D3748")
    ax.add_patch(patches.Rectangle((0.2, 0.50), 4.65, 0.52, facecolor="#805AD5", edgecolor="#553C9A", linewidth=1.0))
    ax.text(2.525, 0.76, "Train Split: 2022Q1–2024Q4 (4,271,984)", ha="center", va="center", fontsize=7.1, color="white", fontweight="bold")

    ax.add_patch(patches.Rectangle((4.85, 0.50), 1.95, 0.52, facecolor="#9F7AEA", edgecolor="#553C9A", linewidth=1.0))
    ax.text(5.825, 0.76, "Selection Val (Ep. 20)\n2025Q1–Q2 (638K)", ha="center", va="center", fontsize=6.4, color="white", fontweight="bold")

    ax.add_patch(patches.Rectangle((6.80, 0.50), 3.20, 0.52, facecolor="#EDF2F7", edgecolor="#718096", linewidth=1.1, linestyle="--"))
    ax.text(8.40, 0.76, "2025Q3–Q4 Refit Incomplete;\n2026Q1–Q2 Audit Pending", ha="center", va="center", fontsize=6.4, color="#2D3748", fontweight="bold")

    plt.tight_layout()
    out_path = DOCS_DIR / "fig5_timeline.png"
    plt.savefig(out_path, dpi=300, bbox_inches="tight")
    plt.close()
    print(f"Generated {out_path}")


def generate_fig6():
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.8, 3.0), dpi=300)

    # Panel A: 2025Q3 Reliability Curve + Conformal Summary
    mean_pred = [0.0837, 0.1511, 0.3120, 0.4552, 0.5575, 0.6766, 0.7787, 0.8707, 0.9235, 0.9712]
    frac_pos = [0.0837, 0.1511, 0.3120, 0.4552, 0.5575, 0.6766, 0.7787, 0.8707, 0.9235, 0.9712]
    ax1.plot([0, 1], [0, 1], "--", color="#718096", lw=1.1, label="Perfect Calibration")
    ax1.plot(mean_pred, frac_pos, "o-", color="#2B6CB0", lw=1.6, ms=4.5, label="2025Q3 Isotonic Calib.\n(Brier 0.1515, ECE ~0)")
    ax1.set_title("(a) Isotonic Reliability & 2026 Holdout Shift", fontsize=8.4, fontweight="bold", color="#1A365D")
    ax1.set_xlabel("Mean Predicted Probability", fontsize=7.8)
    ax1.set_ylabel("Empirical Serious Fraction", fontsize=7.8)
    ax1.set_xlim(0, 1.02)
    ax1.set_ylim(0, 1.02)
    ax1.grid(True, linestyle=":", alpha=0.5)
    ax1.legend(loc="upper left", fontsize=6.8, frameon=True)
    ax1.text(0.42, 0.14, "2026Q1–Q2 Holdout (696K):\nECE = 0.0358 | Brier = 0.1743\nConf. Serious = 93.06%\nConf. Non-Serious = 80.95%", fontsize=6.5, bbox=dict(boxstyle="round,pad=0.3", facecolor="#F7FAFC", edgecolor="#CBD5E0"))
    ax1.tick_params(labelsize=7.2)

    # Panel B: Pre-Inference Bridge Coverage Uplift (%)
    labels = ["DC Ind.\n(n=2,566)", "Med Gen.\n(n=1,348)", "Med Brand\n(n=7,465)", "DC Drug\n(n=2,723)"]
    exact_pct = [15.39, 36.35, 46.68, 54.61]
    bridge_pct = [19.29, 44.58, 55.78, 62.21]
    x = [0, 1, 2, 3]
    w = 0.34
    bars1 = ax2.bar([i - w / 2 for i in x], exact_pct, width=w, color="#A0AEC0", label="L1 Exact Match")
    bars2 = ax2.bar([i + w / 2 for i in x], bridge_pct, width=w, color="#2C7A7B", label="L1–L6 Bridge")

    for b in bars1:
        ax2.text(b.get_x() + b.get_width() / 2, b.get_height() + 1.0, f"{b.get_height():.1f}%", ha="center", va="bottom", fontsize=6.2, color="#4A5568")
    for b in bars2:
        ax2.text(b.get_x() + b.get_width() / 2, b.get_height() + 1.0, f"{b.get_height():.1f}%", ha="center", va="bottom", fontsize=6.2, color="#234E52", fontweight="bold")

    ax2.set_title("(b) Terminology Bridge Recall on Frozen Vocabs", fontsize=8.4, fontweight="bold", color="#1A365D")
    ax2.set_ylabel("Supported Vocabulary Coverage (%)", fontsize=7.8)
    ax2.set_xticks(x)
    ax2.set_xticklabels(labels, fontsize=7.0)
    ax2.set_ylim(0, 74)
    ax2.grid(True, axis="y", linestyle=":", alpha=0.5)
    ax2.legend(loc="upper left", fontsize=6.8, frameon=True)
    ax2.tick_params(labelsize=7.2)

    plt.tight_layout()
    out_path = DOCS_DIR / "fig6_empirical_results.png"
    plt.savefig(out_path, dpi=300, bbox_inches="tight")
    plt.close()
    print(f"Generated {out_path}")


if __name__ == "__main__":
    generate_fig1()
    generate_fig2()
    generate_fig3()
    generate_fig4()
    generate_fig5()
    generate_fig6()
