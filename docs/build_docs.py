"""Builds the binary deliverables in docs/ from the Markdown sources and the real ML report images.

    ..\\.venv\\Scripts\\python.exe docs\\build_docs.py

Outputs: docs/architecture.png, docs/REPORT.docx, docs/HarvestCircle_presentation.pptx
(no numbers are generated here: tables are read from REPORT.md / ml/artifacts/metadata.json / experiments.csv)
"""
from __future__ import annotations

import csv
import json
import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

DOCS = Path(__file__).resolve().parent
ROOT = DOCS.parent
REP = ROOT / "ml" / "reports"
META = json.loads((ROOT / "ml" / "artifacts" / "metadata.json").read_text(encoding="utf-8"))

GREEN, DGREEN, TURMERIC, CREAM, GREY = "#2e7d32", "#1b5e20", "#c98a00", "#fff8e1", "#455a64"


# --------------------------------------------------------------------------- architecture.png
def architecture_png() -> Path:
    fig, ax = plt.subplots(figsize=(16, 9))
    ax.set_xlim(0, 16.4)
    ax.set_ylim(0, 9)
    ax.axis("off")

    def box(x, y, w, h, text, fc="#f1f8e9", ec=GREEN, fs=9, bold=False, tc="#1f2d1f", lw=1.4, r=0.08):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0.02,rounding_size={r}", fc=fc, ec=ec, lw=lw))
        ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs, color=tc,
                fontweight="bold" if bold else "normal", wrap=True, linespacing=1.25)

    def group(x, y, w, h, title, fc, ec):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.15", fc=fc, ec=ec,
                                    lw=2))
        ax.text(x + 0.15, y + h - 0.22, title, ha="left", va="center", fontsize=11, fontweight="bold", color=ec)

    def arrow(x1, y1, x2, y2, text="", color=GREY, style="-|>", ls="-", fs=7.5, off=(0, 0.12)):
        ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle=style, mutation_scale=14, color=color, lw=1.5,
                                     linestyle=ls, shrinkA=2, shrinkB=2))
        if text:
            ax.text((x1 + x2) / 2 + off[0], (y1 + y2) / 2 + off[1], text, ha="center", va="bottom", fontsize=fs,
                    color=color, style="italic")

    ax.text(8, 8.72, "HarvestCircle — system architecture", ha="center", fontsize=17, fontweight="bold", color=DGREEN)

    # Clients
    group(0.2, 1.0, 3.0, 7.2, "Browser clients", "#fffdf5", TURMERIC)
    ax.text(1.7, 7.6, "React 19 · TypeScript · Tailwind 4\nLeaflet/OSM · Recharts · i18next EN/Tamil",
            ha="center", va="center", fontsize=7.8, color=GREY)
    roles = [("Consumer", "requests · listings · groups\ncompare offers · live tracking · OTP"),
             ("Farmer", "offers · inventory batches\nconfirm orders · price insights"),
             ("Delivery agent", "nearby jobs · QR pickup\nGPS sharing (active job only)"),
             ("Admin", "agent approval · manual assign\ncomplaints/refunds · KPIs · model")]
    for i, (r, d) in enumerate(roles):
        y = 5.75 - i * 1.5
        box(0.4, y, 2.6, 1.25, f"$\\bf{{{r.replace(' ', '~')}}}$\n{d}", fc="#fff8e1", ec=TURMERIC, fs=8)

    # External services (top)
    box(3.7, 7.75, 6.2, 0.6, "External (used by browser): OpenStreetMap tiles · OSRM routing (straight-line fallback)",
        fc="#eceff1", ec=GREY, fs=7.6)

    # Backend
    group(3.6, 1.0, 7.4, 6.5, "FastAPI backend  (backend/app)", "#f6fbf4", GREEN)
    box(3.8, 6.3, 7.0, 0.7, "Middleware & security: CORS · JWT (HS256) · bcrypt (cost 12) · server-side RBAC\n"
        "rate limiting · X-Response-Time-ms timing · IntegrityError → 409", fc="#e8f5e9", fs=7.8)
    box(3.8, 5.3, 7.0, 0.8, "$\\bf{Routers}$  /api/*\nauth · profile · listings · requests+offers · groups · orders\n"
        "delivery · prices · admin · dashboards · feedback · notifications", fc="#e8f5e9", fs=7.8)
    services = [("matching", "eligibility + transparent\nranking (6 factors)"),
                ("inventory", "atomic conditional\nUPDATE (no oversell)"),
                ("orders", "state machine · audit\nfees · refunds"),
                ("delivery", "QR pickup · OTP\nactive-only tracking"),
                ("sweeper", "expiry & timeout\nrules every 60 s"),
                ("notifications", "in-app + SMS outbox\nfallback"),
                ("realtime", "WebSocket hub\npush after commit"),
                ("storage", "image sanitising\nEXIF strip · local/S3"),
                ("metrics", "KPIs from\nrecorded transactions")]
    for i, (n, d) in enumerate(services):
        cx, cy = i % 3, i // 3
        box(3.8 + cx * 2.37, 4.15 - cy * 1.1, 2.2, 0.95, f"$\\bf{{{n}}}$\n{d}", fc="white", fs=7.6)
    box(3.8, 1.15, 7.0, 0.55, "ml_service.py — ForecastService (lazy load, cache in price_forecasts, never fabricates)",
        fc="#fff3e0", ec=TURMERIC, fs=7.8)

    # Data + ML
    box(11.6, 5.7, 4.2, 1.5, "$\\bf{Database}$\nSQLite (prototype, WAL)\nPostgreSQL + PostGIS (production)\n"
        "26 tables · Alembic migrations · CHECK / UNIQUE", fc="#e3f2fd", ec="#1565c0", fs=8)
    box(11.6, 4.5, 4.2, 0.85, "$\\bf{Uploads}$  local disk  |  S3-compatible bucket", fc="#e3f2fd", ec="#1565c0", fs=8)
    group(11.4, 0.4, 4.5, 3.8, "Deep-learning module  (ml/)", "#fffaf0", TURMERIC)
    box(11.6, 2.75, 4.1, 0.95, "$\\bf{hc\\_forecast}$  data · features · model · predict\n"
        "GRU 1×32 + embeddings → P10/P50/P90 × 7 days\nCPU inference 1.86 ms / forecast", fc="white", ec=TURMERIC,
        fs=7.6)
    box(11.6, 1.75, 1.95, 0.8, "gru_forecaster.pt\n+ metadata.json", fc="white", ec=TURMERIC, fs=7.6)
    box(13.75, 1.75, 1.95, 0.8, "train.py\n4 configs, select\non validation MAE", fc="white", ec=TURMERIC, fs=7.3)
    box(11.6, 0.6, 4.1, 0.85, "fetch_agmarknet.py  ←  data.gov.in OGD API\nAGMARKNET resource 35985678-…", fc="#eceff1",
        ec=GREY, fs=7.6)

    # arrows
    arrow(3.0, 6.4, 3.8, 6.4, "", color=DGREEN, style="<|-|>")
    ax.text(3.4, 6.55, "HTTPS JSON\nBearer JWT", ha="center", va="bottom", fontsize=6.5, color=DGREEN,
            style="italic", bbox=dict(fc="white", ec="none", pad=0.6))
    arrow(3.0, 3.0, 3.8, 2.3, "", color=TURMERIC, style="<|-|>", ls="--")
    ax.text(3.4, 2.0, "WebSocket\nuser:<id>\ntrack:<sub>", ha="center", va="top", fontsize=6.3, color=TURMERIC,
            style="italic", bbox=dict(fc="white", ec="none", pad=0.6))
    arrow(2.2, 8.05, 3.7, 8.05, "tiles / routes", color=GREY, style="<|-", off=(0, 0.04))
    arrow(11.0, 6.45, 11.6, 6.45, "", color="#1565c0")
    ax.text(11.3, 6.6, "SQL", ha="center", fontsize=7, color="#1565c0", style="italic")
    arrow(11.0, 4.9, 11.6, 4.9, "", color="#1565c0")
    arrow(10.8, 1.45, 11.6, 3.1, "", color=TURMERIC)
    arrow(12.6, 2.55, 12.6, 2.75, "", color=TURMERIC, style="<|-")
    arrow(13.75, 2.15, 13.55, 2.15, "", color=TURMERIC)
    arrow(14.7, 1.45, 14.7, 1.75, "", color=GREY)
    ax.text(14.85, 1.52, "raw CSV", ha="left", fontsize=7, color=GREY, style="italic")
    ax.plot([15.7, 16.05, 16.05], [2.15, 2.15, 5.9], color="#1565c0", lw=1.5, ls="--")
    arrow(16.05, 5.9, 15.8, 5.9, "", color="#1565c0")
    ax.text(16.2, 4.0, "prices_clean.csv → price_observations (seed)", rotation=90, ha="center", va="center",
            fontsize=7, color="#1565c0", style="italic")
    ax.text(8, 0.12, "Demo marketplace data is labelled [DEMO]; price data is real AGMARKNET (Tamil Nadu: "
            "Coimbatore, Madurai, Salem, Dindigul · tomato, onion, brinjal).", ha="center", fontsize=8, color=GREY)
    out = DOCS / "architecture.png"
    fig.savefig(out, dpi=160, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return out


# --------------------------------------------------------------------------- REPORT.docx
INLINE = re.compile(r"(\*\*[^*]+\*\*|`[^`]+`|\*[^*\s][^*]*\*|\[[^\]]+\]\([^)]+\))")


def add_inline(par, text, size=None, base_bold=False):
    from docx.shared import Pt, RGBColor
    for part in INLINE.split(text):
        if not part:
            continue
        bold = italic = code = False
        if part.startswith("**") and part.endswith("**"):
            part, bold = part[2:-2], True
        elif part.startswith("`") and part.endswith("`"):
            part, code = part[1:-1], True
        elif part.startswith("[") and "](" in part:
            part = part[1:part.index("](")]
            if part.startswith("`") and part.endswith("`"):
                part, code = part[1:-1], True
        elif part.startswith("*") and part.endswith("*") and len(part) > 2:
            part, italic = part[1:-1], True
        run = par.add_run(part)
        run.bold = bold or base_bold
        run.italic = italic
        if code:
            run.font.name = "Consolas"
            run.font.color.rgb = RGBColor(0x1b, 0x5e, 0x20)
        if size:
            run.font.size = Pt(size)


def build_docx(md_path: Path, out: Path) -> Path:
    from docx import Document
    from docx.enum.table import WD_TABLE_ALIGNMENT
    from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Cm, Pt, RGBColor

    doc = Document()
    sec = doc.sections[0]
    sec.left_margin = sec.right_margin = Cm(2.0)
    sec.top_margin = sec.bottom_margin = Cm(1.8)
    st = doc.styles["Normal"]
    st.font.name = "Calibri"
    st.font.size = Pt(10.5)
    st.paragraph_format.space_after = Pt(4)
    for lvl, size in ((1, 16), (2, 13), (3, 11.5)):
        hs = doc.styles[f"Heading {lvl}"]
        hs.font.color.rgb = RGBColor(0x1b, 0x5e, 0x20)
        hs.font.size = Pt(size)

    lines = md_path.read_text(encoding="utf-8").splitlines()
    i, first_rule = 0, True
    para_buf: list[str] = []

    def flush_para():
        if para_buf:
            p = doc.add_paragraph()
            add_inline(p, " ".join(s.strip() for s in para_buf))
            para_buf.clear()

    def shade(cell, hex_fill):
        tcPr = cell._tc.get_or_add_tcPr()
        shd = OxmlElement("w:shd")
        shd.set(qn("w:val"), "clear")
        shd.set(qn("w:color"), "auto")
        shd.set(qn("w:fill"), hex_fill)
        tcPr.append(shd)

    while i < len(lines):
        line = lines[i]
        s = line.strip()
        if s.startswith("```"):
            flush_para()
            i += 1
            code = []
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code.append(lines[i])
                i += 1
            p = doc.add_paragraph()
            r = p.add_run("\n".join(code))
            r.font.name = "Consolas"
            r.font.size = Pt(8.5)
            p.paragraph_format.left_indent = Cm(0.5)
            i += 1
            continue
        if s.startswith("|") and i + 1 < len(lines) and re.match(r"^\|[\s:\-|]+\|$", lines[i + 1].strip()):
            flush_para()
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                if not re.match(r"^\|[\s:\-|]+\|$", lines[i].strip()):
                    rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            ncol = max(len(r) for r in rows)
            t = doc.add_table(rows=len(rows), cols=ncol)
            t.style = "Table Grid"
            t.alignment = WD_TABLE_ALIGNMENT.CENTER
            small = 8 if ncol >= 7 else 8.5
            for ri, row in enumerate(rows):
                for ci in range(ncol):
                    cell = t.cell(ri, ci)
                    cell.text = ""
                    add_inline(cell.paragraphs[0], row[ci] if ci < len(row) else "", size=small, base_bold=ri == 0)
                    if ri == 0:
                        shade(cell, "DCEDC8")
            doc.add_paragraph()
            continue
        m = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)", s)
        if m:
            flush_para()
            img = (md_path.parent / m.group(2)).resolve()
            if img.exists():
                width = {"architecture.png": 16.5, "sample_forecasts.png": 9.5}.get(img.name, 11.0)
                doc.add_picture(str(img), width=Cm(width))
                doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
            else:
                doc.add_paragraph(f"[missing image: {m.group(2)}]")
            i += 1
            continue
        if s.startswith("#"):
            flush_para()
            level = len(s) - len(s.lstrip("#"))
            text = s[level:].strip()
            if level == 1:
                p = doc.add_paragraph()
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                add_inline(p, text, size=22, base_bold=True)
                for r in p.runs:
                    r.font.color.rgb = RGBColor(0x1b, 0x5e, 0x20)
            else:
                h = doc.add_heading("", level=min(level - 1, 3))
                add_inline(h, text)
            i += 1
            continue
        if s == "---":
            flush_para()
            if first_rule:
                doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
                first_rule = False
            i += 1
            continue
        if s.startswith(">"):
            flush_para()
            quote = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                quote.append(lines[i].strip().lstrip(">").strip())
                i += 1
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.8)
            add_inline(p, " ".join(quote), size=9.5)
            for r in p.runs:
                r.italic = True
            continue
        bm = re.match(r"^(\s*)([*\-]|\d+\.)\s+(.*)$", line)
        if bm:
            flush_para()
            numbered = bm.group(2)[0].isdigit()
            text = bm.group(3)
            i += 1
            while i < len(lines) and lines[i].startswith("  ") and lines[i].strip() and \
                    not re.match(r"^\s*([*\-]|\d+\.)\s+", lines[i]):
                text += " " + lines[i].strip()
                i += 1
            if numbered:  # literal numbers: Word's List Number would continue numbering across lists
                p = doc.add_paragraph()
                p.paragraph_format.left_indent = Cm(0.75)
                p.paragraph_format.first_line_indent = Cm(-0.6)
                p.paragraph_format.space_after = Pt(2)
                add_inline(p, f"{bm.group(2)} {text}")
            else:
                p = doc.add_paragraph(style="List Bullet")
                p.paragraph_format.space_after = Pt(1)
                add_inline(p, text)
            continue
        if not s:
            flush_para()
            i += 1
            continue
        if s.startswith("*Figure") or s.startswith("*(") or (s.startswith("(MAE")):
            flush_para()
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            add_inline(p, s, size=9)
            i += 1
            continue
        para_buf.append(s)
        i += 1
    flush_para()
    doc.save(out)
    return out


# --------------------------------------------------------------------------- presentation
def build_pptx(out: Path) -> Path:
    from pptx import Presentation
    from pptx.dml.color import RGBColor
    from pptx.enum.shapes import MSO_SHAPE
    from pptx.enum.text import PP_ALIGN
    from pptx.util import Emu, Inches, Pt

    G = RGBColor(0x2e, 0x7d, 0x32)
    DG = RGBColor(0x1b, 0x5e, 0x20)
    T = RGBColor(0xc9, 0x8a, 0x00)
    CR = RGBColor(0xff, 0xf8, 0xe1)
    LG = RGBColor(0xf1, 0xf8, 0xe9)
    W = RGBColor(0xff, 0xff, 0xff)
    TXT = RGBColor(0x26, 0x32, 0x38)

    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    blank = prs.slide_layouts[6]
    m = META["metrics"]["test"]
    ov = m["overall"]

    def rect(sl, x, y, w, h, fill, line=None, shape=MSO_SHAPE.RECTANGLE):
        s = sl.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
        s.fill.solid()
        s.fill.fore_color.rgb = fill
        if line is None:
            s.line.fill.background()
        else:
            s.line.color.rgb = line
            s.line.width = Pt(1.25)
        s.shadow.inherit = False
        return s

    def text(sl, x, y, w, h, content, size=16, color=TXT, bold=False, align=PP_ALIGN.LEFT, font="Calibri"):
        tb = sl.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
        tf = tb.text_frame
        tf.word_wrap = True
        items = content if isinstance(content, list) else [content]
        for k, it in enumerate(items):
            p = tf.paragraphs[0] if k == 0 else tf.add_paragraph()
            p.alignment = align
            r = p.add_run()
            r.text = it
            r.font.size = Pt(size)
            r.font.color.rgb = color
            r.font.bold = bold
            r.font.name = font
        return tb

    def bullets(sl, x, y, w, h, items, size=17, color=TXT, gap=6):
        tb = sl.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
        tf = tb.text_frame
        tf.word_wrap = True
        for k, it in enumerate(items):
            sub = it.startswith("  ")
            p = tf.paragraphs[0] if k == 0 else tf.add_paragraph()
            p.space_after = Pt(gap)
            head, _, rest = it.strip().partition("::")
            r0 = p.add_run()
            r0.text = ("    – " if sub else "■  ")
            r0.font.size = Pt(size - (4 if sub else 6))
            r0.font.color.rgb = T
            if rest:
                r1 = p.add_run()
                r1.text = head + ": "
                r1.font.bold = True
                r1.font.size = Pt(size - (2 if sub else 0))
                r1.font.color.rgb = DG
                r2 = p.add_run()
                r2.text = rest
                r2.font.size = Pt(size - (2 if sub else 0))
                r2.font.color.rgb = color
            else:
                r1 = p.add_run()
                r1.text = head
                r1.font.size = Pt(size - (2 if sub else 0))
                r1.font.color.rgb = color
        return tb

    def header(sl, title, kicker=None, n=None):
        rect(sl, 0, 0, 13.333, 1.05, DG)
        rect(sl, 0, 1.05, 13.333, 0.07, T)
        text(sl, 0.5, 0.18, 11.5, 0.75, title, size=30, color=W, bold=True)
        if kicker:
            text(sl, 0.5, 1.2, 12.3, 0.45, kicker, size=14, color=T, bold=True)
        if n:
            text(sl, 12.2, 7.05, 1.0, 0.35, f"{n}", size=11, color=GREY_RGB, align=PP_ALIGN.RIGHT)
        text(sl, 0.5, 7.05, 8, 0.35, "HarvestCircle · Deep Learning course project · B.Tech CSE", size=10,
             color=GREY_RGB)

    def table(sl, x, y, w, rows, col_w=None, size=12, row_h=0.36, hl_row=None):
        nr, nc = len(rows), len(rows[0])
        shp = sl.shapes.add_table(nr, nc, Inches(x), Inches(y), Inches(w), Inches(row_h * nr))
        tb = shp.table
        if col_w:
            for ci, cw in enumerate(col_w):
                tb.columns[ci].width = Inches(cw)
        for ri, row in enumerate(rows):
            for ci, val in enumerate(row):
                c = tb.cell(ri, ci)
                c.text = str(val)
                c.margin_left = c.margin_right = Emu(60000)
                para = c.text_frame.paragraphs[0]
                para.alignment = PP_ALIGN.LEFT if ci == 0 else PP_ALIGN.CENTER
                for r in para.runs:
                    r.font.size = Pt(size)
                    r.font.bold = ri == 0 or ri == hl_row
                    r.font.color.rgb = W if ri == 0 else TXT
                c.fill.solid()
                c.fill.fore_color.rgb = G if ri == 0 else (CR if ri == hl_row else (LG if ri % 2 else W))
        return tb

    GREY_RGB = RGBColor(0x60, 0x7d, 0x8b)
    slides = []

    # 1 Title
    s = prs.slides.add_slide(blank)
    rect(s, 0, 0, 13.333, 7.5, DG)
    rect(s, 0, 4.9, 13.333, 0.09, T)
    c = rect(s, 0.8, 1.0, 1.1, 1.1, T, shape=MSO_SHAPE.OVAL)
    c.text_frame.text = "HC"
    for r in c.text_frame.paragraphs[0].runs:
        r.font.size, r.font.bold, r.font.color.rgb = Pt(28), True, DG
    text(s, 2.2, 0.95, 10.5, 1.2, "HarvestCircle", size=54, color=W, bold=True)
    text(s, 0.8, 2.45, 11.8, 1.6, "A Deep Learning-Powered, Demand-Driven Marketplace Connecting Indian Farmers "
         "and Consumers", size=28, color=CR)
    text(s, 0.8, 3.95, 11.8, 0.6, "Deep Learning course project · Industry / Society Innovation · B.Tech CSE (3rd year)",
         size=16, color=RGBColor(0xc8, 0xe6, 0xc9))
    text(s, 0.8, 5.25, 11.8, 1.4, ["Team: [names / register numbers]      Guide: [faculty name]",
                                   "December 2026"], size=16, color=W)
    slides.append(s)

    # 2 Problem
    s = prs.slides.add_slide(blank)
    header(s, "The problem", "Small farmers sell perishables into fragmented, invisible demand", 2)
    bullets(s, 0.6, 1.8, 7.4, 5, [
        "Small & marginal holdings dominate:: ≈86 % of operational holdings are below 2 ha "
        "(Agriculture Census 2015-16)",
        "Produce first, find buyers later:: household demand (a few kg) is invisible before harvest",
        "Price information gap:: official AGMARKNET prices are ₹/quintal per market, not a decision aid "
        "for tomorrow's asking price",
        "Trust & fulfilment risk:: overselling, unverified hand-over, opaque seller comparison",
        "Inclusion:: Tamil-language UI; must work without GPS, camera or SMS"], size=18)
    rect(s, 8.4, 1.8, 4.4, 4.7, CR, line=T)
    text(s, 8.65, 1.95, 4.0, 0.5, "Why tomato, onion, brinjal?", size=17, color=DG, bold=True)
    bullets(s, 8.65, 2.55, 4.0, 3.9, [
        "Highly perishable / volatile staples",
        "Daily Uzhavar Sandhai prices available for 31 markets in 4 TN districts",
        "Test MAPE of the persistence baseline: tomato 15.1 %, brinjal 11.4 %, onion 5.4 %"], size=15)
    slides.append(s)

    # 3 Solution
    s = prs.slides.add_slide(blank)
    header(s, "Our solution: demand-first, farmer-priced", "Consumers state the need · nearby farmers decide "
           "whether and at what price to supply", 3)
    cols = [("A · Demand requests", "Consumer posts crop, quantity, date & window, radius. Only eligible nearby "
             "farmers (stock or declared availability) are notified and offer their own price."),
            ("B · Direct listings", "Farmers list harvested batches with photo, price and validity. Ordering "
             "reserves stock atomically; farmer must confirm within 120 min."),
            ("Group purchases", "Neighbours pool demand; each household sets its own maximum price (consent). "
             "No charge if minimums fail; separate order per household."),
            ("AI price reference", "GRU forecasts P10/P50/P90 for the next 7 days from the nearest AGMARKNET market "
             "— shown as a range; the farmer always sets the price.")]
    for k, (h, b) in enumerate(cols):
        x = 0.5 + k * 3.15
        rect(s, x, 1.85, 2.95, 4.6, LG if k < 3 else CR, line=G if k < 3 else T)
        text(s, x + 0.15, 1.95, 2.65, 0.8, h, size=18, color=DG, bold=True)
        text(s, x + 0.15, 2.8, 2.65, 3.6, b, size=17)
    text(s, 0.5, 6.55, 12.3, 0.45, "Platform holds no inventory and never takes a cut from the farmer's price "
         "(3 % buyer-side fee; delivery fee passed to agents).", size=14, color=DG, bold=True)
    slides.append(s)

    # 4 How it works
    s = prs.slides.add_slide(blank)
    header(s, "How it works — the demonstrated order", "Live end-to-end browser run with demo accounts", 4)
    steps = [("1 Request", "5 kg tomato, tomorrow before 6 PM, 25 km"),
             ("2 Match", "4 eligible farmers notified"),
             ("3 Offers", "Lakshmi 3 kg @ ₹25 (score 83.8)\nMurugan 5 kg @ ₹28 (53.0)"),
             ("4 Select", "Consumer picks full 5 kg (Murugan)"),
             ("5 Confirm", "Farmer confirms in Tamil UI → stock reserved atomically"),
             ("6 Pickup", "Agent accepts · wrong QR rejected · correct QR → collected"),
             ("7 Track", "Live WebSocket map: distance & ETA"),
             ("8 Deliver", "Wrong OTP rejected · correct OTP → delivered, tracking stops")]
    for k, (h, b) in enumerate(steps):
        row, col = divmod(k, 4)
        x, y = 0.5 + col * 3.15, 1.85 + row * 2.45
        rect(s, x, y, 2.95, 2.1, LG if row == 0 else CR, line=G if row == 0 else T,
             shape=MSO_SHAPE.ROUNDED_RECTANGLE)
        text(s, x + 0.15, y + 0.1, 2.65, 0.5, h, size=19, color=DG, bold=True)
        text(s, x + 0.15, y + 0.65, 2.65, 1.4, b, size=14)
    text(s, 0.5, 6.7, 12.3, 0.4, "Farmer dashboard then showed ₹252 earnings from 2 sales; admin saw the transaction. "
         "All marketplace data is demo data.", size=13, color=GREY_RGB)
    slides.append(s)

    # 5 Architecture
    s = prs.slides.add_slide(blank)
    header(s, "System architecture", None, 5)
    s.shapes.add_picture(str(DOCS / "architecture.png"), Inches(0.9), Inches(1.25), height=Inches(5.75))
    slides.append(s)

    # 6 Dataset & model
    c = META["cleaning"]
    s = prs.slides.add_slide(blank)
    header(s, "Deep learning: data and model", "Real AGMARKNET prices (data.gov.in) · Tamil Nadu · 2024-06 → 2026-11",
           6)
    table(s, 0.5, 1.8, 5.6, [
        ["Cleaning step", "Count"],
        ["Raw rows downloaded", f"{c['raw_rows']:,}"],
        ["Exact duplicates removed", f"{c['exact_duplicates_removed']:,}"],
        ["Rows before 2024 (sparse) removed", f"{c['rows_before_min_date']:,}"],
        ["Same-day multi-variety rows merged", f"{c['same_day_multi_variety_rows']:,}"],
        ["Anomalies (>2.5× local median) removed", f"{c['anomalies_removed']}"],
        ["Short series (<400 obs) dropped", f"{c['series_dropped_too_short']}"],
        ["Clean rows / series / markets", f"{c['clean_rows']:,} / {c['series']} / {META['scope']['n_markets']}"],
    ], col_w=[4.1, 1.5], size=13)
    sp = META["splits"]
    bullets(s, 6.5, 1.75, 6.4, 5.2, [
        "Task:: 28-day window → 7-day P10/P50/P90 of modal price",
        "Features:: standardised log modal/min/max (train-only stats), observed mask, gap, day-of-week; "
        "commodity & market embeddings",
        "Model:: 1-layer GRU (32) → MLP head; non-crossing quantiles via softplus; 6,589 params",
        "Loss:: pinball (quantile) loss on observed days only",
        f"Chronological split:: train {sp['train']} · val {sp['val']} · test {sp['test']}",
        "Selection:: 4 pre-declared configs, chosen by validation MAE only",
        "  Month features overfit (val MAE 346.1 / 333.5 vs persistence 321.6) → removed",
    ], size=15, gap=5)
    slides.append(s)

    # 7 Results
    s = prs.slides.add_slide(blank)
    header(s, "Results on the held-out test period (Jun–Nov 2026)", "96,454 forecast points · ₹/quintal", 7)
    rows = [["Model", "MAE", "RMSE", "MAPE %"]]
    for k, lab in (("gru", "GRU (P50)"), ("persist", "Persistence"), ("ma7", "MA-7"), ("ma28", "MA-28")):
        rows.append([lab, f"{ov[k]['MAE']:.1f}", f"{ov[k]['RMSE']:.1f}", f"{ov[k]['MAPE_%']:.2f}"])
    table(s, 0.4, 1.75, 4.2, rows, col_w=[1.45, 0.9, 0.9, 0.95], size=13, hl_row=1)
    bullets(s, 0.4, 3.75, 4.3, 3.3, [
        f"−{m['gru_mae_improvement_vs_persistence_%']} % MAE vs persistence (modest)",
        "1-day ahead ≈ persistence (230.3 vs 230.2); gain grows to ≈4 % at 5–7 days",
        f"P10–P90 coverage {m['interval_p10_p90_coverage_%']} % (nominal 80 %)",
        f"Direction on >2 % moves: {m['direction_accuracy_on_moves_gt2pct_%']} %",
        f"Inference {META['inference_latency_ms_cpu']} ms on CPU"], size=14, gap=4)
    s.shapes.add_picture(str(REP / "error_by_horizon.png"), Inches(4.75), Inches(1.75), width=Inches(4.4))
    s.shapes.add_picture(str(REP / "sample_forecasts.png"), Inches(9.25), Inches(1.75), height=Inches(4.0))
    text(s, 9.25, 5.8, 4.0, 1.0, "One-day-ahead P50 with P10–P90 band (3 test series)", size=11, color=GREY_RGB)
    text(s, 4.75, 4.45, 4.4, 2.4, ["Largest errors = sudden price crashes (e.g. Brinjal, Anna Nagar: actual ₹1,400 "
                                  "vs forecast ₹3,544) — persistence fails equally; supply shocks are not "
                                  "visible in price history."], size=13, color=GREY_RGB)
    slides.append(s)

    # 8 App screens
    s = prs.slides.add_slide(blank)
    header(s, "The application — four role dashboards", "React 19 · Tailwind · Leaflet/OSM · Recharts · "
           "English / தமிழ்", 8)
    roles = [("Consumer", ["New request (GPS or map pin)", "Ranked offers with factor breakdown",
                           "Browse listings by distance", "Group purchases with max-price consent",
                           "Order timeline, live map, OTP"]),
             ("Farmer", ["Nearby requests & groups", "Make offers at own price", "Inventory batches + photos",
                         "Confirm orders, show pickup QR", "Price insights: history + 7-day range", "Earnings"]),
             ("Delivery agent", ["Availability toggle", "Nearby jobs with fee up-front", "Accept / release",
                                 "QR scan (camera or typed)", "GPS sharing only on active job", "OTP hand-over"]),
             ("Admin", ["Approve agents, manage users", "Manual delivery assignment", "Orders & audit trail",
                        "Complaints & refunds", "KPIs from records", "Model card & metrics"])]
    for k, (h, items) in enumerate(roles):
        x = 0.5 + k * 3.15
        rect(s, x, 1.8, 2.95, 5.0, LG if k % 2 == 0 else CR, line=G if k % 2 == 0 else T)
        text(s, x + 0.15, 1.9, 2.65, 0.5, h, size=19, color=DG, bold=True)
        bullets(s, x + 0.1, 2.5, 2.8, 4.2, items, size=16, gap=6)
    slides.append(s)

    # 9 Testing
    s = prs.slides.add_slide(blank)
    header(s, "Testing & reliability", "backend/tests/RESULTS.md · 102 passed / 0 failed", 9)
    table(s, 0.5, 1.8, 6.0, [
        ["Endpoint (TestClient, SQLite)", "Median ms"],
        ["POST /auth/login (bcrypt 12)", "245.5"],
        ["GET /listings (25 km)", "4.4"],
        ["POST /requests (matching + notify)", "15.5"],
        ["GET /requests/{id}/offers (ranked)", "6.4"]], col_w=[4.6, 1.4], size=13)
    bullets(s, 0.5, 3.9, 6.0, 3.0, [
        "No oversell:: conditional UPDATE + DB CHECK; concurrent-session test",
        "Idempotency:: duplicate submit → one order",
        "State machine:: illegal transitions → 409; full audit log",
        "Frontend:: small Vitest suite (format + API client); UI verified by browser run"], size=14, gap=4)
    bullets(s, 6.9, 1.8, 6.0, 5.0, [
        "Scenarios covered:: insufficient stock · no nearby farmers · expired offers · declined orders · "
        "unavailable agents · tracking outside active job · duplicate orders · OTP lockout",
        "Bugs found & fixed:: nearest market ignored farmer location · refunds not recorded on cancel · "
        "timezone-aware datetimes · WebSocket timestamp missing UTC 'Z' · spinner unmounting forms",
        "Security:: bcrypt, JWT, server-side RBAC, login rate limit, EXIF-stripping uploads, "
        "privacy-filtered serializers"], size=15, gap=8)
    slides.append(s)

    # 10 Business model
    s = prs.slides.add_slide(blank)
    header(s, "Business model", "Full canvas: docs/business_model_canvas.pdf · details: docs/BUSINESS.md", 10)
    blocks = [("Revenue", ["3 % buyer-side fee (implemented)", "Delivery fee ₹25 + ₹4/km → agent",
                           "Premium farmer tools (proposed)", "FPO partnership plans (proposed)"]),
              ("Costs", ["Hosting, DB, storage", "Payments (UPI-first), SMS", "Maps/routing at scale",
                         "People: support & onboarding", "ML inference negligible (1.86 ms)"]),
              ("Unit economics*", ["₹140 basket: +₹3.20 (UPI) / −₹0.66 (card)", "₹500 basket: +₹14.00 (UPI)",
                                   "→ group purchases & UPI matter", "*illustrative assumptions only"])]
    for k, (h, items) in enumerate(blocks):
        x = 0.5 + k * 4.2
        rect(s, x, 1.8, 4.0, 4.9, LG if k != 2 else CR, line=G if k != 2 else T)
        text(s, x + 0.2, 1.9, 3.6, 0.5, h, size=20, color=DG, bold=True)
        bullets(s, x + 0.15, 2.55, 3.75, 4.0, items, size=18, gap=8)
    text(s, 0.5, 6.75, 12.3, 0.35, "No market-size, adoption or income figures are claimed.", size=12,
         color=GREY_RGB)
    slides.append(s)

    # 11 Pilot & roadmap
    s = prs.slides.add_slide(blank)
    header(s, "Pilot & roadmap", "One dense cluster first: Coimbatore (near Uzhavar Sandhai markets)", 11)
    phases = [("0 · Prepare", "FPO partner, UPI + SMS integration, agent verification, consent & terms"),
              ("1 · Closed pilot", "Small farmer cohort (assisted, Tamil), 2–3 neighbourhoods, tomato/onion/brinjal"),
              ("2 · Open pilot", "More neighbourhoods & crops, group purchases, premium-tool trial"),
              ("3 · Decide", "KPIs + interviews + real unit costs → go / adjust / stop")]
    for k, (h, b) in enumerate(phases):
        x = 0.5 + k * 3.15
        rect(s, x, 1.85, 2.95, 2.3, LG, line=G, shape=MSO_SHAPE.CHEVRON if False else MSO_SHAPE.ROUNDED_RECTANGLE)
        text(s, x + 0.15, 1.95, 2.65, 0.5, h, size=18, color=DG, bold=True)
        text(s, x + 0.15, 2.5, 2.65, 1.6, b, size=14)
    bullets(s, 0.5, 4.45, 6.0, 2.5, [
        "KPIs (computed in-app):: match rate · time to first offer · on-time % · delivery completion · "
        "farmer decline % · GMV"], size=15)
    bullets(s, 6.8, 4.45, 6.1, 2.5, [
        "Model roadmap:: arrivals & weather features, more districts/crops, conformal intervals, scheduled retraining",
        "Platform roadmap:: real payments/SMS, WhatsApp/voice for farmers, FPO accounts, route batching, PostGIS"],
        size=15)
    slides.append(s)

    # 12 Conclusion
    s = prs.slides.add_slide(blank)
    rect(s, 0, 0, 13.333, 7.5, DG)
    rect(s, 0, 1.25, 13.333, 0.07, T)
    text(s, 0.6, 0.3, 12, 0.9, "Conclusion", size=36, color=W, bold=True)
    bullets(s, 0.6, 1.6, 12.2, 4.2, [
        "Working demand-first marketplace:: requests, listings, groups, ranking, atomic reservations, QR/OTP "
        "delivery, live tracking, EN/Tamil",
        f"Honest deep learning:: GRU quantile forecaster on real AGMARKNET data — test MAE {ov['gru']['MAE']} vs "
        f"{ov['persist']['MAE']} (persistence); ≈4 % better at 5–7 days, ≈ equal at 1 day; "
        f"{m['interval_p10_p90_coverage_%']} % interval coverage",
        "Verified:: 102 backend tests passing + full end-to-end browser demo",
        "Next:: a consented field pilot in Coimbatore with an FPO partner"], size=19, color=W, gap=10)
    for p in s.shapes[-1].text_frame.paragraphs:
        for r in p.runs:
            if r.font.color.rgb == DG:
                r.font.color.rgb = CR
    text(s, 0.6, 5.9, 12, 1.0, "Thank you — Questions?   ·   Live demo: consumer → farmer → agent → admin",
         size=24, color=T, bold=True)
    slides.append(s)

    prs.save(out)
    return out


if __name__ == "__main__":
    print(architecture_png())
    print(build_docx(DOCS / "REPORT.md", DOCS / "REPORT.docx"))
    print(build_pptx(DOCS / "HarvestCircle_presentation.pptx"))
