"""HarvestCircle – CDS301 presentation, "The Harvest Ledger" edition.

    python docs/build_presentation.py <screens.json>   -> docs/HarvestCircle_CDS301_Presentation.pptx

Story structure: one real order followed in four acts (The order / The forecast / The system / The ledger).
Visual system: brinjal-black ledger pages, vermilion margin rule, Bahnschrift headings, Sitka body text,
screenshots presented as numbered plates. All figures come from the project's own outputs; screenshots are
real captures of the running application.
"""
import csv
import json
import sys
from datetime import date, timedelta
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from lxml import etree  # noqa: E402
from PIL import Image  # noqa: E402
from pptx import Presentation  # noqa: E402
from pptx.dml.color import RGBColor  # noqa: E402
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE  # noqa: E402
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN  # noqa: E402
from pptx.oxml.ns import qn  # noqa: E402
from pptx.util import Inches, Pt  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DOCS, ML = ROOT / "docs", ROOT / "ml"
ASSETS = DOCS / "slide_assets"
OUT = DOCS / "HarvestCircle_CDS301_Presentation_v2.pptx"

# ---- palette (from the three crops in the dataset) ----
BG = RGBColor(0x16, 0x12, 0x1A)        # brinjal black
LEDGER = RGBColor(0x21, 0x1B, 0x26)    # faint ruled lines
PANEL = RGBColor(0x1F, 0x19, 0x24)
PANEL2 = RGBColor(0x29, 0x21, 0x2F)
RULE = RGBColor(0x3A, 0x2F, 0x42)
PAPER = RGBColor(0xF1, 0xE8, 0xDC)     # parchment text
MUTED = RGBColor(0xAE, 0xA0, 0xAB)
TOMATO = RGBColor(0xE4, 0x57, 0x2E)    # vermilion
ONION = RGBColor(0xD6, 0x97, 0xAC)     # onion rose
CHILLI = RGBColor(0x96, 0xBC, 0x7E)    # chilli green
HEAD, HEAD_LIGHT, HEAD_BOLD = "Bahnschrift SemiCondensed", "Bahnschrift Light SemiCondensed", "Bahnschrift SemiBold SemiConden"
BODY, MONO = "Sitka Text", "Consolas"
HEX = {k: "#%02X%02X%02X" % tuple(v) for k, v in dict(BG=BG, RULE=RULE, PAPER=PAPER, MUTED=MUTED, TOMATO=TOMATO,
                                                        ONION=ONION, CHILLI=CHILLI, PANEL=PANEL).items()}

META = json.loads((ML / "artifacts" / "metadata.json").read_text())
T, V = META["metrics"]["test"], META["metrics"]["val"]
TOTAL = 24
MARGIN_X = 1.05  # red ledger margin
LEFT = 1.4       # content starts here
RIGHT = 12.85


# ===================================================================== data/assets
def ticker_items() -> list[tuple[str, str, float, float]]:
    """Latest real AGMARKNET modal prices (₹/kg) and change vs. the reading ~7 days earlier."""
    picks = [("Tomato", "Vadavalli(Uzhavar Sandhai)"), ("Onion", "Singanallur(Uzhavar Sandhai)"),
             ("Brinjal", "RSPuram(Uzhavar Sandhai)"), ("Tomato", "Anna nagar(Uzhavar Sandhai)"),
             ("Onion", "Hasthampatti(Uzhavar Sandhai)"), ("Brinjal", "Chinnalapatti(Uzhavar Sandhai)")]
    series: dict = {}
    with open(ML / "data" / "processed" / "prices_clean.csv", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            key = (r["commodity"], r["market"])
            if key in picks:
                series.setdefault(key, []).append((date.fromisoformat(r["date"][:10]), float(r["modal_price"])))
    out = []
    for c, m in picks:
        s = sorted(series.get((c, m), []))
        if not s:
            continue
        last_d, last_p = s[-1]
        prev = [p for d, p in s if d <= last_d - timedelta(days=7)]
        base = prev[-1] if prev else s[0][1]
        out.append((c, m.split("(")[0].strip(), last_p / 100, (last_p - base) / base * 100))
    return out


def prepare_screens(shots: dict) -> dict:
    """Keep the app header, drop the demo banner and mobile bottom nav."""
    ASSETS.mkdir(parents=True, exist_ok=True)
    out = {}
    for name, src in shots.items():
        if not src or not Path(src).exists():
            continue
        im = Image.open(src).convert("RGB")
        w, h = im.size
        r, g, b = im.getpixel((6, 88))
        banner = r > 245 and g > 238 and b < 235
        top, body = im.crop((0, 0, w, 70)), im.crop((0, 106 if banner else 70, w, min(765, h)))
        canvas = Image.new("RGB", (w, top.height + body.height), "white")
        canvas.paste(top, (0, 0))
        canvas.paste(body, (0, top.height))
        canvas.save(ASSETS / f"{name}.png")
        out[name] = ASSETS / f"{name}.png"
    return out


def _axes(ax, fig):
    fig.patch.set_facecolor(HEX["BG"])
    ax.set_facecolor(HEX["BG"])
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(HEX["RULE"])
    ax.tick_params(colors=HEX["MUTED"], labelsize=10)
    ax.yaxis.label.set_color(HEX["MUTED"])
    ax.xaxis.label.set_color(HEX["MUTED"])
    ax.grid(axis="y", color=HEX["RULE"], lw=0.6, ls=(0, (1, 3)))


def make_charts() -> dict:
    plt.rcParams["font.family"] = "Bahnschrift"
    bh = T["by_horizon"]
    hs = sorted(bh, key=int)
    fig, ax = plt.subplots(figsize=(6.2, 3.8), dpi=200)
    _axes(ax, fig)
    style = {"ma28": ("#5E4E66", 1.3, "28-day mean"), "ma7": ("#8A7690", 1.3, "7-day mean"),
             "persist": (HEX["ONION"], 1.8, "Previous-day price"), "gru": (HEX["TOMATO"], 2.8, "GRU (P50)")}
    for k, (col, lw, lab) in style.items():
        ys = [bh[h][k]["MAE"] for h in hs]
        ax.plot([int(h) for h in hs], ys, color=col, lw=lw, marker="o", ms=3.5)
        ax.text(7.12, ys[-1], lab, color=col, fontsize=9.5, va="center")
    ax.set_xlim(0.8, 8.6)
    ax.set_xticks(range(1, 8))
    ax.set_xlabel("Days ahead")
    ax.set_ylabel("MAE, ₹ per quintal")
    fig.tight_layout()
    fig.savefig(ASSETS / "chart_horizon.png", facecolor=HEX["BG"])
    plt.close(fig)

    rows = list(csv.DictReader(open(ML / "reports" / "training_history.csv")))
    fig, ax = plt.subplots(figsize=(6.0, 3.3), dpi=200)
    _axes(ax, fig)
    ep = [int(r["epoch"]) for r in rows]
    ax.plot(ep, [float(r["train_loss"]) for r in rows], color=HEX["CHILLI"], lw=2)
    ax.plot(ep, [float(r["val_loss"]) for r in rows], color=HEX["TOMATO"], lw=2)
    ax.text(ep[-1] + 0.3, float(rows[-1]["train_loss"]), "training", color=HEX["CHILLI"], fontsize=9.5, va="center")
    ax.text(ep[-1] + 0.3, float(rows[-1]["val_loss"]), "validation", color=HEX["TOMATO"], fontsize=9.5, va="center")
    best = min(range(len(rows)), key=lambda i: float(rows[i]["val_loss"]))
    ax.axvline(ep[best], color=HEX["MUTED"], ls=":", lw=1)
    ax.text(ep[best] - 0.3, ax.get_ylim()[1], "kept", color=HEX["MUTED"], fontsize=9, va="top", ha="right")
    ax.set_xlim(0.5, ep[-1] + 4)
    ax.set_xlabel("Epoch")
    ax.set_ylabel("Pinball loss")
    fig.tight_layout()
    fig.savefig(ASSETS / "chart_training.png", facecolor=HEX["BG"])
    plt.close(fig)
    return {"horizon": ASSETS / "chart_horizon.png", "training": ASSETS / "chart_training.png"}


# ===================================================================== drawing helpers
def rect(slide, x, y, w, h, fill=None, line=None, lw=0.75, shape=MSO_SHAPE.RECTANGLE):
    s = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if fill is None:
        s.fill.background()
    else:
        s.fill.solid()
        s.fill.fore_color.rgb = fill
    if line is None:
        s.line.fill.background()
    else:
        s.line.color.rgb = line
        s.line.width = Pt(lw)
    s.shadow.inherit = False
    return s


def hline(slide, x1, x2, y, color, width=0.75, dash=False):
    c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y), Inches(x2), Inches(y))
    c.line.color.rgb = color
    c.line.width = Pt(width)
    if dash:
        ln = c.line._get_or_add_ln()
        d = etree.SubElement(ln, qn("a:prstDash"))
        d.set("val", "sysDot")
    return c


def vline(slide, x, y1, y2, color, width=0.75):
    c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x), Inches(y1), Inches(x), Inches(y2))
    c.line.color.rgb = color
    c.line.width = Pt(width)
    return c


def arrow(slide, x1, y1, x2, y2, color=MUTED, width=1.25):
    c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb = color
    c.line.width = Pt(width)
    tail = etree.SubElement(c.line._get_or_add_ln(), qn("a:tailEnd"))
    tail.set("type", "triangle")
    return c


def text(slide, x, y, w, h, paras, anchor=MSO_ANCHOR.TOP, rotation=0):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tb.rotation = rotation
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    for i, p_ in enumerate(paras):
        if isinstance(p_, str):
            p_ = {"t": p_}
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = p_.get("align", PP_ALIGN.LEFT)
        p.space_after = Pt(p_.get("after", 6))
        if "line" in p_:
            p.line_spacing = p_["line"]
        runs = p_["t"] if isinstance(p_["t"], list) else [(p_["t"], {})]
        for rt, ro in runs:
            r = p.add_run()
            r.text = rt
            f = r.font
            f.size = Pt(ro.get("size", p_.get("size", 15)))
            f.name = ro.get("font", p_.get("font", BODY))
            f.bold = ro.get("bold", p_.get("bold", False))
            f.italic = ro.get("italic", p_.get("italic", False))
            f.color.rgb = ro.get("color", p_.get("color", PAPER))
            sp = ro.get("spacing", p_.get("spacing"))
            if sp:
                r._r.get_or_add_rPr().set("spc", str(int(sp * 100)))
    return tb


def label(slide, x, y, w, t, color=ONION, size=10.5, align=PP_ALIGN.LEFT):
    return text(slide, x, y, w, 0.3, [{"t": t.upper(), "size": size, "font": HEAD, "color": color, "spacing": 2.2,
                                       "align": align}])


def entries(slide, x, y, w, items, size=13.5, gap=8, lead_color=PAPER):
    """Ledger-style entries: a lead phrase in Bahnschrift, the explanation in Sitka."""
    paras = []
    for lead, rest in items:
        paras.append({"t": [(lead + "  ", {"font": HEAD_BOLD, "color": lead_color, "size": size + 0.5}),
                            (rest, {"color": MUTED})], "size": size, "after": gap, "line": 1.12})
    return text(slide, x, y, w, 0.5, paras)


def plate(slide, path, x, y, w=None, h=None, no=None, caption=None):
    im = Image.open(path)
    ar = im.height / im.width
    if w and not h:
        h = w * ar
    elif h and not w:
        w = h / ar
    if no:
        label(slide, x, y - 0.32, 3, f"Plate {no:02d}", TOMATO, 9.5)
    rect(slide, x - 0.04, y - 0.04, w + 0.08, h + 0.08, fill=PAPER)
    slide.shapes.add_picture(str(path), Inches(x), Inches(y), Inches(w), Inches(h))
    if caption:
        text(slide, x, y + h + 0.12, w, 0.35, [{"t": caption, "size": 10.5, "color": MUTED, "italic": True}])
    return w, h


def figure(slide, path, x, y, w, caption=None):
    im = Image.open(path)
    h = w * im.height / im.width
    slide.shapes.add_picture(str(path), Inches(x), Inches(y), Inches(w), Inches(h))
    if caption:
        text(slide, x, y + h + 0.05, w, 0.3, [{"t": caption, "size": 10.5, "color": MUTED, "italic": True}])
    return h


def node(slide, x, y, w, h, title, body=None, edge=RULE, fill=PANEL, title_color=PAPER, size=13, body_size=10.5):
    rect(slide, x, y, w, h, fill=fill, line=edge, lw=1)
    paras = [{"t": title, "size": size, "font": HEAD_BOLD, "color": title_color, "after": 2, "align": PP_ALIGN.CENTER}]
    if body:
        paras.append({"t": body, "size": body_size, "color": MUTED, "align": PP_ALIGN.CENTER, "after": 0, "line": 1.0})
    text(slide, x + 0.08, y + 0.05, w - 0.16, h - 0.1, paras, anchor=MSO_ANCHOR.MIDDLE)


def ledger_rows(slide, x, y, w, rows, size=13, row_h=0.42, value_w=1.8, head=None, emphasis=None):
    """Account-book rows with dotted leaders: label ..... value."""
    if head:
        label(slide, x, y, w, head, ONION, 9.5)
        y += 0.38
    for i, (lab, val) in enumerate(rows):
        em = emphasis is not None and i == emphasis
        text(slide, x, y + i * row_h, w - value_w - 0.2, row_h,
             [{"t": lab, "size": size, "color": PAPER if em else MUTED, "font": HEAD if em else BODY}],
             anchor=MSO_ANCHOR.MIDDLE)
        text(slide, x + w - value_w, y + i * row_h, value_w, row_h,
             [{"t": val, "size": size + (2 if em else 1), "font": HEAD_BOLD if em else HEAD,
               "color": TOMATO if em else PAPER, "align": PP_ALIGN.RIGHT}], anchor=MSO_ANCHOR.MIDDLE)
        hline(slide, x, x + w, y + (i + 1) * row_h - 0.02, RULE, 0.6, dash=True)
    return y + len(rows) * row_h


def grid_table(slide, x, y, col_w, rows, size=12, row_h=0.4, emphasis_row=None):
    """Minimal table: header in Bahnschrift rose, hairlines between rows, no boxes."""
    for r_, row in enumerate(rows):
        cx = x
        for c_, cell in enumerate(row):
            head = r_ == 0
            em = r_ == emphasis_row
            text(slide, cx, y + r_ * row_h, col_w[c_] - 0.1, row_h,
                 [{"t": str(cell), "size": size - (1.5 if head else 0), "font": HEAD if (head or c_ > 0) else BODY,
                   "color": ONION if head else (TOMATO if em else (PAPER if c_ == 0 else MUTED)),
                   "bold": em, "spacing": 1.2 if head else None}], anchor=MSO_ANCHOR.MIDDLE)
            cx += col_w[c_]
        hline(slide, x, x + sum(col_w), y + (r_ + 1) * row_h - 0.02, TOMATO if r_ == 0 else RULE, 0.9 if r_ == 0 else 0.5)


# ===================================================================== page furniture
def page(prs, n, act, kicker, title, notes, ruled=True):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = BG
    if ruled:
        y = 1.75
        while y < 6.95:
            hline(s, MARGIN_X + 0.1, 13.333, y, LEDGER, 0.5)
            y += 0.42
    vline(s, MARGIN_X, 0, 7.5, TOMATO, 1.25)
    vline(s, MARGIN_X + 0.06, 0, 7.5, TOMATO, 0.5)
    text(s, 0.18, 0.42, 0.75, 0.5, [{"t": f"{n:02d}", "size": 22, "font": HEAD_LIGHT, "color": TOMATO,
                                     "align": PP_ALIGN.CENTER}])
    if act:
        text(s, -2.25, 4.0, 5.4, 0.35, [{"t": act.upper(), "size": 9.5, "font": HEAD, "color": MUTED, "spacing": 3,
                                         "align": PP_ALIGN.CENTER}], rotation=270)
    label(s, LEFT, 0.45, 9, kicker)
    text(s, LEFT, 0.72, 11.3, 0.8, [{"t": title, "size": 30, "font": HEAD, "color": PAPER}])
    rect(s, LEFT, 1.42, 0.7, 0.05, fill=TOMATO)
    text(s, 9.3, 7.08, 3.55, 0.3, [{"t": f"HARVESTCIRCLE  ·  FOLIO {n:02d} OF {TOTAL}", "size": 8.5, "font": HEAD,
                                    "color": MUTED, "spacing": 1.5, "align": PP_ALIGN.RIGHT}])
    s.notes_slide.notes_text_frame.text = notes
    return s


def act_opener(prs, n, numeral, name, line, contents, notes):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = BG
    vline(s, MARGIN_X, 0, 7.5, TOMATO, 1.25)
    vline(s, MARGIN_X + 0.06, 0, 7.5, TOMATO, 0.5)
    text(s, 0.18, 0.42, 0.75, 0.5, [{"t": f"{n:02d}", "size": 22, "font": HEAD_LIGHT, "color": TOMATO,
                                     "align": PP_ALIGN.CENTER}])
    text(s, LEFT - 0.1, 0.9, 6.0, 5.5, [{"t": numeral, "size": 300, "font": HEAD_LIGHT, "color": TOMATO, "line": 0.8}])
    label(s, 7.1, 2.05, 5.5, f"Act {numeral}", ONION, 12)
    text(s, 7.1, 2.45, 5.8, 1.0, [{"t": name, "size": 40, "font": HEAD, "color": PAPER}])
    text(s, 7.1, 3.35, 5.6, 1.0, [{"t": line, "size": 15, "color": MUTED, "italic": True, "line": 1.15}])
    y = 4.55
    for i, c in enumerate(contents):
        text(s, 7.1, y + i * 0.42, 0.6, 0.4, [{"t": c[0], "size": 13, "font": HEAD, "color": TOMATO}],
             anchor=MSO_ANCHOR.MIDDLE)
        text(s, 7.75, y + i * 0.42, 5.0, 0.4, [{"t": c[1], "size": 13, "color": PAPER}], anchor=MSO_ANCHOR.MIDDLE)
        hline(s, 7.1, 12.7, y + (i + 1) * 0.42 - 0.03, RULE, 0.5, dash=True)
    s.notes_slide.notes_text_frame.text = notes
    return s


def timestamp(slide, when, who, x=LEFT, y=1.75):
    rect(slide, x, y, 2.05, 0.62, fill=TOMATO)
    text(slide, x + 0.12, y + 0.04, 1.9, 0.55, [{"t": when, "size": 19, "font": HEAD_BOLD, "color": BG, "after": 0}],
         anchor=MSO_ANCHOR.MIDDLE)
    text(slide, x + 2.2, y + 0.05, 3.5, 0.55, [{"t": who.upper(), "size": 10.5, "font": HEAD, "color": ONION,
                                                "spacing": 2}], anchor=MSO_ANCHOR.MIDDLE)


def underneath(slide, x, y, w, h, items):
    rect(slide, x, y, w, h, fill=PANEL, line=RULE)
    rect(slide, x, y, 0.06, h, fill=CHILLI)
    label(slide, x + 0.3, y + 0.2, w - 0.5, "What happens underneath", CHILLI, 9.5)
    entries(slide, x + 0.3, y + 0.58, w - 0.55, items, size=12.5, gap=7)


# ===================================================================== the deck
def build(sc: dict, ch: dict) -> None:
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)

    # ---------------------------------------------------------------- 01 cover
    s = prs.slides.add_slide(prs.slide_layouts[6])
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = BG
    y = 0.4
    while y < 5.9:
        hline(s, MARGIN_X + 0.1, 13.333, y, LEDGER, 0.5)
        y += 0.42
    vline(s, MARGIN_X, 0, 7.5, TOMATO, 1.25)
    vline(s, MARGIN_X + 0.06, 0, 7.5, TOMATO, 0.5)
    label(s, LEFT, 0.9, 10, "Deep Learning  CDS301   ·   Sai University   ·   Semester V, 2026–27", ONION, 11)
    text(s, LEFT - 0.05, 1.35, 11.5, 1.7, [{"t": "HarvestCircle", "size": 88, "font": HEAD_LIGHT, "color": PAPER}])
    text(s, LEFT, 2.95, 8.6, 1.2, [{"t": "Households say what they need. Nearby farmers answer with their own price. "
                                         "A GRU model tells the farmer where the market is heading.", "size": 18,
                                    "color": MUTED, "line": 1.2, "italic": True}])
    text(s, LEFT, 4.45, 7, 0.9, [
        {"t": [("Presented by  ", {"color": MUTED}), ("[Team member names]", {})], "size": 13, "after": 4},
        {"t": [("Course instructor  ", {"color": MUTED}), ("[Faculty name]", {})], "size": 13}])
    # mandi price board
    rect(s, MARGIN_X + 0.08, 5.95, 13.333 - MARGIN_X - 0.08, 1.1, fill=PANEL)
    hline(s, MARGIN_X + 0.08, 13.333, 5.95, TOMATO, 1)
    label(s, LEFT, 6.05, 11.4, "Mandi board  ·  latest AGMARKNET modal price, late Nov 2026  ·  ₹ per kg  ·  "
                               "7-day change", MUTED, 8.5)
    items = ticker_items()
    cw = (RIGHT - LEFT) / max(len(items), 1)
    for i, (c, m, p, chg) in enumerate(items):
        x = LEFT + i * cw
        up = chg >= 0
        text(s, x, 6.33, cw - 0.1, 0.3, [{"t": f"{c.upper()} · {m}", "size": 9, "font": HEAD, "color": ONION,
                                         "spacing": 1}])
        text(s, x, 6.58, cw - 0.1, 0.4, [{"t": [(f"₹{p:.1f}", {"font": HEAD_BOLD, "size": 17, "color": PAPER}),
                                               (f"   {'▲' if up else '▼'} {abs(chg):.0f}%",
                                                {"font": HEAD, "size": 11, "color": CHILLI if not up else TOMATO})]}])
    s.notes_slide.notes_text_frame.text = (
        "HarvestCircle is a working web application. The buyer states a requirement first, and nearby farmers answer "
        "with offers at their own price. The deep learning part is a GRU model trained on real AGMARKNET wholesale prices; "
        "the strip at the bottom shows the latest real prices from that data. We will follow one order through the "
        "system in four acts.")

    # ---------------------------------------------------------------- 02 two people
    s = page(prs, 2, "Prologue", "Prologue  ·  the people in this story", "Two people, twelve kilometres apart",
             "Lakshmi and Priya are the demonstration personas used throughout; their data in the app is labelled as demo "
             "data. Lakshmi grows tomatoes on one and a half acres near Coimbatore. Priya lives in the city and wants a "
             "specific quantity on a specific day. The three figures at the bottom explain why connecting them matters: "
             "most holdings are small, prices swing widely, and direct sale today happens only face to face.")
    for i, (who, role, lines, col) in enumerate([
        ("Lakshmi R", "Farmer  ·  Madampatti, Coimbatore  ·  1.5 acres",
         ["Sells small lots through intermediaries.", "Has no view of what buyers nearby want today.",
          "Sets prices without knowing where the mandi is heading."], CHILLI),
        ("Priya N", "Buyer  ·  R.S. Puram, Coimbatore",
         ["Wants 5 kg of tomatoes tomorrow, before 6 PM.", "Can only choose from what a shop or app already stocks.",
          "Has no way to ask farmers directly."], ONION)]):
        x = LEFT + i * 5.85
        text(s, x, 1.8, 5.4, 0.6, [{"t": who, "size": 30, "font": HEAD, "color": col}])
        label(s, x, 2.45, 5.4, role, MUTED, 9.5)
        text(s, x, 2.85, 5.4, 1.6, [{"t": l_, "size": 14.5, "after": 6} for l_ in lines])
    hline(s, LEFT, RIGHT, 4.45, RULE, 0.75)
    label(s, LEFT, 4.6, 6, "Why it matters", TOMATO, 9.5)
    for i, (num, txt_) in enumerate([("~86%", "of India’s operational holdings are small or marginal "
                                             "(Agriculture Census 2015-16)"),
                                     ("3.96×", "median high-to-low swing in tomato prices within one market, "
                                               "Jun–Nov 2026 (our data)"),
                                     ("92", "farmer-market price series report daily in four districts: direct sale "
                                            "exists, but only in person")]):
        x = LEFT + i * 3.85
        text(s, x, 4.95, 3.6, 0.8, [{"t": num, "size": 44, "font": HEAD_LIGHT, "color": PAPER}])
        text(s, x, 5.8, 3.5, 1.0, [{"t": txt_, "size": 12, "color": MUTED, "line": 1.1}])

    # ---------------------------------------------------------------- 03 chain comparison
    s = page(prs, 3, "Prologue", "Prologue  ·  the idea", "Reverse the direction of the order",
             "In the usual chain, produce moves through several hands and the price is formed far from both the farmer "
             "and the household. HarvestCircle starts from the household’s requirement. Farmers within the chosen radius "
             "see it and answer with their own price and quantity; the buyer chooses; a local agent carries the produce "
             "directly. Two complementary routes exist: buying harvested stock directly, and pooling demand as a "
             "neighbourhood group.")
    label(s, LEFT, 1.8, 6, "The usual chain", MUTED, 10)
    chain = ["Farmer", "Commission agent", "Wholesale mandi", "Retailer", "Household"]
    for i, c in enumerate(chain):
        x = LEFT + i * 2.32
        node(s, x, 2.2, 1.95, 0.75, c, edge=RULE, size=13)
        if i < len(chain) - 1:
            arrow(s, x + 1.97, 2.575, x + 2.3, 2.575, RULE)
    text(s, LEFT, 3.05, 11.4, 0.4, [{"t": "Produce flows one way; the household’s specific need never reaches the farmer.",
                                     "size": 12.5, "color": MUTED, "italic": True}])
    label(s, LEFT, 3.75, 6, "HarvestCircle", TOMATO, 10)
    flow = [("Household", "posts a requirement"), ("Nearby farmers", "offer own price"),
            ("Household", "compares, chooses"), ("Farmer", "confirms, stock reserved"), ("Local agent", "QR → OTP")]
    for i, (h, b) in enumerate(flow):
        x = LEFT + i * 2.32
        node(s, x, 4.15, 1.95, 0.95, h, b, edge=TOMATO if i in (0, 3) else RULE, size=13, body_size=10.5)
        if i < len(flow) - 1:
            arrow(s, x + 1.97, 4.625, x + 2.3, 4.625, TOMATO)
    entries(s, LEFT, 5.45, 11.4, [("Also:", "order harvested stock directly from a listing, or join a neighbourhood "
                                            "group buy where each household sets its own maximum price."),
                                  ("Four roles:", "consumer, farmer, delivery agent and administrator, each with its "
                                                  "own interface and server-enforced permissions.")], 13, gap=6)

    # ---------------------------------------------------------------- 04 act I
    act_opener(prs, 4, "I", "The order", "One real request, followed from Priya’s phone to her doorstep.",
               [("05", "18:40  Priya posts a request"), ("06", "18:55  Lakshmi prices an offer"),
                ("07", "19:10  Priya compares offers"), ("08", "19:20  The farmer confirms"),
                ("09", "Next day  Delivery and hand-over")],
               "Act one follows a single order. The times on these slides are illustrative; the screens are real captures "
               "from the running application.")

    # ---------------------------------------------------------------- 05 request
    s = page(prs, 5, "Act I · The order", "Act I  ·  step one", "Priya posts what she needs",
             "Priya chooses the crop, quantity, date, the latest acceptable delivery time, an optional budget and a "
             "search radius. Before she submits, the server previews how many farmers qualify, without saving anything. "
             "When she submits, the request is stored and every eligible farmer is notified in the app.")
    timestamp(s, "Day 1 · 18:40", "Consumer")
    plate(s, sc["form"], LEFT, 2.75, w=6.15, no=1, caption="Request form with delivery address, crop, quantity, date, "
                                                            "time window and radius")
    underneath(s, 7.95, 1.75, 4.9, 4.95, [
        ("Distance", "bounding-box filter in SQL, then exact Haversine distance within the radius."),
        ("Availability", "the farmer has harvested stock, or has declared the crop for that date."),
        ("Lead time", "the farmer’s usual notice period must fit before 6 PM tomorrow."),
        ("Quantity", "enough for 5 kg, unless splitting between farmers is allowed."),
        ("No match", "the app names the nearest farmer and the distance instead of an empty page.")])

    # ---------------------------------------------------------------- 06 farmer offer
    s = page(prs, 6, "Act I · The order", "Act I  ·  step two", "Lakshmi prices her offer, with the market in view",
             "Lakshmi sees the request with an approximate distance only. While she enters her quantity and price, the "
             "form shows the wholesale reference for the nearest farmer market, Vadavalli Uzhavar Sandhai, 6.7 km away: "
             "the latest price and the GRU forecast for the next seven days with its likely range. Her asking price is "
             "compared with the market. The forecast informs; she sets the price.")
    timestamp(s, "Day 1 · 18:55", "Farmer")
    plate(s, sc["farmer_offer"], LEFT, 2.75, w=6.15, no=2, caption="Offer form with the GRU price reference for the "
                                                                    "nearest market")
    underneath(s, 7.95, 1.75, 4.9, 4.95, [
        ("Nearest market", "chosen by distance from Lakshmi’s farm among the 31 markets the model knows."),
        ("Live inference", "last 28 days → GRU → 7-day P10, P50 and P90, converted to ₹ per kg."),
        ("Provenance", "the data date and this market’s own test error are shown with the number."),
        ("Privacy", "Priya’s address is not shown; only the approximate area and distance."),
        ("Not a sale", "if chosen, Lakshmi must confirm again before stock is reserved.")])

    # ---------------------------------------------------------------- 07 compare
    s = page(prs, 7, "Act I · The order", "Act I  ·  step three", "Priya compares offers, and sees why they rank",
             "Each live offer gets a score out of 100 from six factors. The weights are shown to the buyer, and each offer "
             "can be expanded to reveal its factor values. In the recorded demonstration the cheaper, partial offer "
             "ranked first, but the buyer chose the full five kilograms. The ranking advises; the buyer decides.")
    timestamp(s, "Day 1 · 19:10", "Consumer")
    plate(s, sc["compare"], LEFT, 2.75, w=6.15, no=3, caption="Ranked offers with score, distance, reliability and "
                                                               "small-farmer badge")
    label(s, 7.95, 1.8, 4.9, "Score  =  Σ weight × factor  (0–100)", CHILLI, 10)
    grid_table(s, 7.95, 2.2, [1.55, 0.9, 2.45], [["Factor", "Weight", "Scored as"],
                                                 ["Price", "0.35", "cheapest = 1"],
                                                 ["Distance", "0.20", "1 − d ÷ radius"],
                                                 ["Quantity", "0.15", "share of need"],
                                                 ["Reliability", "0.15", "smoothed record"],
                                                 ["Time", "0.10", "slack to deadline"],
                                                 ["Small farmer", "0.05", "≤ 2 hectares"]], size=12.5, row_h=0.42)
    text(s, 7.95, 5.3, 4.9, 1.4, [{"t": "Nothing is selected automatically. New farmers start from a neutral "
                                        "reliability value, and the small-farmer weight is small and disclosed.",
                                   "size": 12.5, "color": MUTED, "line": 1.12}])

    # ---------------------------------------------------------------- 08 confirm
    s = page(prs, 8, "Act I · The order", "Act I  ·  step four", "The farmer confirms, and the stock is held",
             "Choosing an offer does not create a confirmed order. The farmer must confirm, and at that moment the stock "
             "is reserved by one conditional database update: the availability check and the increment happen in a "
             "single statement, so two buyers can never take the same kilograms. The confirmed order then shows a QR code "
             "unique to it. This farmer uses the Tamil interface.")
    timestamp(s, "Day 1 · 19:20", "Farmer")
    plate(s, sc["farmer_qr"], LEFT, 2.75, w=6.15, no=4, caption="Confirmed order in Tamil with the order-specific "
                                                                 "pickup QR")
    rect(s, 7.95, 1.75, 4.9, 1.95, fill=PANEL, line=RULE)
    label(s, 8.2, 1.9, 4.5, "The reservation, in one statement", CHILLI, 9.5)
    text(s, 8.2, 2.25, 4.5, 1.4, [
        {"t": "UPDATE inventory_batches", "size": 11.5, "font": MONO, "color": ONION, "after": 0},
        {"t": "SET reserved = reserved + :q", "size": 11.5, "font": MONO, "after": 0},
        {"t": "WHERE id = :batch AND status='active'", "size": 11.5, "font": MONO, "after": 0},
        {"t": "  AND total - reserved - sold >= :q", "size": 11.5, "font": MONO, "color": TOMATO, "after": 0}])
    entries(s, 7.95, 3.95, 4.9, [("Zero rows changed", "means the stock is gone; the buyer is told immediately."),
                                 ("Second safety net", "a CHECK constraint forbids overselling at database level."),
                                 ("Tested", "eight simultaneous buyers; exactly the available stock is sold."),
                                 ("Unconfirmed in 2 h", "cancelled automatically, any hold released.")], 12.5, gap=7)

    # ---------------------------------------------------------------- 09 delivery
    s = page(prs, 9, "Act I · The order", "Act I  ·  step five", "Pickup by QR, hand-over by OTP, tracked in between",
             "An approved agent within 30 km accepts the job and sees both addresses and contact numbers, only for this "
             "delivery. At the farm the agent scans the QR; the reserved stock becomes sold. Priya follows the agent on a "
             "live map and reads out her six-digit code only when the produce arrives. Location updates are refused "
             "outside an active job, so agents are never tracked off duty.")
    timestamp(s, "Day 2 · 09:30", "Agent  ·  Consumer")
    plate(s, sc["agent_pickup"], LEFT, 2.75, w=5.6, no=5, caption="Agent: location sharing, QR pickup, customer details")
    plate(s, sc["tracking"], 7.25, 2.75, w=5.6, no=6, caption="Priya: progress, her OTP, and the agent 2.2 km from the "
                                                               "farm")

    # ---------------------------------------------------------------- 10 more routes
    s = page(prs, 10, "Act I · The order", "Act I  ·  other routes", "When one household is not enough",
             "Neighbours can pool demand into a lot worth a farmer’s trip. Every member sets a maximum price, which is "
             "their consent; members whose limit is below the awarded offer are simply not charged. Each household still "
             "gets its own order. Groups that miss the minimum by the deadline close without charging anyone. The second "
             "plate shows a farmer dashboard with Tamil navigation.")
    plate(s, sc["group"], LEFT, 2.1, w=5.6, no=7, caption="Neighbourhood group: demand collected, minimums, deadlines")
    plate(s, sc["farmer_dash"], 7.25, 2.1, w=5.6, no=8, caption="Farmer dashboard, Tamil navigation")

    # ---------------------------------------------------------------- 11 act II
    act_opener(prs, 11, "II", "The forecast", "What sits behind the price reference Lakshmi saw in step two.",
               [("12", "Where the numbers come from"), ("13", "The model"), ("14", "How it was chosen"),
                ("15", "How well it does"), ("16", "How it reaches the screen")],
               "Act two explains the deep learning component: the data, the GRU model, how the configuration was chosen "
               "without looking at the test set, the results on unseen data, and how inference is served in the app.")

    # ---------------------------------------------------------------- 12 data
    s = page(prs, 12, "Act II · The forecast", "Act II  ·  data", "From 78,743 government records to 92 clean series",
             "The data is the AGMARKNET variety-wise daily price resource from data.gov.in, downloaded through its API. "
             "Inspection showed that dense daily data only begins in mid-2024, that arrival quantities are absent, and "
             "that duplicates and a few implausible prices exist. Every rule applied is logged and nothing is invented. "
             "Short gaps are carried forward with a mask; long gaps break the sequence.")
    stages = [("Downloaded records", 78743), ("After exact duplicates", 75459), ("After pre-2024 years", 74807),
              ("Clean daily observations", 59644)]
    mx = 78743
    for i, (lab, val) in enumerate(stages):
        y = 1.95 + i * 0.95
        w = 6.0 * val / mx
        rect(s, LEFT, y, w, 0.5, fill=TOMATO if i == 3 else PANEL2)
        text(s, LEFT, y + 0.55, 6.3, 0.3, [{"t": lab, "size": 11.5, "color": MUTED}])
        text(s, LEFT + w + 0.15, y, 1.6, 0.5, [{"t": f"{val:,}", "size": 18, "font": HEAD, "color": PAPER}],
             anchor=MSO_ANCHOR.MIDDLE)
    text(s, LEFT, 5.85, 7.4, 0.9, [{"t": "Also: 296 same-day multi-variety rows merged by median; 10 anomalies above "
                                         "2.5× the local median removed; 144 series with under 400 days dropped.",
                                    "size": 11.5, "color": MUTED, "line": 1.1}])
    ledger_rows(s, 9.0, 1.85, 3.85, [("Source", "data.gov.in"), ("Licence", "GODL-India"), ("Crops", "3"),
                                     ("Markets", "31"), ("Districts", "4"), ("Series", "92"),
                                     ("Span", "Jun 24 – Nov 26"), ("Arrivals field", "absent")],
                size=12.5, value_w=1.75, head="Dataset card")

    # ---------------------------------------------------------------- 13 model
    s = page(prs, 13, "Act II · The forecast", "Act II  ·  model", "One GRU for every market, three answers per day",
             "A single global GRU serves all 92 series. Each input is 28 days of standardised log prices with a mask for "
             "real observations, the gap length and day-of-week signals, joined with learned embeddings for the crop and "
             "the market. The network predicts the change from the last known price, so ‘no change’ is the baseline it "
             "must beat. It outputs the 10th, 50th and 90th percentiles for each of the next seven days, and these are "
             "constrained never to cross.")
    y0 = 2.15
    node(s, LEFT, y0, 2.4, 1.35, "28-day window", "log modal, min, max\nobserved mask · gap\nday of week")
    node(s, LEFT, y0 + 1.65, 2.4, 1.0, "Embeddings", "crop 4-d · market 4-d")
    node(s, 4.35, y0 + 0.7, 1.75, 1.2, "Join", "28 × 15")
    node(s, 6.6, y0 + 0.55, 2.0, 1.5, "GRU", "1 layer\n32 units", edge=TOMATO, title_color=TOMATO, size=18)
    node(s, 9.1, y0 + 0.7, 1.75, 1.2, "Dense", "32 · ReLU\ndropout 0.3")
    node(s, 11.25, y0 + 0.45, 1.6, 1.7, "7 × 3", "P10 · P50 · P90\nper day", edge=CHILLI, title_color=CHILLI, size=18)
    arrow(s, 3.82, y0 + 0.65, 4.33, y0 + 1.15, MUTED)
    arrow(s, 3.82, y0 + 2.15, 4.33, y0 + 1.45, MUTED)
    arrow(s, 6.12, y0 + 1.3, 6.58, y0 + 1.3, MUTED)
    arrow(s, 8.62, y0 + 1.3, 9.08, y0 + 1.3, MUTED)
    arrow(s, 10.87, y0 + 1.3, 11.23, y0 + 1.3, MUTED)
    grid_table(s, LEFT, 5.25, [2.3, 2.4, 2.25, 2.2, 2.3],
               [["Loss", "Optimiser", "Regularisation", "Parameters", "Trained on"],
                ["Pinball, 3 quantiles", "Adam 5e-4, batch 256", "dropout · decay 1e-4", "6,589", "laptop CPU, 123 s"]],
               size=12.5, row_h=0.45)

    # ---------------------------------------------------------------- 14 selection
    s = page(prs, 14, "Act II · The forecast", "Act II  ·  selection", "Chosen on validation, judged on unseen months",
             "The split follows time: training to December 2025, validation from January to May 2026, and a test period "
             "from June to November 2026. Normalisation uses training data only. Four configurations were fixed in "
             "advance and compared on validation error. The first, with month-of-year features, overfitted after one "
             "epoch because it could memorise specific months from only a year and a half of training data; removing "
             "those features solved it.")
    # timeline bar
    segs = [("TRAIN", "Jun 2024 – Dec 2025", 7.0, PANEL2), ("VALIDATE", "Jan – May 2026", 2.0, ONION),
            ("TEST", "Jun – Nov 2026", 2.4, TOMATO)]
    x = LEFT
    for name, span, w, col in segs:
        rect(s, x, 1.85, w - 0.05, 0.42, fill=col)
        text(s, x + 0.12, 1.85, w - 0.2, 0.42, [{"t": name, "size": 11, "font": HEAD_BOLD,
                                                 "color": PAPER if col == PANEL2 else BG, "spacing": 2}],
             anchor=MSO_ANCHOR.MIDDLE)
        text(s, x, 2.33, w, 0.3, [{"t": span, "size": 10.5, "color": MUTED}])
        x += w
    grid_table(s, LEFT, 2.95, [1.85, 0.85, 1.05, 1.15, 1.15],
               [["Config", "Month", "GRU", "Val MAE", "Test MAE"], ["A", "yes", "64 × 2", "346.1", "391.4"],
                ["B", "no", "64 × 2", "322.5", "381.6"], ["C  chosen", "no", "32 × 1", "313.9", "377.6"],
                ["D", "yes", "32 × 1", "333.5", "390.0"], ["Previous day", "–", "–", "321.6", "390.1"]],
               size=12.5, row_h=0.43, emphasis_row=3)
    text(s, LEFT, 5.65, 6.0, 1.0, [{"t": "Test errors are listed for transparency. They played no part in the choice.",
                                    "size": 12, "color": MUTED, "italic": True}])
    figure(s, ch["training"], 7.55, 2.95, 5.3, caption="Loss curves of the chosen configuration")

    # ---------------------------------------------------------------- 15 results
    o = T["overall"]
    s = page(prs, 15, "Act II · The forecast", "Act II  ·  results", "Better than every baseline, honestly by a little",
             "On 96,454 forecast points from the unseen test period, the GRU has the lowest error of all methods. Against "
             "the previous day’s price the improvement is 3.2 percent overall. The chart shows where it comes from: at one "
             "day ahead the two are equal, and from day three to day seven the GRU is clearly better. Its 10–90 percent "
             "range contains the true price 78.6 percent of the time, close to the ideal 80. Daily vegetable prices are "
             "very persistent, which is why the margin is modest.")
    for i, (num, cap, col) in enumerate([(f"{T['gru_mae_improvement_vs_persistence_%']}%", "lower error than the "
                                                                                           "previous-day price", TOMATO),
                                         (f"{T['interval_p10_p90_coverage_%']}%", "of true prices inside the "
                                                                                  "P10–P90 range", ONION),
                                         (f"{META['inference_latency_ms_cpu']} ms", "per forecast, laptop CPU", PAPER)]):
        text(s, LEFT + i * 2.05, 1.8, 2.0, 0.8, [{"t": num, "size": 34, "font": HEAD_LIGHT, "color": col}])
        text(s, LEFT + i * 2.05, 2.55, 1.85, 0.7, [{"t": cap, "size": 11, "color": MUTED, "line": 1.05}])
    ledger_rows(s, LEFT, 3.55, 5.9, [("MAE, GRU", f"₹{o['gru']['MAE']}"), ("MAE, previous-day price",
                                                                          f"₹{o['persist']['MAE']}"),
                                     ("MAE, 7-day mean", f"₹{o['ma7']['MAE']}"),
                                     ("MAPE, GRU vs previous day", f"{o['gru']['MAPE_%']}% · {o['persist']['MAPE_%']}%"),
                                     ("Best / worst market, 1 day", "₹42.5 · ₹944.9")],
                size=12.5, value_w=2.3, head="Test period, ₹ per quintal", emphasis=0)
    figure(s, ch["horizon"], 7.55, 1.85, 5.3, caption="Error by days ahead: equal at day 1, the gap opens from day 3")

    # ---------------------------------------------------------------- 16 in the product
    s = page(prs, 16, "Act II · The forecast", "Act II  ·  serving", "From a saved checkpoint to a number on screen",
             "The API loads the checkpoint once. For each request it reads the last 28 days for that market from the "
             "database, builds exactly the same features used in training, runs the GRU, converts back to rupees and "
             "caches the answer until new data arrives. If fewer than fourteen recent observations exist, it returns the "
             "reason instead of a number. The same forecast appears on the farmer’s form and in this price explorer.")
    plate(s, sc["prices"], LEFT, 2.1, w=6.4, no=9, caption="Price explorer: history, 7-day forecast and range, latency, "
                                                            "test error")
    entries(s, 8.15, 1.85, 4.7, [("One code path", "training and serving import the same feature module."),
                                 ("Cached", "recomputed only when the data date or model version changes."),
                                 ("Shown with it", "model version, data date, the market’s own test error."),
                                 ("Refuses to guess", "too little recent data gives a reason, not a number."),
                                 ("Cost", "about 2 ms on CPU; no GPU needed to run it.")], 13, gap=10)

    # ---------------------------------------------------------------- 17 act III
    act_opener(prs, 17, "III", "The system", "How the parts fit, and what the system refuses to let go wrong.",
               [("18", "Architecture in three layers"), ("19", "Six guarantees, and how each is enforced")],
               "Act three steps back to the whole system: how it is layered, and the specific guarantees it enforces, "
               "each linked to a mechanism and to a test.")

    # ---------------------------------------------------------------- 18 architecture
    s = page(prs, 18, "Act III · The system", "Act III  ·  architecture", "Three layers, one direction of trust",
             "The experience layer is a React application with one interface per role, in English or Tamil. It talks to "
             "a FastAPI service layer over REST and receives live updates over WebSockets. Every permission is checked "
             "there, never only in the browser. The data and model layer holds 26 tables, photo storage and the GRU "
             "checkpoint, which is trained offline from AGMARKNET data. OpenStreetMap supplies tiles, address search "
             "and routing.")
    layers = [("Experience", "React · TypeScript · Leaflet · English / Tamil",
               ["Consumer", "Farmer", "Delivery agent", "Administrator"], ONION),
              ("Services", "FastAPI · 99 endpoints · JWT + server-side roles · WebSockets",
               ["Matching", "Inventory", "Orders", "Delivery", "Rule engine", "ml_service"], TOMATO),
              ("Data & model", "SQLite → PostgreSQL · storage · offline training",
               ["26 tables", "Photos", "GRU checkpoint", "AGMARKNET", "OpenStreetMap"], CHILLI)]
    for i, (name, sub, boxes, col) in enumerate(layers):
        y = 1.85 + i * 1.6
        rect(s, LEFT, y, 11.45, 1.35, fill=PANEL, line=RULE)
        rect(s, LEFT, y, 0.07, 1.35, fill=col)
        text(s, LEFT + 0.25, y + 0.15, 2.4, 0.5, [{"t": name, "size": 20, "font": HEAD, "color": col}])
        text(s, LEFT + 0.25, y + 0.62, 2.6, 0.7, [{"t": sub, "size": 10, "color": MUTED, "line": 1.05}])
        bw = (11.45 - 3.15 - 0.15 * (len(boxes) - 1) - 0.2) / len(boxes)
        for j, b in enumerate(boxes):
            node(s, LEFT + 3.15 + j * (bw + 0.15), y + 0.3, bw, 0.75, b, edge=RULE, fill=PANEL2, size=12.5)
        if i < 2:
            arrow(s, LEFT + 1.4, y + 1.37, LEFT + 1.4, y + 1.58, MUTED)

    # ---------------------------------------------------------------- 19 guarantees
    s = page(prs, 19, "Act III · The system", "Act III  ·  guarantees", "Six things the system will not allow",
             "These six guarantees summarise the design. Each is enforced by a specific mechanism on the server and "
             "checked by automated tests. They matter more than any single feature, because a marketplace depends on "
             "trust between strangers.")
    g = [("No overselling", "Conditional update plus CHECK constraint", "8-buyer race test"),
         ("No charge without consent", "Farmer must confirm; group members set a price ceiling", "flow + group tests"),
         ("No unverified hand-off", "QR at the farm, OTP at the door, five attempts", "wrong QR / OTP tests"),
         ("No off-duty tracking", "Location accepted only during an active job", "returns 409 after delivery"),
         ("No invented availability", "Eligibility from stock or declared crops; nearest farmer shown", "no-match test"),
         ("No fabricated forecast", "Needs 14 recent days; shows data date and error", "price endpoint tests")]
    for i, (h, how, test) in enumerate(g):
        col, row = i % 3, i // 3
        x, y = LEFT + col * 3.87, 1.9 + row * 2.45
        rect(s, x, y, 3.65, 2.2, fill=PANEL, line=RULE)
        text(s, x + 0.22, y + 0.15, 0.8, 0.5, [{"t": f"{i + 1:02d}", "size": 15, "font": HEAD, "color": TOMATO}])
        text(s, x + 0.22, y + 0.55, 3.25, 0.6, [{"t": h, "size": 17, "font": HEAD, "color": PAPER}])
        text(s, x + 0.22, y + 1.05, 3.25, 0.7, [{"t": how, "size": 12, "color": MUTED, "line": 1.08}])
        hline(s, x + 0.22, x + 3.43, y + 1.72, RULE, 0.5, dash=True)
        text(s, x + 0.22, y + 1.78, 3.25, 0.35, [{"t": [("TESTED  ", {"font": HEAD, "size": 9, "color": CHILLI,
                                                                       "spacing": 1.5}),
                                                       (test, {"size": 11, "color": PAPER})]}])

    # ---------------------------------------------------------------- 20 act IV
    act_opener(prs, 20, "IV", "The ledger", "What was measured, what it would cost, and what is still unproven.",
               [("21", "Tests and timings"), ("22", "Money: fees, costs, pilot"), ("23", "What we have not proven")],
               "Act four is the accounting: tests and measured speeds, the business model with its assumptions marked, "
               "and an honest list of what has not yet been shown.")

    # ---------------------------------------------------------------- 21 tests
    s = page(prs, 21, "Act IV · The ledger", "Act IV  ·  quality", "Tests and timings",
             "There are 102 backend tests and 9 frontend tests, all passing, and a script that performs the entire "
             "demonstration through the API in about two and a half seconds. Timings are medians of nine runs. Testing "
             "the app ourselves also exposed real usability problems, listed on the right, which were fixed.")
    ledger_rows(s, LEFT, 1.85, 5.6, [("Backend automated tests", "102 / 102"), ("Frontend automated tests", "9 / 9"),
                                     ("Scripted end-to-end demo", "2.5 s"), ("Log in (bcrypt, cost 12)", "268 ms"),
                                     ("Browse listings, 25 km", "5.8 ms"), ("Create request and match", "14.9 ms"),
                                     ("Rank offers", "6.0 ms"), ("GRU forecast", "1.86 ms")],
                size=13, value_w=1.6, head="Measured", emphasis=0)
    label(s, 7.6, 1.85, 5.2, "Found by using it ourselves, then fixed", TOMATO, 9.5)
    entries(s, 7.6, 2.25, 5.25, [("Phone format", "+91 and spaced numbers were rejected."),
                                 ("Finding a village", "no address search; laptop GPS kilometres off, no warning."),
                                 ("Minimum order", "set to the whole batch, it silently blocked small orders."),
                                 ("Wrong address", "a buyer 170 km away saw nothing; now the nearest farmer and distance "
                                                   "are named."),
                                 ("Errors", "technical messages replaced with plain ones under each field.")], 12.5,
            gap=9)

    # ---------------------------------------------------------------- 22 money
    s = page(prs, 22, "Act IV · The ledger", "Act IV  ·  business", "Who pays, and when it adds up",
             "The buyer pays a three percent platform fee on the produce; the delivery fee is shown separately and goes "
             "to the agent; farmers use the basic tools free. Every cost figure here is an assumption, marked as such. "
             "The table shows the consequence: with card fees, a small order loses money, so the pilot must rely on UPI "
             "and encourage larger or pooled baskets.")
    ledger_rows(s, LEFT, 1.85, 5.4, [("Buyer platform fee", "3% of produce"), ("Delivery fee, to the agent",
                                                                               "₹25 + ₹4/km"),
                                     ("Farmer basic tools", "free"), ("Later", "analytics, FPO tie-ups")],
                size=13, value_w=2.0, head="Revenue")
    grid_table(s, LEFT, 4.1, [2.9, 1.25, 1.25], [["Per order  (assumed)", "₹140", "₹500"],
                                                ["Platform fee", "4.20", "15.00"], ["Messaging", "−1.00", "−1.00"],
                                                ["Margin with UPI", "3.20", "14.00"],
                                                ["Margin with card, 2%", "−0.66", "2.72"]], size=12.5, row_h=0.42,
               emphasis_row=4)
    rect(s, 7.45, 1.85, 5.4, 4.85, fill=PANEL, line=RULE)
    rect(s, 7.45, 1.85, 5.4, 0.07, fill=TOMATO)
    label(s, 7.7, 2.1, 5.0, "Pilot  ·  one cluster, Coimbatore", TOMATO, 10)
    entries(s, 7.7, 2.5, 4.95, [("Supply", "20–30 farmers through an FPO or an Uzhavar Sandhai."),
                                ("Demand", "100–200 households in two or three neighbourhoods."),
                                ("First", "a short survey to confirm the need."),
                                ("Then 8–12 weeks", "requests matched, farmer response time, on-time delivery, farmer "
                                                    "price against the mandi."),
                                ("Break-even", "≈1,070 orders of ₹500 a month against an assumed ₹15,000 hosting "
                                               "cost.")], 12.5, gap=8)

    # ---------------------------------------------------------------- 23 unproven
    s = page(prs, 23, "Act IV · The ledger", "Act IV  ·  limits", "What we have not proven",
             "We want to be precise about the limits. The forecasting gain is real but small, because only about two and "
             "a half years of dense data exist and prices are persistent. All marketplace activity so far is demonstration "
             "data and no field survey has been done. The system runs locally but is not publicly deployed. Each line has "
             "a concrete next step.")
    rows = [("Forecasting", "Only ~2.4 years of dense data; 3.2% better than the previous day; no arrivals or weather.",
             "Add arrivals, weather, festivals; more markets; try a TFT; calibrate ranges."),
            ("Demand", "Marketplace numbers come from demo data; no survey yet.", "Survey, then the Coimbatore pilot."),
            ("Deployment", "Runs locally on SQLite; PostgreSQL configured, not yet run; no public URL.",
             "Deploy the included Render blueprint; PostGIS and Redis."),
            ("Integrations", "Payments simulated, SMS logged, Tamil partly translated.",
             "UPI gateway, SMS provider, full translation.")]
    grid_table(s, LEFT, 1.85, [2.0, 5.0, 4.45], [["Area", "Not yet proven", "Next step"]] + [list(r) for r in rows],
               size=12.5, row_h=0.95)

    # ---------------------------------------------------------------- 24 close
    s = prs.slides.add_slide(prs.slide_layouts[6])
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = BG
    y = 0.4
    while y < 7.2:
        hline(s, MARGIN_X + 0.1, 13.333, y, LEDGER, 0.5)
        y += 0.42
    vline(s, MARGIN_X, 0, 7.5, TOMATO, 1.25)
    vline(s, MARGIN_X + 0.06, 0, 7.5, TOMATO, 0.5)
    text(s, 0.18, 0.42, 0.75, 0.5, [{"t": "24", "size": 22, "font": HEAD_LIGHT, "color": TOMATO,
                                     "align": PP_ALIGN.CENTER}])
    label(s, LEFT, 0.9, 8, "Epilogue  ·  live demonstration", ONION, 11)
    text(s, LEFT, 1.25, 7, 1.0, [{"t": "Now, the same order, live", "size": 40, "font": HEAD}])
    steps = [("Priya", "posts 5 kg of tomatoes for tomorrow, before 6 PM"),
             ("Two farmers", "answer; each sees the GRU price reference"),
             ("Priya", "compares the ranked offers and chooses"),
             ("The farmer", "confirms in Tamil; stock is held; the QR appears"),
             ("The agent", "accepts, scans the QR; Priya watches the map"),
             ("The OTP", "closes the order; dashboards and admin update")]
    for i, (who, what) in enumerate(steps):
        y = 2.55 + i * 0.6
        text(s, LEFT, y, 0.5, 0.5, [{"t": f"{i + 1}", "size": 20, "font": HEAD_LIGHT, "color": TOMATO}])
        text(s, LEFT + 0.55, y + 0.04, 7.0, 0.5, [{"t": [(who + "  ", {"font": HEAD_BOLD, "size": 15}),
                                                         (what, {"color": MUTED, "size": 14.5})]}])
    text(s, 8.9, 2.6, 3.9, 3.5, [{"t": "Thank you.", "size": 44, "font": HEAD_LIGHT, "color": PAPER, "after": 8},
                                 {"t": "Questions are welcome.", "size": 18, "color": MUTED, "italic": True,
                                  "after": 24},
                                 {"t": "Demo accounts share the password Demo@1234", "size": 11.5, "font": HEAD,
                                  "color": ONION}])
    s.notes_slide.notes_text_frame.text = (
        "Run the demonstration in two browser windows, one at 127.0.0.1:5173 and one at localhost:5173, so that two roles "
        "can be logged in at the same time. Follow the six steps. If the network fails, run scripts/demo_flow.py, which "
        "performs the same scenario through the API and prints every step with its timing.")

    prs.save(OUT)
    print("saved", OUT, "slides:", len(prs.slides))


if __name__ == "__main__":
    shots = json.loads(Path(sys.argv[1]).read_text())
    sc = prepare_screens(shots)
    ch = make_charts()
    build(sc, ch)
