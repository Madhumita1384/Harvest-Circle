"""Build the Sai University CDS301 project report (template format) for HarvestCircle.

    python docs/build_sai_report.py            -> docs/SaiUniversity_CDS301_HarvestCircle_Report.docx
Every number below is read from the project's own outputs (ml/artifacts/metadata.json, ml/reports/*,
backend/tests/RESULTS.md) or was measured in the recorded end-to-end demo. Team/faculty details are
left as highlighted placeholders: they must be filled in by the students.
"""
import json
import shutil
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from docx import Document  # noqa: E402
from docx.enum.section import WD_SECTION  # noqa: E402
from docx.enum.table import WD_TABLE_ALIGNMENT  # noqa: E402
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_COLOR_INDEX  # noqa: E402
from docx.oxml import OxmlElement  # noqa: E402
from docx.oxml.ns import qn  # noqa: E402
from docx.shared import Inches, Pt, RGBColor  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402
from PIL import Image  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
ASSETS = DOCS / "report_assets"
ML = ROOT / "ml"
OUT = DOCS / "SaiUniversity_CDS301_HarvestCircle_Report.docx"

BLUE = RGBColor(0x36, 0x5F, 0x91)
DARK = RGBColor(0x1F, 0x4E, 0x79)
GREY = RGBColor(0x69, 0x73, 0x7D)
BODY_FONT = "Times New Roman"
HEAD_FONT = "Calibri"

META = json.loads((ML / "artifacts" / "metadata.json").read_text())
T = META["metrics"]["test"]
V = META["metrics"]["val"]

# ---------------------------------------------------------------- assets
def prepare_assets(shots: dict[str, str]) -> None:
    ASSETS.mkdir(parents=True, exist_ok=True)
    crops = {"form": (0, 130, 1120, 765), "compare": (0, 130, 1120, 765), "farmer_offer": (0, 160, 1120, 765),
             "prices": (0, 85, 1120, 765), "admin": (0, 130, 1120, 765), "model": (0, 130, 1120, 640)}
    for name, src in shots.items():
        if src and Path(src).exists():
            img = Image.open(src).convert("RGB")
            box = crops[name]
            img.crop((box[0], box[1], min(box[2], img.width), min(box[3], img.height))).save(ASSETS / f"{name}.png")
    for f in ("training_curves.png", "error_by_horizon.png", "sample_forecasts.png"):
        shutil.copy(ML / "reports" / f, ASSETS / f)
    shutil.copy(DOCS / "architecture.png", ASSETS / "architecture.png")
    draw_model_diagram(ASSETS / "model_architecture.png")


def draw_model_diagram(path: Path) -> None:
    fig, ax = plt.subplots(figsize=(10, 2.6))
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 26)
    ax.axis("off")
    boxes = [
        (1, 13, 17, 11, "Input window\n28 days × 7 features\nlog modal/min/max (std.),\nobserved mask, gap,\nday-of-week sin/cos", "#eef8f0"),
        (1, 1, 17, 10, "Embeddings\ncommodity (3→4)\nmarket (31→4)\nrepeated per time step", "#fff8e6"),
        (23, 7, 14, 12, "Concatenate\n28 × 15", "#f7f3ef"),
        (42, 7, 15, 12, "GRU\n1 layer, 32 units\n(last hidden state)", "#d6efdb"),
        (62, 7, 14, 12, "Dense 32 + ReLU\nDropout 0.3\nDense 21", "#d6efdb"),
        (81, 7, 18, 12, "7 days × 3 quantiles\nP10 ≤ P50 ≤ P90\n(softplus offsets)\n→ Δ log-price → ₹/quintal", "#fff8e6"),
    ]
    for x, y, w, h, txt, col in boxes:
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.3", fc=col, ec="#1f6b3a", lw=1.4))
        ax.text(x + w / 2, y + h / 2, txt, ha="center", va="center", fontsize=8.5)
    for (x1, y1), (x2, y2) in [((18.5, 18.5), (22.7, 14)), ((18.5, 6), (22.7, 11)), ((37.3, 13), (41.7, 13)),
                               ((57.3, 13), (61.7, 13)), ((76.3, 13), (80.7, 13))]:
        ax.annotate("", xy=(x2, y2), xytext=(x1, y1), arrowprops=dict(arrowstyle="->", lw=1.4, color="#1f6b3a"))
    ax.text(50, 0.2, "Loss: pinball (quantile) loss on observed target days only · 6,589 trainable parameters",
            ha="center", fontsize=8.5, style="italic")
    fig.tight_layout()
    fig.savefig(path, dpi=200)
    plt.close(fig)


# ---------------------------------------------------------------- docx helpers
def set_cell_bg(cell, hex_color: str) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_color)
    tcPr.append(shd)


def run(p, text, bold=False, italic=False, size=11, color=None, font=BODY_FONT, highlight=False):
    r = p.add_run(text)
    r.bold, r.italic = bold, italic
    r.font.size = Pt(size)
    r.font.name = font
    r._element.rPr.rFonts.set(qn("w:eastAsia"), font)
    if color is not None:
        r.font.color.rgb = color
    if highlight:
        r.font.highlight_color = WD_COLOR_INDEX.YELLOW
    return r


def para(doc, text="", bold_label=None, size=11, align=None, space_after=4, italic=False):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.line_spacing = 1.0
    if align:
        p.alignment = align
    if bold_label:
        run(p, bold_label + " ", bold=True, size=size)
    if text:
        add_rich(p, text, size=size, italic=italic)
    return p


def add_rich(p, text, size=11, italic=False):
    """**bold** and [[placeholder]] (yellow highlight) inline markup."""
    import re
    for part in re.split(r"(\*\*.+?\*\*|\[\[.+?\]\])", text):
        if not part:
            continue
        if part.startswith("**"):
            run(p, part[2:-2], bold=True, size=size, italic=italic)
        elif part.startswith("[["):
            run(p, "[" + part[2:-2] + "]", size=size, highlight=True, italic=italic)
        else:
            run(p, part, size=size, italic=italic)


def bullets(doc, items, size=10.5):
    for it in items:
        p = doc.add_paragraph(style="List Bullet")
        p.paragraph_format.space_after = Pt(1)
        p.paragraph_format.line_spacing = 1.0
        add_rich(p, it, size=size)


def heading(doc, text, marks=None, size=14):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    run(p, text + (f"  |  {marks} Marks" if marks else ""), bold=True, size=size, color=BLUE, font=HEAD_FONT)
    return p


def table(doc, header, rows, widths=None, size=9.5, header_color="DEEAF6"):
    t = doc.add_table(rows=1, cols=len(header))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(header):
        c = t.rows[0].cells[i]
        c.text = ""
        run(c.paragraphs[0], h, bold=True, size=size, color=DARK)
        set_cell_bg(c, header_color)
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ""
            add_rich(cells[i].paragraphs[0], str(v), size=size)
    for r_ in t.rows:
        for c in r_.cells:
            for p in c.paragraphs:
                p.paragraph_format.space_after = Pt(0)
                p.paragraph_format.line_spacing = 1.0
    if widths:
        for r_ in t.rows:
            for i, w in enumerate(widths):
                r_.cells[i].width = Inches(w)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return t


def figure(doc, path, caption, width=6.3):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.keep_with_next = True
    p.add_run().add_picture(str(path), width=Inches(width))
    c = doc.add_paragraph()
    c.alignment = WD_ALIGN_PARAGRAPH.CENTER
    c.paragraph_format.space_after = Pt(6)
    run(c, caption, italic=True, size=9, color=GREY)


def figure_pair(doc, left, right, captions, width=3.1):
    t = doc.add_table(rows=2, cols=2)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, (img, cap) in enumerate(zip((left, right), captions)):
        cp = t.rows[0].cells[i].paragraphs[0]
        cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        cp.add_run().add_picture(str(img), width=Inches(width))
        cc = t.rows[1].cells[i].paragraphs[0]
        cc.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run(cc, cap, italic=True, size=8.5, color=GREY)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def footer(section):
    p = section.footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run(p, "SAI UNIVERSITY  |  DEEP LEARNING (CDS301)  |  PROJECT SUBMISSION", size=8, color=GREY)


def page_break(doc):
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


# ---------------------------------------------------------------- content
def build() -> None:
    doc = Document()
    st = doc.styles["Normal"]
    st.font.name = BODY_FONT
    st.font.size = Pt(11)
    st.element.rPr.rFonts.set(qn("w:eastAsia"), BODY_FONT)
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Inches(8.5), Inches(11)
    sec.left_margin = sec.right_margin = Inches(1)
    sec.top_margin, sec.bottom_margin = Inches(0.9), Inches(0.8)
    footer(sec)

    # ---------------- title page
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run().add_picture(str(ASSETS / "sai_logo.png"), width=Inches(2.2))
    for text, size, bold, color in [("School of Computing and Data Science", 14, True, None),
                                    ("BACHELOR OF TECHNOLOGY (B.TECH.)", 11, True, None),
                                    ("SEMESTER V  |  ACADEMIC YEAR 2026–27", 11, False, None),
                                    ("", 6, False, None),
                                    ("DEEP LEARNING (CDS301)", 18, True, DARK),
                                    ("PROJECT REPORT", 18, True, DARK), ("", 8, False, None),
                                    ("Project Title", 11, True, None)]:
        q = doc.add_paragraph()
        q.alignment = WD_ALIGN_PARAGRAPH.CENTER
        q.paragraph_format.space_after = Pt(4)
        if text:
            run(q, text, bold=bold, size=size, color=color)
    q = doc.add_paragraph()
    q.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run(q, "HarvestCircle", bold=True, size=24, color=DARK)
    q = doc.add_paragraph()
    q.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run(q, "A demand-driven farmer-to-consumer marketplace with GRU-based agricultural price forecasting "
           "(AGMARKNET, Tamil Nadu)", size=11)
    doc.add_paragraph()
    table(doc, ["Submitted By", "Registration / Roll Number"],
          [["[[Student 1 Name]]", "[[Roll Number]]"], ["[[Student 2 Name]]", "[[Roll Number]]"],
           ["[[Student 3 Name]]", "[[Roll Number]]"]], widths=[3.25, 3.25], size=11)
    for text, size, bold in [("Submitted To", 11, True), ("[[Faculty Name / Course Instructor]]", 12, False),
                             ("Department / School: Computing and Data Science", 11, False), ("", 6, False),
                             ("Submission Date: [[DD Month YYYY]]", 11, False)]:
        q = doc.add_paragraph()
        q.alignment = WD_ALIGN_PARAGRAPH.CENTER
        q.paragraph_format.space_after = Pt(3)
        if bold:
            run(q, text, bold=True, size=size)
        else:
            add_rich(q, text, size=size)
    page_break(doc)

    # ---------------- declaration + abstract
    heading(doc, "Student Declaration")
    para(doc, "We declare that the submitted work is our own, that datasets, pretrained models, code libraries and "
              "external sources are acknowledged, and that individual contributions are accurately reported.")
    para(doc, "Student signatures: ________________________          Date: ______________")
    para(doc, "Disclosure: an AI coding assistant was used during development and documentation; the team is "
              "responsible for, has reviewed, and can explain all submitted code, results and text.", size=10,
         italic=True)

    heading(doc, "Executive Summary / Abstract")
    para(doc, "Small and marginal farmers – about 86% of India’s operational holdings [9] – usually sell small lots "
              "through intermediaries, while households cannot tell nearby farmers what they need. **HarvestCircle** "
              "is a working web application that reverses the usual grocery flow: a consumer posts a specific "
              "requirement (e.g. 5 kg tomatoes tomorrow before 6 PM); eligible farmers within the chosen radius are "
              "notified, reply with real quantities, prices and timings, and the consumer chooses from a transparently "
              "ranked comparison. The farmer must confirm before stock is atomically reserved; a delivery agent "
              "collects with an order-specific QR code and hands over with the consumer’s OTP, with live GPS "
              "tracking only during the delivery. Direct listings and neighbourhood group buying are also supported. "
              "The Deep Learning component is a **global GRU** trained on **59,644 cleaned AGMARKNET wholesale prices** "
              "(92 market series; tomato, onion, brinjal; four Tamil Nadu districts) that forecasts the next 7 days "
              "as P10/P50/P90 quantiles. On an unseen test period (Jun–Nov 2026) it reduces MAE by "
              f"**{T['gru_mae_improvement_vs_persistence_%']}%** versus the previous-day baseline and by 14% versus a "
              f"7-day moving average, with {T['interval_p10_p90_coverage_%']}% interval coverage and "
              f"~{META['inference_latency_ms_cpu']} ms CPU inference. Farmers see it as a wholesale price reference "
              "while setting their own prices. The system (React + FastAPI + SQLAlchemy/SQLite, PostgreSQL-ready) "
              "runs locally with Docker/Render deployment files; 102 backend and 9 frontend automated tests pass. "
              "Target users are small farmers, urban households, local delivery partners and FPOs.")

    heading(doc, "Report Structure")
    para(doc, "1. Problem Identification and Market Analysis · 2. Related Work · 3. Deep Learning Model Development · "
              "4. Frontend · 5. Backend and Integration · 6. Architecture and Workflow · 7. Deployment, Testing and "
              "Evaluation · 8. Commercialization · 9. Team, Ethics and Limitations · 10. Conclusion, References and "
              "Appendices.", size=10.5)

    # ---------------- 1
    heading(doc, "1. Problem Identification and Market Analysis", 5)
    para(doc, "Small producers have weak bargaining power and little market-price information; "
              "consumers cannot express specific, time-bound demand to nearby producers; and vegetable prices are very "
              "volatile – in our own data the median ratio of the highest to the lowest modal price inside a single "
              "market over Jun–Nov 2026 was **3.96× for tomato**, 2.62× for onion and 2.68× for brinjal. We define "
              "impact through measurable platform indicators that the system already computes from live records: "
              "% of requests matched, median farmer response time, on-time delivery rate, delivery completion rate and "
              "farmer price relative to the mandi reference. (Prototype values are from demo data only and are not "
              "claims of real-world impact.)", bold_label="Problem statement and measurable impact.")
    para(doc, "Small and marginal farmers (primary sellers); urban/peri-urban households and "
              "small eateries (buyers); local two/three-wheeler delivery partners; Farmer Producer Organisations (FPOs) "
              "as aggregation partners; and platform administrators.", bold_label="Affected stakeholders and target users.")
    para(doc, "eNAM [5] digitises mandi trading but serves traders and commission agents, "
              "not households. Tamil Nadu’s Uzhavar Sandhai farmer markets [7] remove middlemen but require both "
              "parties to be at a fixed place and time, with no pre-ordering. Grocery and quick-commerce apps sell a "
              "curated inventory at platform-set prices; B2B agri-supply companies serve retailers. None lets a "
              "household post a specific requirement that nearby farmers answer with their own offers.",
         bold_label="Existing solutions, competitors and their limitations.")
    para(doc, "Secondary evidence only: the dominance of small holdings [9]; the existence of "
              "92 actively reporting farmer-market price series in just four districts (direct-sale channels are "
              "used); and the price volatility above. **Critical note:** we did not run a primary user survey – "
              "this is the weakest part of the market analysis and is the first step of the pilot plan (§8).",
         bold_label="Evidence of need and customer demand.")
    para(doc, "Matching and ranking are deliberately rule-based (transparent, auditable, "
              "no training data needed). Deep Learning is used where rules are insufficient: multi-step forecasting "
              "of noisy, non-linear price series with gaps across 92 markets, with calibrated uncertainty. A single "
              "global GRU with market/commodity embeddings learns shared dynamics and outputs quantiles; simple rules "
              f"(7-/28-day averages) were measurably worse (test MAE {T['overall']['ma7']['MAE']} and "
              f"{T['overall']['ma28']['MAE']} vs {T['overall']['gru']['MAE']} ₹/quintal). We also report honestly that "
              "the previous-day price is a strong baseline, so the GRU’s advantage is modest and mostly at 3–7 days.",
         bold_label="Justification: why Deep Learning rather than simple rule-based logic.")

    # ---------------- 2
    heading(doc, "2. Related Work and Existing Solutions")
    table(doc, ["Reference / product", "Approach", "Limitation / research gap"], [
        ["[1] LSTM (Hochreiter & Schmidhuber)", "Gated RNN for long-range dependencies", "More parameters than GRU; "
         "no built-in uncertainty"],
        ["[2] GRU (Cho et al.)", "Lighter gated RNN (update/reset gates)", "Proposed for translation; we apply it to "
         "short, gappy price series"],
        ["[3] DeepAR (Salinas et al.)", "One global probabilistic RNN across many related series", "Likelihood-based, "
         "data-hungry; we adopt the global idea with quantile loss + embeddings"],
        ["[4] Temporal Fusion Transformer (Lim et al.)", "Attention, multi-horizon quantile forecasts",
         "Too complex for ~2.4 years of data; reserved as future work"],
        ["[5] eNAM; [6] AGMARKNET portal", "Online mandi trading; daily price reporting", "B2B only; historical "
         "prices without forecasts or household demand"],
        ["[7] Uzhavar Sandhai", "Physical farmer-to-consumer markets", "Fixed place/time; no pre-orders, delivery "
         "or demand aggregation"],
    ], widths=[1.9, 2.2, 2.4])

    # ---------------- 3
    heading(doc, "3. Deep Learning Model Development", 10)
    para(doc, "A **global GRU** forecaster (one model for all 92 series) with commodity "
              "and market embeddings and **quantile outputs** (P10/P50/P90) for 7 days. GRU was chosen over LSTM for "
              "fewer parameters on a small dataset, over Transformers for data efficiency, and quantiles give the "
              "uncertainty band farmers see. CNN/autoencoder models do not fit this regression-over-time task.",
         bold_label="Selected architecture and rationale.")
    para(doc, "AGMARKNET “Variety-wise Daily Market Prices Data of Commodity” via data.gov.in "
              "(resource 35985678-0d79-46b4-9ed6-6f13308a1d24) [6], downloaded with our own API key by "
              "ml/fetch_agmarknet.py; Government Open Data License – India [8]. **78,743 raw rows → 59,644 clean daily "
              "observations** (Tomato 20,435 / Onion 20,028 / Brinjal 19,181; 31 Uzhavar Sandhai/APMC markets in "
              "Coimbatore, Madurai, Salem, Dindigul). This is regression, so there are no classes; the target is the "
              "modal price in ₹/quintal. The resource has **no arrival quantities**, so they could not be used.",
         bold_label="Dataset source, size, license and distribution.")
    para(doc, "Removed 3,284 exact duplicates; median-aggregated 296 same-day multi-variety "
              "rows; swapped 1 min>max row; removed 10 anomalies (> 2.5× or < 1/2.5× the 15-day rolling median); "
              "excluded sparse pre-2024 years (652 rows) and series with < 400 observations. Series were reindexed "
              "daily; gaps ≤ 7 days are forward-filled **with an observed-day mask**, longer gaps break sequences, and "
              "loss/metrics use real observed targets only. **Chronological split:** train "
              f"{META['splits']['train']}, validation {META['splits']['val']}, test {META['splits']['test']} "
              f"({META['splits']['windows']['train']:,} / {META['splits']['windows']['val']:,} / "
              f"{META['splits']['windows']['test']:,} windows). **Leakage prevention:** per-series standardisation "
              "uses training data only; training windows’ targets never enter validation/test; model selection used "
              "validation only.", bold_label="Preprocessing, split and leakage prevention.")
    figure(doc, ASSETS / "model_architecture.png", "Figure 1. GRU forecaster architecture (input 28 days → 7-day "
                                                   "P10/P50/P90). The model predicts the change from the last price, so "
                                                   "“no change” is the baseline it must beat.", width=6.4)
    table(doc, ["Hyper-parameter", "Value", "Hyper-parameter", "Value"], [
        ["Window / horizon", "28 days / 7 days", "GRU", "1 layer, 32 hidden units"],
        ["Embeddings", "commodity 4-d, market 4-d", "Dropout / weight decay", "0.3 / 1e-4"],
        ["Optimiser", "Adam, lr 5e-4, batch 256", "Early stopping", "patience 8 (val pinball loss)"],
        ["Loss", "Pinball, q = 0.1/0.5/0.9", "Parameters", "6,589"],
    ], widths=[1.5, 1.75, 1.5, 1.75])
    para(doc, "Four pre-declared configurations were compared and the best was selected on "
              "**validation MAE only**. The first model (64 units + month-of-year features) overfit after one epoch; "
              "removing month features (only ~1.5 years of training data) fixed this. Training ran on CPU (Intel "
              "i5-1135G7, 7.7 GB RAM, Windows 11; Python 3.15, PyTorch 2.15 CPU, pandas 3.1) in 123 s (21 epochs).",
         bold_label="Training procedure, hardware and software.")
    table(doc, ["Config", "Month feat.", "Hidden / layers", "Val MAE GRU", "Test MAE GRU", "Test coverage"], [
        ["A", "yes", "64 / 2", "346.1", "391.4", "74.7%"], ["B", "no", "64 / 2", "322.5", "381.6", "76.9%"],
        ["**C (selected)**", "no", "32 / 1", "**313.9**", "**377.6**", "**78.6%**"],
        ["D", "yes", "32 / 1", "333.5", "390.0", "79.5%"],
        ["Persistence baseline", "–", "–", "321.6", "390.1", "–"]], widths=[1.3, 0.9, 1.1, 1.0, 1.0, 1.1], size=9)
    para(doc, "MAE, RMSE (₹/quintal), MAPE, P10–P90 coverage (ideal 80%) and "
              "direction accuracy on moves > 2%, compared with previous-day, 7-day and 28-day mean baselines. "
              "**Correct example:** brinjal, Ammapet, 1 day ahead from 20 Sep 2026: actual ₹3,100, P50 ₹3,100. "
              "**Incorrect example:** brinjal, Anna Nagar, 6 days ahead from 10 Oct 2026: actual ₹1,400, P50 ₹3,544 "
              "(previous-day baseline ₹3,375 was also wrong) – a sudden crash no price-only model can anticipate. "
              "Per-series 1-day MAE ranged from ₹42.5 (onion, Athur) to ₹944.9 (brinjal, Dindigul).",
         bold_label="Evaluation metrics and examples.")
    table(doc, ["Metric", "Validation", "Test"], [
        ["MAE ₹/quintal – GRU (persistence)", f"{V['overall']['gru']['MAE']} ({V['overall']['persist']['MAE']})",
         f"{T['overall']['gru']['MAE']} ({T['overall']['persist']['MAE']})"],
        ["RMSE ₹/quintal – GRU (persistence)", f"{V['overall']['gru']['RMSE']} ({V['overall']['persist']['RMSE']})",
         f"{T['overall']['gru']['RMSE']} ({T['overall']['persist']['RMSE']})"],
        ["MAPE – GRU (persistence)", f"{V['overall']['gru']['MAPE_%']}% ({V['overall']['persist']['MAPE_%']}%)",
         f"{T['overall']['gru']['MAPE_%']}% ({T['overall']['persist']['MAPE_%']}%)"],
        ["MAE improvement vs persistence", f"{V['gru_mae_improvement_vs_persistence_%']}%",
         f"{T['gru_mae_improvement_vs_persistence_%']}%"],
        ["P10–P90 interval coverage", f"{V['interval_p10_p90_coverage_%']}%", f"{T['interval_p10_p90_coverage_%']}%"],
        ["Direction accuracy (moves > 2%)", f"{V['direction_accuracy_on_moves_gt2pct_%']}%",
         f"{T['direction_accuracy_on_moves_gt2pct_%']}%"],
        ["Inference time (model, CPU, 1 series)", f"{META['inference_latency_ms_cpu']} ms",
         f"{META['inference_latency_ms_cpu']} ms"],
        ["Forecast points evaluated", f"{V['n_points']:,}", f"{T['n_points']:,}"],
    ], widths=[2.8, 1.85, 1.85])
    figure_pair(doc, ASSETS / "training_curves.png", ASSETS / "error_by_horizon.png",
                ["Figure 2. Training and validation pinball loss.",
                 "Figure 3. Test MAE by horizon: GRU ≈ persistence at day 1, 3–5% better at days 3–7."])
    figure(doc, ASSETS / "sample_forecasts.png", "Figure 4. Unseen test period: actual price vs 1-day-ahead GRU P50 "
                                                 "and P10–P90 band for one market per crop.", width=4.6)
    para(doc, "ml/artifacts/gru_forecaster.pt (weights, vocabularies, per-series "
              "normalisation statistics, per-series test metrics) + metadata.json. The shared package ml/hc_forecast "
              "(features, model, predict) is imported by both training and the API, so preprocessing is identical "
              "in training and serving.", bold_label="Model checkpoint and integration.")

    # ---------------- 4
    heading(doc, "4. Frontend Design and Development", 7)
    para(doc, "React 19 + TypeScript (Vite), Tailwind CSS 4, Leaflet/OpenStreetMap, "
              "Recharts and i18next (English + Tamil). Role-based routes with server-checked guards: Consumer (home, "
              "browse/map, requests, group buys, orders), Farmer (dashboard, demand near me, my produce, orders, price & "
              "demand insights), Delivery agent (deliveries, earnings) and Admin (overview, users, agents, orders, "
              "deliveries, listings, complaints, model). Mobile-first: bottom navigation on phones, sidebar on desktop.",
         bold_label="Framework and page/navigation structure.")
    para(doc, "Numerical/text forms (crop, quantity, unit, date, time window, budget, "
              "price), location by GPS (with consent text and accuracy warning), address/PIN search or a draggable map "
              "pin (auto-fills village/district/state/PIN), camera QR scanning, 6-digit OTP, and photo upload.",
         bold_label="User input mechanism.")
    para(doc, "The prediction appears where decisions are made: on the farmer’s offer "
              "and listing forms (latest mandi price, 7-day P50 with P10–P90 band, distance to the reference market, "
              "data date, the series’ test MAPE and a disclaimer that the farmer sets the price), and in a market "
              "price explorer (history + forecast chart, table, latency, test MAE vs baseline). If the data is stale "
              "or insufficient, the UI states the reason instead of showing a number. Offers are shown with a 0–100 "
              "score and per-factor bars. Validation errors appear under the relevant field.",
         bold_label="Results view, confidence/visualisation and error messages.")
    para(doc, "JWT login with one-click demo accounts; role dashboards; order history with an "
              "audit trail; live notifications and tracking over WebSocket.",
         bold_label="Authentication, dashboard and history.")
    figure_pair(doc, ASSETS / "form.png", ASSETS / "compare.png",
                ["Figure 5. Input: consumer request with live eligibility check.",
                 "Figure 6. Result: transparently ranked farmer offers."])
    figure_pair(doc, ASSETS / "farmer_offer.png", ASSETS / "prices.png",
                ["Figure 7. Prediction in context: GRU reference while the farmer prices an offer.",
                 "Figure 8. Market price explorer: history, 7-day forecast, P10–P90, latency."])

    # ---------------- 5
    heading(doc, "5. Backend Development and Model Integration", 8)
    para(doc, "FastAPI with 99 documented OpenAPI endpoints (/docs), SQLAlchemy 2 ORM, "
              "Alembic migrations, Pydantic validation, WebSockets and a 60-second background rule engine.",
         bold_label="Backend framework, API endpoints and payloads.")
    table(doc, ["Endpoint", "Method", "Input / output", "Purpose"], [
        ["/api/prices/forecast", "GET", "commodity, market → 7× {date, p10, p50, p90}, data date, latency, test MAE",
         "GRU inference"],
        ["/api/prices/reference", "GET", "crop_id, lat, lng → nearest market, latest ₹/kg, forecast ₹/kg",
         "Price insight on forms"],
        ["/api/requests", "POST", "crop, qty, date, window, address → request + eligible farmer count / no-match help",
         "Demand-first request"],
        ["/api/requests/{id}/offers", "GET", "→ offers with score, factor values, weights", "Transparent ranking"],
        ["/api/farmer/orders/{id}/confirm", "POST", "batch_id → confirmed sub-order (stock reserved)",
         "Atomic reservation"],
        ["/api/agent/assignments/{id}/pickup | /deliver", "POST", "QR token | 6-digit OTP → status",
         "Verified hand-offs"],
        ["/api/auth/login, /register/{role}", "POST", "credentials → JWT + user", "Auth"],
        ["/api/ws, /api/ws/track/{id}", "WS", "token → pushes (notifications, location)", "Real-time"],
    ], widths=[1.8, 0.6, 2.7, 1.4], size=8.5)
    para(doc, "ml_service loads the checkpoint once → reads the last 28 days for the "
              "market from price_observations → builds the identical feature matrix (gaps masked; refuses if fewer "
              "than 14 real observations) → GRU forward pass → back-transforms to ₹/quintal (and ₹/kg for the UI) → "
              "caches the result keyed by model version + data date → returns forecast with provenance.",
         bold_label="Preprocessing → model inference → response generation.")
    para(doc, "Pydantic schemas with plain-language messages (e.g. Indian mobile numbers "
              "accepted as +91/0/spaces); bcrypt (cost 12) passwords; JWT; **server-side** role checks on every route "
              "(farmers cannot call admin APIs, unapproved agents get 403); login rate limiting; image uploads "
              "re-encoded with EXIF/GPS stripped; consistent 409/422 handling; idempotency keys against duplicate orders.",
         bold_label="Validation, exception handling and access control.")
    para(doc, "26 tables (users and role profiles, crops, inventory batches and reservations, "
              "requests, group purchases, offers, orders → seller sub-orders → items, delivery assignments and locations, "
              "price observations and forecasts, reviews, complaints, notifications, audit events). Overselling is "
              "prevented by a single conditional UPDATE (… WHERE total − reserved − sold ≥ q) plus a CHECK constraint; "
              "an 8-thread race test confirms it.", bold_label="Database schema/storage.")
    para(doc, "scripts/demo_flow.py runs request → 2 offers → ranking → selection → "
              "farmer confirmation → agent QR pickup → OTP delivery → GRU reference in 2.5 s; the same flow was "
              "performed manually in the browser (§6, Figures 5–8).",
         bold_label="Evidence of complete frontend-to-backend-to-prediction workflow.")

    # ---------------- 6
    heading(doc, "6. System Architecture and End-to-End Workflow")
    figure(doc, ASSETS / "architecture.png", "Figure 9. System architecture: browser clients, FastAPI services, "
                                             "database, storage, real-time hub, and the offline/online ML module.",
           width=5.7)
    para(doc, "Consumer Priya (R.S. Puram, Coimbatore) requested 5 kg tomatoes for the next "
              "day before 6 PM; 4 eligible farmers within 25 km were notified. Lakshmi offered 3 kg at ₹25/kg and "
              "Murugan 5 kg at ₹28/kg (each saw the GRU reference for the nearest market, Vadavalli Uzhavar Sandhai). "
              "The comparison ranked Lakshmi #1 (score 83.8) and Murugan #2 (53.2); the consumer chose Murugan for the "
              "full quantity. The order stayed “awaiting farmer confirmation” until Murugan confirmed in the Tamil UI "
              "and 5 kg was reserved. Agent Ravi accepted; a wrong QR was rejected, the correct one confirmed pickup; "
              "the consumer’s map showed live distance/ETA; a wrong OTP was rejected and the correct OTP completed "
              "delivery (₹140 produce + ₹73 delivery + ₹4.20 fee). Tracking stopped, earnings updated and the admin "
              "dashboard listed the transaction.", bold_label="End-to-end workflow example.")

    # ---------------- 7
    heading(doc, "7. Deployment, Testing and Evaluation", 8)
    para(doc, "**No public URL yet** (cloud credentials were not available during "
              "development). Functional local demo: double-click START_HARVESTCIRCLE.bat → http://127.0.0.1:5173 "
              "(API docs at :8000/docs); demo accounts use password Demo@1234. Deployment files are included: "
              "docker-compose.yml (PostgreSQL/PostGIS + API + nginx web) and render.yaml (Render blueprint).",
         bold_label="Deployment URL or functional local demo.")
    para(doc, "pip install torch (CPU) and -r backend/requirements.txt → alembic "
              "upgrade head → python -m app.seed → uvicorn app.main:app; npm install && npm run dev. Configuration is "
              "via environment variables (.env.example); production refuses to start without a strong JWT secret.",
         bold_label="Hosting platform, installation, dependencies and configuration.")
    table(doc, ["Test case", "Expected outcome", "Actual outcome", "Pass / Fail"], [
        ["Valid request (5 kg tomato, 25 km)", "Eligible farmers notified", "4 farmers notified; offers ranked", "Pass"],
        ["Invalid input (phone ‘123’, bad email)", "422 with field messages", "Plain-language error under each field",
         "Pass"],
        ["Two buyers race for last stock", "Only one reservation succeeds", "One 201, one 409; no oversell", "Pass"],
        ["Wrong pickup QR / wrong OTP", "Rejected; attempts limited", "HTTP 400; lock after 5 OTP attempts", "Pass"],
        ["No farmer in radius", "Explain, offer options, never invent", "Shows nearest farmer + distance", "Pass"],
        ["Location ping after delivery", "Tracking refused", "HTTP 409", "Pass"],
        ["End-to-end prediction", "Forecast with P10–P90 + provenance", "7-day quantiles, data date, latency", "Pass"],
        ["Automated suites", "All pass", "Backend 102/102, frontend 9/9", "Pass"],
    ], widths=[2.0, 1.75, 2.0, 0.75], size=9)
    para(doc, "Testing the app ourselves surfaced real issues that we fixed: phone numbers "
              "typed as +91 were rejected; there was no way to search a village on the map; laptop GPS was "
              "kilometres off without warning; a ‘minimum order’ equal to the whole batch blocked small orders; and "
              "a consumer whose address had moved to Madurai saw no farmers without explanation (now the nearest "
              "farmer and distance are shown). Median server latency (pytest, 9 samples): login 268 ms (bcrypt), "
              "browse listings 5.8 ms, create request 14.9 ms, rank offers 6.0 ms; GRU model 1.86 ms, first API "
              "forecast call 11–40 ms then cached.", bold_label="Usability tests, inference latency and reliability.")
    para(doc, "Inference is negligible on CPU (no GPU needed). Pilot hosting is "
              "assumed at ~₹15,000/month (§8). Limits: SQLite locally (PostgreSQL configured but not run here), "
              "in-memory rate limiter and single-process WebSockets (need Redis to scale out), simulated payments, "
              "SMS logged rather than sent, public OSRM/Nominatim services (rate-limited).",
         bold_label="Deployment cost, scalability, security and limitations.")
    figure(doc, ASSETS / "admin.png", "Figure 10. Working application: admin dashboard with outcome metrics computed "
                                      "live from database records (demo data).", width=4.6)

    # ---------------- 8
    heading(doc, "8. Commercialization and Business Plan", 8)
    para(doc, "Small/marginal farmers and FPOs get access to specific household demand, "
              "their own pricing, a free basic listing and a price reference; households get fresh produce at a "
              "transparent farmer price with delivery shown separately; local delivery partners get paid trips.",
         bold_label="Target customers and value proposition.")
    para(doc, "Demand-first requests, consent-based neighbourhood group buying, "
              "transparent ranking with a small-farmer boost, QR/OTP-verified hand-offs, and forecast-backed price "
              "insight. **No market-size figure is claimed** – it would need verified sources.",
         bold_label="Market opportunity and distinguishing features.")
    para(doc, "3% buyer-side platform fee on produce (as implemented); delivery fee "
              "(₹25 + ₹4/km) passed to the agent; free basic tools for farmers; optional premium farmer analytics and "
              "FPO partnership fees later.", bold_label="Revenue model and pricing.")
    table(doc, ["Cost / revenue item", "Monthly or one-time assumption", "Estimate (₹)"], [
        ["Development", "One-time; student team effort, not costed in cash", "0 (cash)"],
        ["Hosting + inference", "ASSUMPTION: small API instance, managed DB, storage, domain, monitoring; CPU inference",
         "≈15,000 / month"],
        ["Maintenance", "ASSUMPTION: part-time maintainer/support during pilot", "≈20,000 / month"],
        ["Price per customer", "3% of produce: ₹4.20 on a ₹140 order, ₹15 on a ₹500 basket; farmers free",
         "4.20 – 15 / order"],
    ], widths=[1.6, 3.4, 1.5])
    para(doc, "With UPI (assumed zero MDR) and ₹1 messaging per order, contribution is ₹3.20 on a ₹140 order and "
              "₹14 on a ₹500 basket, so covering ₹15,000/month of hosting needs ≈1,070 orders of ₹500. **Card "
              "payments make small orders loss-making (−₹0.66 on ₹140)** – so the pilot must use UPI and encourage "
              "group/larger baskets.", size=10.5)
    para(doc, "Pilot in one cluster (Coimbatore): recruit 20–30 farmers through an FPO or "
              "Uzhavar Sandhai and 100–200 households in 2–3 neighbourhoods; first run a short survey to validate "
              "need; measure the indicators in §1 for 8–12 weeks before expanding.",
         bold_label="Customer acquisition and pilot validation.")
    para(doc, "Risks: low farmer smartphone/digital literacy (Tamil UI, simple flows, "
              "FPO assistance), cold-start liquidity, delivery cost on small orders, and price data gaps. "
              "Sustainability depends on order density per cluster rather than geographic spread.",
         bold_label="Launch, growth, risks and sustainability.")
    heading(doc, "One-Page Business Model Canvas", size=12)
    table(doc, ["Key partners", "Key activities", "Value propositions"], [
        ["FPOs, Uzhavar Sandhai committees, local delivery partners, data.gov.in/AGMARKNET, UPI payment provider",
         "Matching requests to farmers, delivery coordination, price forecasting, trust & dispute handling",
         "Farmers: real demand + own pricing + price insight. Buyers: fresh, traceable, transparent offers"],
    ], widths=[2.15, 2.15, 2.2], size=9)
    table(doc, ["Key resources", "Customer relationships", "Customer segments"], [
        ["Platform code, GRU model and price data, farmer network, delivery partners",
         "Self-service app in Tamil/English, ratings, complaint resolution, FPO field support",
         "Small/marginal farmers, FPOs, urban households, small eateries"],
    ], widths=[2.15, 2.15, 2.2], size=9)
    table(doc, ["Channels", "Cost structure", "Revenue streams"], [
        ["Mobile web app, FPO meetings, neighbourhood groups, farmer markets",
         "Hosting, maintenance, support, messaging, customer acquisition (ASSUMPTION-based)",
         "3% buyer platform fee; later premium farmer analytics, FPO partnerships"],
    ], widths=[2.15, 2.15, 2.2], size=9)

    # ---------------- 9
    heading(doc, "9. Team Contributions, Ethics and Limitations")
    table(doc, ["Student", "Contribution / module", "Evidence (commit / file / feature)"], [
        ["[[Name 1]]", "[[e.g. Data pipeline & GRU model]]", "ml/fetch_agmarknet.py, ml/hc_forecast/, ml/train.py"],
        ["[[Name 2]]", "[[e.g. Backend API, matching, orders, delivery]]", "backend/app/routers, services, tests/"],
        ["[[Name 3]]", "[[e.g. Frontend UI, maps, i18n, testing/docs]]", "frontend/src/pages, components; docs/"],
    ], widths=[1.4, 2.6, 2.5])
    para(doc, "To be completed truthfully by the team – assign each module to whoever actually did it.", size=9.5,
         italic=True)
    para(doc, "AGMARKNET data under the Government Open Data License – India (attribution "
              "given) [8]; OpenStreetMap data © contributors (ODbL), Nominatim and OSRM used within their usage "
              "policies [10]; all libraries are open source. No pretrained models were used.",
         bold_label="Dataset permissions and legal use.")
    para(doc, "Location is requested only after an explanation, tracking runs only during "
              "an active delivery, and farmers see only an approximate buyer area; phone numbers are shown only to "
              "parties of an active order. Fairness: the small-farmer boost is small (weight 0.05) and disclosed; new "
              "farmers get a neutral reliability prior. Risk: farmers might treat the forecast as a price instruction – "
              "the UI states it is an indicative wholesale reference and never sets prices. All demo data is labelled.",
         bold_label="Privacy, security, fairness and ethical risks.")
    para(doc, "Only ~2.4 years of dense data (no yearly seasonality; modest gain over "
              "persistence); no arrivals or weather inputs; demo-only marketplace data and no primary user research; "
              "no public deployment; partial Tamil translation. Improvements: add arrivals/weather/festival features "
              "and more markets, try TFT/N-BEATS, conformal calibration of intervals, PostgreSQL/PostGIS + Redis, real "
              "UPI/SMS integrations, and a field pilot.", bold_label="Prototype limitations and proposed improvements.")

    # ---------------- 10
    heading(doc, "10. Conclusion")
    para(doc, "HarvestCircle is a complete, working, demand-first marketplace with four role-based interfaces, "
              "atomic stock reservation, verified delivery and live tracking, integrated with a real GRU forecaster "
              f"trained on AGMARKNET data. The model beats all baselines on unseen data (test MAE "
              f"{T['overall']['gru']['MAE']} vs {T['overall']['persist']['MAE']} ₹/quintal, "
              f"{T['interval_p10_p90_coverage_%']}% interval coverage, ~2 ms inference), though the gain over the "
              "previous-day price is modest and concentrated at 3–7 days – an honest result for highly persistent "
              "daily prices. 102 backend and 9 frontend tests pass and the full scenario was demonstrated end to end. "
              "Future work: richer features, a public deployment, and a field pilot to measure real impact.")

    heading(doc, "References", size=12)
    refs = [
        "S. Hochreiter and J. Schmidhuber, “Long Short-Term Memory,” Neural Computation, vol. 9, no. 8, pp. 1735–1780, 1997.",
        "K. Cho et al., “Learning Phrase Representations using RNN Encoder–Decoder for Statistical Machine Translation,” EMNLP, 2014.",
        "D. Salinas, V. Flunkert, J. Gasthaus and T. Januschowski, “DeepAR: Probabilistic forecasting with autoregressive recurrent networks,” International Journal of Forecasting, vol. 36, no. 3, 2020.",
        "B. Lim, S. Ö. Arık, N. Loeff and T. Pfister, “Temporal Fusion Transformers for interpretable multi-horizon time series forecasting,” International Journal of Forecasting, vol. 37, no. 4, 2021.",
        "National Agriculture Market (eNAM), Government of India, https://enam.gov.in.",
        "AGMARKNET, “Variety-wise Daily Market Prices Data of Commodity,” Open Government Data Platform India, https://www.data.gov.in (resource 35985678-0d79-46b4-9ed6-6f13308a1d24), accessed Dec. 2026.",
        "Uzhavar Sandhai (farmers’ markets), Department of Agricultural Marketing and Agri Business, Government of Tamil Nadu.",
        "Government Open Data License – India (GODL), https://data.gov.in/government-open-data-license-india.",
        "Agriculture Census 2015-16, Ministry of Agriculture & Farmers Welfare, Government of India (share of small and marginal holdings – verify exact figure before submission).",
        "OpenStreetMap contributors (ODbL); Nominatim and OSRM usage policies; FastAPI, React, PyTorch, SQLAlchemy, Leaflet documentation.",
        "R. J. Hyndman and G. Athanasopoulos, Forecasting: Principles and Practice, 3rd ed., OTexts, 2021 (naïve and moving-average baselines).",
    ]
    for i, r_ in enumerate(refs, 1):
        para(doc, f"[{i}] {r_}", size=9.5, space_after=1)

    # ---------------- appendices
    heading(doc, "Appendix A: Submission Links & Deliverables")
    table(doc, ["Deliverable", "Link / location", "Included?"], [
        ["8–12 page project report", "docs/SaiUniversity_CDS301_HarvestCircle_Report.pdf", "Yes"],
        ["Complete frontend / backend / model source", "harvestcircle/ (frontend/, backend/, ml/) – [[repository URL]]",
         "Yes (URL pending)"],
        ["README, requirements and setup", "README.md, backend/requirements.txt, START_HARVESTCIRCLE.bat", "Yes"],
        ["Model checkpoint, metrics and data source", "ml/artifacts/gru_forecaster.pt, metadata.json, ml/reports/", "Yes"],
        ["Live deployment", "[[URL after deploying with render.yaml]]", "No (local demo)"],
        ["System architecture diagram", "Figure 9; docs/architecture.png", "Yes"],
        ["One-page Business Model Canvas", "Section 8; docs/business_model_canvas.pdf", "Yes"],
        ["10–12 slide presentation", "docs/HarvestCircle_presentation.pptx (12 slides)", "Yes"],
        ["Live demonstration readiness", "End-to-end demo verified 1–2 Dec 2026; scripts/demo_flow.py passes", "Yes"],
    ], widths=[2.3, 3.1, 1.1], size=9)
    heading(doc, "Appendix B: Assessment Rubric")
    table(doc, ["Assessment component", "Marks"], [
        ["Problem identification and market analysis", "5"], ["Deep Learning model development and evaluation", "10"],
        ["Frontend design and functionality", "7"], ["Backend development and model integration", "8"],
        ["Deployment and testing", "8"], ["Commercialization and business plan", "8"],
        ["Presentation and live demonstration", "4"], ["**TOTAL**", "**50**"]], widths=[4.5, 2.0], size=9.5)
    doc.save(OUT)
    print("saved", OUT)


if __name__ == "__main__":
    # optional: path to a JSON file {name: screenshot_path} captured from the running app
    shots = json.loads(Path(sys.argv[1]).read_text()) if len(sys.argv) > 1 else {}
    prepare_assets(shots)
    build()
