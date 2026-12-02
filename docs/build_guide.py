"""Plain-language guide: how HarvestCircle works, A to Z.

    python docs/build_guide.py   -> docs/HarvestCircle_How_It_Works_Guide.docx
"""
import json
import re
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
RA, SA = DOCS / "report_assets", DOCS / "slide_assets"
OUT = DOCS / "HarvestCircle_How_It_Works_Guide.docx"
META = json.loads((ROOT / "ml" / "artifacts" / "metadata.json").read_text())
T = META["metrics"]["test"]

GREEN = RGBColor(0x1F, 0x6B, 0x3A)
DARK = RGBColor(0x1A, 0x1A, 0x1A)
GREY = RGBColor(0x5F, 0x66, 0x6D)
GOLD = RGBColor(0xB0, 0x7A, 0x10)
FONT = "Calibri"

doc = Document()


# ------------------------------------------------------------------ helpers
def shade(cell, hex_fill):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_fill)
    tcPr.append(shd)


def borders(table, color="D9D9D9"):
    tbl = table._tbl
    tblPr = tbl.tblPr
    b = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        e = OxmlElement(f"w:{edge}")
        e.set(qn("w:val"), "single")
        e.set(qn("w:sz"), "4")
        e.set(qn("w:color"), color)
        b.append(e)
    tblPr.append(b)


def rich(p, txt, size=11, color=DARK, italic=False):
    """**bold** and `code` inline markup."""
    for part in re.split(r"(\*\*.+?\*\*|`.+?`)", txt):
        if not part:
            continue
        if part.startswith("**"):
            r = p.add_run(part[2:-2])
            r.bold = True
        elif part.startswith("`"):
            r = p.add_run(part[1:-1])
            r.font.name = "Consolas"
            r._element.rPr.rFonts.set(qn("w:eastAsia"), "Consolas")
            r.font.size = Pt(size - 1)
            r.font.color.rgb = GREEN
            continue
        else:
            r = p.add_run(part)
        r.font.size = Pt(size)
        r.font.color.rgb = color
        r.italic = italic


def P(txt, size=11, after=6, italic=False, color=DARK, align=None):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(after)
    p.paragraph_format.line_spacing = 1.12
    if align:
        p.alignment = align
    rich(p, txt, size, color, italic)
    return p


def B(items, style="List Bullet", size=11):
    for it in items:
        p = doc.add_paragraph(style=style)
        p.paragraph_format.space_after = Pt(3)
        p.paragraph_format.line_spacing = 1.1
        rich(p, it, size)


def N(items):
    B(items, "List Number")


def H(txt, level=1):
    h = doc.add_heading(txt, level=level)
    for r in h.runs:
        r.font.name = FONT
        r.font.color.rgb = GREEN if level <= 2 else DARK
    h.paragraph_format.space_before = Pt(14 if level == 1 else 10)
    h.paragraph_format.space_after = Pt(6)
    return h


def box(title, lines, fill="EEF8F0", title_color=GREEN):
    t = doc.add_table(rows=1, cols=1)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    c = t.rows[0].cells[0]
    shade(c, fill)
    p = c.paragraphs[0]
    r = p.add_run(title)
    r.bold = True
    r.font.size = Pt(10.5)
    r.font.color.rgb = title_color
    for ln in lines:
        q = c.add_paragraph()
        q.paragraph_format.space_after = Pt(2)
        rich(q, ln, 10.5)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def simple(txt):
    box("In simple words", [txt], fill="FFF8E6", title_color=GOLD)


def code_where(lines):
    box("Where to find it in the code", lines, fill="F2F2F2", title_color=GREY)


def table(header, rows, widths=None, size=10):
    t = doc.add_table(rows=1, cols=len(header))
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    borders(t)
    for i, h in enumerate(header):
        c = t.rows[0].cells[i]
        c.text = ""
        shade(c, "1F6B3A")
        r = c.paragraphs[0].add_run(h)
        r.bold = True
        r.font.size = Pt(size)
        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ""
            rich(cells[i].paragraphs[0], str(v), size)
    if widths:
        for row in t.rows:
            for i, w in enumerate(widths):
                row.cells[i].width = Inches(w)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def img(path, caption, width=6.0):
    if not Path(path).exists():
        return
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run().add_picture(str(path), width=Inches(width))
    p.paragraph_format.space_after = Pt(0)
    c = doc.add_paragraph()
    c.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = c.add_run(caption)
    r.italic = True
    r.font.size = Pt(9.5)
    r.font.color.rgb = GREY


def pagebreak():
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


# ------------------------------------------------------------------ setup
st = doc.styles["Normal"]
st.font.name = FONT
st.font.size = Pt(11)
st.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
sec = doc.sections[0]
sec.page_width, sec.page_height = Inches(8.27), Inches(11.69)  # A4
sec.left_margin = sec.right_margin = Inches(0.9)
sec.top_margin = sec.bottom_margin = Inches(0.85)
fp = sec.footer.paragraphs[0]
fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
fr = fp.add_run("HarvestCircle — How the app works, A to Z")
fr.font.size = Pt(8.5)
fr.font.color.rgb = GREY

# ------------------------------------------------------------------ cover
for _ in range(5):
    doc.add_paragraph()
P("HarvestCircle", 40, 2, color=GREEN)
P("How the app works, from A to Z", 20, 14, color=DARK)
P("A plain-language guide to the frontend, the backend, the deep learning model, the other technology, "
  "and the business side — written so that anyone in the team can explain any part of the project.",
  12.5, 30, color=GREY)
table(["Part", "What it explains"], [
    ["0", "The app in one page"], ["1", "One order from A to Z — the whole story"],
    ["2", "Frontend — what you see and touch"], ["3", "Backend — the engine behind the screens"],
    ["4", "Deep learning — the price-forecasting model"],
    ["5", "Other technology — database, maps, live updates, security, testing, running and deploying"],
    ["6", "Marketing and business — who it is for and how it makes money"],
    ["7", "Glossary — every technical word in simple terms"], ["8", "Likely viva questions, with answers"]],
    widths=[0.6, 5.6], size=10.5)
P("All numbers in this guide come from the project itself (model metadata, test results, the recorded demo). "
  "People, farms and orders inside the app are demo data; the market prices are real AGMARKNET records.",
  9.5, 0, italic=True, color=GREY)
pagebreak()

# ------------------------------------------------------------------ part 0
H("Part 0 — The app in one page")
P("**HarvestCircle** is a website (it also works on phones) that connects **farmers** directly with **households** "
  "that want to buy fresh produce, plus local **delivery agents** who carry the produce, and an **administrator** "
  "who looks after the whole system.")
P("Its special idea is **“demand first”**. In a normal grocery app you can only buy what the shop has already listed, "
  "at the shop’s price. In HarvestCircle, the buyer can say exactly what they need — for example *“5 kg of "
  "tomatoes, tomorrow, before 6 PM”* — and **nearby farmers reply with their own offers** (how much they have, their "
  "price, when it will be ready). The buyer compares and chooses.")
P("There are **three ways to buy**:")
B(["**Request** — post what you need; farmers send offers; you choose. (The main feature.)",
   "**Direct listing** — buy produce a farmer has already harvested and listed, right away.",
   "**Group buy** — neighbours combine their small needs into one bigger order that is worth a farmer’s trip."])
P("And there is one piece of **artificial intelligence**: a **deep learning model (a GRU)** that has learned from "
  "two and a half years of real government market prices. When a farmer is deciding their price, the app shows "
  "them the latest wholesale price at the nearest market and **a forecast for the next 7 days**. The farmer still "
  "decides the price — the forecast is only advice.")
simple("HarvestCircle is like a notice board where you pin “I need 5 kg tomatoes tomorrow”, nearby farmers "
       "write their offers under it, you pick one, the farmer promises it, and a delivery person brings it — with a "
       "smart helper that tells farmers where market prices are heading.")
table(["Who", "What they do in the app"], [
    ["Consumer (buyer)", "Posts requests, browses listings, joins group buys, compares offers, tracks delivery, "
                         "gives the OTP, rates the farmer, raises complaints."],
    ["Farmer", "Adds harvests, sees nearby demand, sends offers (with the price forecast on screen), confirms orders, "
               "shows the pickup QR code, sees earnings."],
    ["Delivery agent", "Goes online, accepts nearby jobs, navigates, scans the farmer’s QR at pickup, enters the "
                       "buyer’s OTP at delivery, sees earnings."],
    ["Administrator", "Approves new agents, watches all orders, assigns agents manually, handles complaints and "
                      "refunds, deactivates bad accounts, views the model’s results."]], widths=[1.5, 4.9])
img(RA / "architecture.png", "Figure 0.1 — The big picture: browsers (left), the backend (middle), database and "
                             "deep learning module (right).", 6.4)

# ------------------------------------------------------------------ part 1
H("Part 1 — One order from A to Z")
P("The easiest way to understand the whole system is to follow one order. Here is exactly what happens when "
  "Priya (a buyer in R.S. Puram, Coimbatore) wants 5 kg of tomatoes. Each step says **what the person sees** and "
  "**what the system does behind the scenes**.")
steps = [
    ("A. Priya opens the app and logs in.",
     "The browser sends her email and password to the backend. The backend checks the password against a scrambled "
     "(hashed) copy stored in the database, and gives the browser a **login token** (a signed digital pass). Every "
     "later request carries this token, so the backend always knows who is asking and what they are allowed to do."),
    ("B. She fills in “Request produce”: Tomato, 5 kg, tomorrow, before 6 PM, within 25 km.",
     "While she types, the app quietly asks the backend “how many farmers could answer this?” and shows "
     "“4 farmers within 25 km can be asked”. Nothing is saved yet."),
    ("C. She presses “Send request to farmers”.",
     "The backend saves the request and runs the **matching** rules: which farmers are close enough, grow tomatoes or "
     "have them in stock, can be ready in time, and have enough quantity. Each eligible farmer gets a **notification**."),
    ("D. Farmer Lakshmi opens the request.",
     "She sees how far away the buyer is, but **not** Priya’s exact address (privacy). On the same screen the app "
     "shows the latest wholesale tomato price at the nearest market and the **GRU forecast for the next 7 days**."),
    ("E. Lakshmi sends an offer: 3 kg at ₹25/kg, ready tomorrow 10 AM. Another farmer offers 5 kg at ₹28/kg.",
     "Each offer is saved with an expiry time. Priya’s screen updates **instantly** (live connection), without "
     "refreshing."),
    ("F. Priya compares the offers.",
     "The backend gives each offer a **score out of 100** using price, distance, quantity, timing, the farmer’s "
     "reliability and a small boost for small farmers. Priya can see why each offer ranks where it does. "
     "The app never chooses for her."),
    ("G. Priya selects the 5 kg offer.",
     "An order is created but it is **not confirmed yet** — its status is “Awaiting farmer confirmation”. Nothing is "
     "charged."),
    ("H. The farmer confirms.",
     "At this exact moment the backend **reserves 5 kg** from the farmer’s stock using a special safe database "
     "command, so the same tomatoes can never be sold twice. The order becomes “Confirmed”, a **QR code** unique to "
     "this order appears on the farmer’s screen, and a delivery job is created."),
    ("I. Delivery agent Ravi accepts the job.",
     "Agents who are approved, online and within 30 km were notified. Ravi accepts; now he can see both addresses and "
     "phone numbers (only for this job). He taps “Navigate” to open Google Maps or OpenStreetMap."),
    ("J. Ravi shares his location while travelling.",
     "His phone sends its position about every 15 seconds. Priya sees his marker move on her map, with distance and "
     "estimated time. The server **refuses** location updates unless he has an active delivery."),
    ("K. At the farm, Ravi scans the QR code.",
     "The backend checks the code matches this order. The reserved 5 kg becomes **sold**. Status: “Collected”, then "
     "“Out for delivery”."),
    ("L. At Priya’s door, she tells Ravi her 6-digit OTP.",
     "Ravi types it in. If it is correct the order becomes **Delivered**, location sharing **stops**, the payment "
     "status becomes paid (simulated), the farmer’s earnings and Ravi’s earnings update, and the admin dashboard "
     "shows the transaction. Wrong OTPs are counted; after 5 wrong tries the delivery is locked."),
    ("M. Afterwards.",
     "Priya can rate the farmer or raise a complaint. Every status change of the order was written to an **audit "
     "trail**, so the admin can see exactly who did what and when."),
]
for title, body in steps:
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(1)
    rich(p, f"**{title}**", 11)
    P(body, 10.5, 7, color=GREY)
box("What can go wrong — and what the app does", [
    "**No farmer nearby:** it says so and names the nearest farmer and the distance; offers to widen the search or notify later.",
    "**Farmer cannot supply after all:** they press “I can’t supply this”; stock is released and the buyer is told to pick another offer. Nothing is swapped silently.",
    "**Farmer never confirms:** after 2 hours the order is cancelled automatically and any held stock is released.",
    "**Two buyers want the last kilos at the same moment:** only one succeeds; the other is told the stock is gone.",
    "**No agent accepts:** admins are alerted and can assign an agent by hand.",
    "**Offer or request expires:** it is closed automatically and people are notified."], fill="F7F3EF", title_color=DARK)
pagebreak()

# ------------------------------------------------------------------ part 2 frontend
H("Part 2 — Frontend: what you see and touch")
simple("The frontend is the **shop counter**: the screens, buttons, forms and maps. It does not make important "
       "decisions itself — it shows information and passes your requests to the backend (the kitchen), then shows "
       "the answer.")
H("2.1 The tools used", 2)
table(["Tool", "What it is", "Why we used it"], [
    ["React 19", "A library for building screens out of reusable pieces called **components** (a button, a card, a map).",
     "The same piece (e.g. an order card) is written once and used everywhere."],
    ["TypeScript", "JavaScript with **type checking** — it catches mistakes like using a number where text is expected.",
     "Fewer bugs before the app even runs."],
    ["Vite", "The development tool that runs the website on your computer and builds the final files.",
     "Very fast; reloads instantly when code changes."],
    ["Tailwind CSS", "A way of styling (colours, spacing, layout) by adding short class names.",
     "Consistent look; easy mobile-first design."],
    ["Leaflet + OpenStreetMap", "Free interactive maps.", "Maps for location picking, farms, live tracking."],
    ["Recharts", "Chart library.", "Price history and forecast charts, sales charts."],
    ["i18next", "Translation system.", "English and Tamil; adding a language = one new file."],
    ["html5-qrcode", "Reads QR codes with the phone camera.", "Agent scans the farmer’s pickup QR."],
    ["lucide-react", "Icon set.", "Simple, consistent icons."]], widths=[1.35, 2.75, 2.3])
H("2.2 How the screens are organised", 2)
P("When you open the site, the app checks whether you are logged in and what **role** you have, and sends you to "
  "your own area. If a farmer tries to open an admin page, they are sent back to their own dashboard — and even if "
  "they tried to call the admin functions directly, the backend would refuse (see Part 3).")
table(["Role", "Main screens"], [
    ["Consumer", "Home · Browse produce (list and map) · Request produce · My requests · Offer comparison · Group buys · "
                 "Orders · Order tracking · Market prices"],
    ["Farmer", "Dashboard · Demand near me (requests and group demand) · My produce (stock and listings) · Orders "
               "(confirm, QR) · Price & demand insights"],
    ["Delivery agent", "Deliveries (go online, available jobs, current jobs) · Job screen (map, QR, OTP) · Earnings"],
    ["Administrator", "Overview · Users · Agents · Orders · Deliveries · Listings · Complaints · Price model"],
    ["Everyone", "Login / Create account · Notifications · Profile · Help & complaints"]], widths=[1.4, 5.0])
P("On a phone the menu sits at the **bottom** of the screen; on a computer it is a **sidebar** on the left. "
  "This is called a *mobile-first, responsive* design.")
H("2.3 How the frontend talks to the backend", 2)
B(["Every action (log in, post request, confirm order …) becomes an **HTTP request** to an address starting with "
   "`/api/…`, carrying data in **JSON** format (a simple text format for data).",
   "A small helper file (`api.ts`) automatically attaches the **login token** to every request and turns errors into "
   "readable messages, shown **under the exact field** that needs fixing (e.g. “Enter a 10-digit mobile number”).",
   "For instant updates, the browser also keeps a permanent **WebSocket** connection open. The backend uses it to "
   "push new notifications, order status changes and the agent’s location — that is why offers and the moving "
   "delivery marker appear without refreshing.",
   "Order submissions carry a unique **idempotency key**, so a double-tap or a network retry cannot create two orders."])
H("2.4 Location features", 2)
B(["**Use my GPS location** — asks permission first and explains why. If the device’s location is approximate "
   "(laptops often guess by Wi-Fi), it warns you and asks you to adjust.",
   "**Search** a village, area, town or PIN code — the map jumps there.",
   "**Tap or drag the pin** to the exact spot.",
   "After any of these, the app looks up the address for that point and **auto-fills** village, district, state and "
   "PIN code.",
   "The app remembers *how* a location was set (GPS, search or manual)."])
H("2.5 Languages", 2)
P("All the words on buttons, menus and statuses come from translation files (`en.ts`, `ta.ts`). Each user’s "
  "preferred language is saved, so a farmer who chose Tamil always sees Tamil.")
img(SA / "farmer_offer.png", "Figure 2.1 — Farmer’s offer screen: the deep learning price reference appears right "
                             "where the farmer types their price.", 5.6)
img(SA / "tracking.png", "Figure 2.2 — Consumer’s order screen: progress steps, OTP and live map.", 5.6)
code_where(["`frontend/src/pages/` — one folder per role (consumer, farmer, agent, admin, shared)",
            "`frontend/src/components/` — reusable pieces: maps, price chart, offer form, order timeline, UI kit",
            "`frontend/src/lib/api.ts` — talking to the backend · `lib/hooks.ts` — data loading, GPS, WebSocket",
            "`frontend/src/i18n/` — English and Tamil text · `frontend/src/App.tsx` — page routes and role guards"])
pagebreak()

# ------------------------------------------------------------------ part 3 backend
H("Part 3 — Backend: the engine behind the screens")
simple("The backend is the **kitchen and the manager’s office**. It receives every request from the screens, checks "
       "who is asking and whether they are allowed, applies the business rules, reads and writes the database, runs "
       "the price model, and sends back the answer.")
H("3.1 The tools used", 2)
table(["Tool", "What it does"], [
    ["Python", "The programming language of the backend and the deep learning code."],
    ["FastAPI", "The web framework: turns Python functions into web addresses (endpoints) and creates automatic "
                "documentation at `/docs`."],
    ["Uvicorn", "The server program that runs FastAPI and listens on port 8000."],
    ["Pydantic", "Checks incoming data (e.g. quantity must be positive, phone must be a valid Indian number)."],
    ["SQLAlchemy", "Lets Python code work with database tables as Python objects (an **ORM**)."],
    ["Alembic", "Keeps a versioned history of database structure changes (**migrations**)."],
    ["bcrypt", "Scrambles passwords so they are never stored in readable form."],
    ["PyJWT", "Creates and checks the signed **login tokens**."],
    ["qrcode, Pillow", "Generate pickup QR images; check and clean uploaded photos."]], widths=[1.4, 5.0])
H("3.2 How the backend is organised", 2)
table(["Folder / file", "Job"], [
    ["`models/`", "The database tables: users, farms, crops, stock batches, requests, offers, orders, deliveries, "
                  "prices, reviews, complaints, notifications …"],
    ["`schemas.py`", "Rules for incoming data (what fields are required, allowed values)."],
    ["`routers/`", "The endpoints, grouped by topic: auth, listings, requests & offers, groups, orders, delivery, admin, "
                   "prices, notifications, dashboards, location search."],
    ["`services/`", "The business logic: matching, inventory, orders, delivery, groups, notifications, real-time, "
                    "metrics, the background rule engine."],
    ["`serializers.py`", "Decides what information each person is allowed to see in a response (privacy)."],
    ["`security.py`", "Password hashing, login tokens, role checks."],
    ["`ml_service.py`", "Loads the trained model and produces forecasts."],
    ["`main.py`", "Starts everything, connects the routers, error handling, timing of every request."]],
    widths=[1.5, 4.9])
H("3.3 What happens to every request", 2)
N(["The request arrives at an endpoint, e.g. `POST /api/requests`.",
   "**Pydantic** checks the data. Bad data → a clear error (status 422), nothing else happens.",
   "**Security** reads the login token: who is this? Is their role allowed here? If not → 401/403.",
   "The **router** calls the right **service** to apply the rules.",
   "The service reads/writes the **database** inside a transaction (all-or-nothing).",
   "Notifications and live messages are sent **only after** the database change is safely saved.",
   "A response is built by the **serializer**, hiding anything this person should not see.",
   "The time taken is measured and added to the response (`X-Response-Time-ms`)."])
H("3.4 The important services, in simple words", 2)
P("**Matching (finding farmers).** A farmer is *eligible* for a request only if all are true: (1) the farm is within "
  "the buyer’s radius — first a quick rectangle filter in the database, then the exact distance on the globe "
  "(**Haversine formula**); (2) the farmer has that crop in stock or has declared they grow it for that date; (3) "
  "their usual preparation time fits before the deadline; (4) they have enough quantity, unless splitting is allowed.")
P("**Ranking (scoring offers).** Each offer gets six scores between 0 and 1, multiplied by weights and added up:")
table(["Factor", "Weight", "How it is scored"], [
    ["Price", "0.35", "cheapest offer = 1, most expensive = 0"],
    ["Distance", "0.20", "1 − distance ÷ search radius"],
    ["Quantity", "0.15", "how much of the need the offer covers"],
    ["Reliability", "0.15", "past deliveries vs failures and ratings, smoothed so new farmers start at a fair middle value"],
    ["Time", "0.10", "1 if ready 6+ hours before the deadline; less if closer; 0 if late"],
    ["Small farmer", "0.05", "1 if the farm is 2 hectares (4.94 acres) or less"]], widths=[1.2, 0.8, 4.4])
P("**Inventory (no overselling).** Imagine two customers grabbing the last packet at the same moment. The backend "
  "reserves stock with **one single database command** that both *checks* there is enough and *adds* the "
  "reservation at the same time:")
box("The reservation command", ["`UPDATE inventory_batches SET quantity_reserved = quantity_reserved + 5`",
                                "`WHERE id = <batch> AND status = 'active' AND total − reserved − sold >= 5`",
                                "If no row changes, there was not enough stock → the buyer is told immediately. A "
                                "database rule (CHECK constraint) is a second safety net. A test with 8 simultaneous "
                                "buyers proves it works."], fill="F2F2F2", title_color=DARK)
P("**Orders (a state machine).** An order can only move along allowed paths: *awaiting farmer confirmation → "
  "confirmed → agent assigned → collected → out for delivery → delivered*, plus *cancelled*, *farmer declined* and "
  "*disputed*. Any other jump is refused. Every move is saved in the **audit trail**. If a buyer chooses offers from "
  "two farmers, the order is split into two **sub-orders**, each with its own stock, QR, OTP and delivery.")
P("**Delivery.** When an order is confirmed, approved and online agents within 30 km are notified. An agent can hold "
  "at most 3 active jobs. Pickup requires the order’s secret QR code; delivery requires the buyer’s 6-digit OTP "
  "(5 tries). Location is only accepted during an active job.")
P("**Group buying.** Members join with their quantity and a maximum price. When joining closes, the group needs a "
  "minimum number of households and kilos; if not met, it fails and nobody pays. Offers are allocated cheapest-first, "
  "only to members whose maximum price covers the offer. Each household gets its own order.")
P("**The background rule engine (the alarm clock).** Every 60 seconds it expires old offers and listings, cancels "
  "orders the farmer did not confirm within 2 hours (and releases stock), warns buyers whose request has no offers "
  "after 3 hours, closes group deadlines and flags missed delivery windows.")
P("**Fees (simulated payment).** Produce price + delivery fee (₹25 + ₹4 per km, paid to the agent) + platform fee "
  "(3% of produce). Payment moves from *pending* → *held* (when the farmer confirms) → *paid* (on delivery) → "
  "*refunded* if cancelled. No real money moves in this prototype.")
H("3.5 Security and privacy", 2)
B(["Passwords are hashed with **bcrypt**; nobody (not even the admin) can read them.",
   "Every endpoint checks the role **on the server** — hiding a button is not treated as security.",
   "Login attempts are rate-limited (too many tries → wait a minute).",
   "Farmers see only an approximate buyer area; phone numbers are shown only to people in an active order.",
   "Uploaded photos are checked, resized and re-saved, which removes hidden GPS data inside the photo.",
   "In production the server refuses to start without a strong secret key."])
H("3.6 The main endpoints", 2)
table(["Endpoint", "Method", "What it does"], [
    ["/api/auth/register/{role}, /api/auth/login", "POST", "Create account / log in → token"],
    ["/api/requests", "POST", "Post a requirement; returns how many farmers were notified"],
    ["/api/requests/{id}/offers", "GET", "Ranked offers with score breakdown"],
    ["/api/offers", "POST", "Farmer sends or updates an offer"],
    ["/api/requests/{id}/select", "POST", "Buyer chooses offer(s) → order created"],
    ["/api/farmer/orders/{id}/confirm", "POST", "Farmer confirms → stock reserved"],
    ["/api/agent/assignments/{id}/pickup | /deliver", "POST", "QR check | OTP check"],
    ["/api/agent/assignments/{id}/location", "POST", "Agent location update (active job only)"],
    ["/api/prices/forecast, /api/prices/reference", "GET", "Deep learning forecast"],
    ["/api/geo/search, /api/geo/reverse", "GET", "Address search and auto-fill"],
    ["/api/ws, /api/ws/track/{id}", "WebSocket", "Live notifications and tracking"]], widths=[2.8, 0.9, 2.7], size=9.5)
P("There are **99 endpoints** in total, all documented automatically at `http://127.0.0.1:8000/docs` when the app runs.",
  10.5, color=GREY)
code_where(["`backend/app/services/matching.py` — eligibility and ranking · `inventory.py` — reservation",
            "`backend/app/services/orders.py` — status rules, fees, confirm/decline/cancel · `delivery.py` — QR, OTP, tracking",
            "`backend/app/services/sweeper.py` — the 60-second rule engine · `realtime.py` — live updates",
            "`backend/app/routers/` — all endpoints · `backend/app/security.py` — passwords, tokens, roles"])
pagebreak()

# ------------------------------------------------------------------ part 4 DL
H("Part 4 — Deep learning: the price-forecasting model")
simple("We taught a computer to look at the last 4 weeks of tomato, onion and brinjal prices at a market and guess the "
       "next 7 days — and to say not just one number but a **likely low, most likely, and likely high** price.")
H("4.1 The question the model answers", 2)
P("“Given the last 28 days of wholesale prices at this market, what will the price be on each of the next 7 days?” "
  "The answer is shown to farmers as a **reference** while they set their own selling price.")
H("4.2 The data", 2)
B(["**Source:** AGMARKNET (the Government of India’s agricultural market price network), downloaded from "
   "data.gov.in using a free API key, by the script `ml/fetch_agmarknet.py`.",
   "**Scope:** tomato, onion and brinjal; 31 farmer markets (mostly Uzhavar Sandhai) in Coimbatore, Madurai, Salem "
   "and Dindigul districts of Tamil Nadu.",
   "**One row of data looks like:** *Tomato · Vadavalli market · 29 Nov 2026 · min ₹3,500 · max ₹3,500 · modal "
   "₹3,500 per quintal* (1 quintal = 100 kg; the **modal** price is the most common trading price that day).",
   "**Licence:** Government Open Data License – India (free to use with attribution)."])
P("**Cleaning — we inspected the data first and fixed real problems:**")
table(["Problem found", "What we did", "Count"], [
    ["Exact duplicate rows", "Removed", "3,284"],
    ["Old years (before 2024) with very few records", "Excluded", "652 rows"],
    ["Same market & day with several varieties", "Combined into one median price", "296 rows"],
    ["Minimum price higher than maximum", "Swapped", "1"],
    ["Strange spikes (> 2.5× or < 1/2.5 of nearby days)", "Removed", "10"],
    ["Markets with under 400 days of data", "Dropped", "144 series"],
    ["Arrival quantities", "Not present in this dataset — could not be used", "—"]], widths=[2.8, 2.6, 1.0])
P("Result: **78,743 raw rows → 59,644 clean daily prices in 92 series** (one series = one crop at one market), from "
  "June 2024 to November 2026.")
H("4.3 Preparing the data for the model", 2)
B(["**Calendar:** each series is laid out day by day. Missing days (market closed, not reported) are filled with the "
   "last known price for up to 7 days, **and a flag says “this day was not real”**. Longer gaps break the series. "
   "The model is never graded on filled days.",
   "**Window:** each training example is **28 days in → 7 days out**.",
   "**Inputs per day (7 numbers):** the modal, min and max prices (as logarithms, scaled), the “real day?” flag, days "
   "since the last real price, and two numbers encoding the day of the week.",
   "**Scaling:** each market’s prices are scaled using its average and spread **from the training period only** "
   "(so the model gets no hint about the future).",
   "**Predict the change, not the price:** the model predicts how much the price will move from the last known value. "
   "That means “no change” is the easy answer it has to beat."])
H("4.4 The model — what a GRU is", 2)
P("A **GRU (Gated Recurrent Unit)** is a type of neural network made for sequences. It reads the 28 days **one day at a "
  "time**, keeping a small **memory** (32 numbers). At each day, two “gates” decide **how much of the old memory to "
  "keep** and **how much new information to add**. After the last day, the memory summarises the recent trend.")
simple("Think of a farmer listening to the market price on the radio every morning for four weeks. They don’t "
       "remember every number, but they keep a feeling: “prices have been rising slowly, with a dip on Sundays”. "
       "The GRU’s memory is that feeling, in numbers.")
B(["**Embeddings:** each crop and each market gets a small learned “ID card” (4 numbers each). This lets one model "
   "serve all 92 series while still learning that, say, Salem onions behave differently from Madurai tomatoes.",
   "**Output:** a small network turns the memory into **21 numbers = 7 days × 3 answers**: P10 (likely low), P50 (most "
   "likely), P90 (likely high). They are built so that low ≤ likely ≤ high always.",
   "**Size:** 6,589 learnable numbers (parameters) — tiny by deep learning standards, suitable for the amount of data."])
img(RA / "model_architecture.png", "Figure 4.1 — The model: 28 days of inputs + crop/market ID cards → GRU memory → 7 "
                                    "days × 3 quantiles.", 6.3)
P("**How it learns (loss function):** the model is trained with **pinball loss**. For the P90 answer, guessing too "
  "low is punished 9 times more than guessing too high, so it learns to sit above about 90% of real prices; for P10 "
  "the opposite; for P50 both sides equally. This is how one model learns a whole range, not just one number.")
H("4.5 Training — done honestly", 2)
B(["**Split by time, not randomly:** train on Jun 2024 – Dec 2025, **validate** on Jan – May 2026, **test** on Jun – "
   "Nov 2026. Randomly mixing days would let the model peek at the future.",
   "**Four set-ups were compared** and the winner was chosen using the **validation** period only. The test period was "
   "used just once, at the end, to report results.",
   "**Overfitting story:** our first model also used “month of the year”. With only 1.5 years of training data it "
   "simply memorised what happened in particular months, and got worse on new data after one round of training. "
   "Removing those features fixed it.",
   "**Early stopping:** training stops when validation results stop improving for 8 rounds; the best version is kept.",
   "**Hardware:** an ordinary laptop CPU (Intel i5); training took about 2 minutes."])
table(["Set-up", "Month features", "Size", "Validation error", "Test error"], [
    ["A", "yes", "64 units × 2 layers", "346.1", "391.4"], ["B", "no", "64 × 2", "322.5", "381.6"],
    ["**C (chosen)**", "no", "32 × 1", "**313.9**", "**377.6**"], ["D", "yes", "32 × 1", "333.5", "390.0"],
    ["Previous-day price (baseline)", "—", "—", "321.6", "390.1"]], widths=[1.9, 1.1, 1.4, 1.1, 0.9])
H("4.6 Results — and what they mean", 2)
o = T["overall"]
table(["Method", "Average error (MAE, ₹/quintal)", "Percentage error (MAPE)"], [
    ["**GRU (our model)**", f"**{o['gru']['MAE']}**", f"**{o['gru']['MAPE_%']}%**"],
    ["Previous day’s price", f"{o['persist']['MAE']}", f"{o['persist']['MAPE_%']}%"],
    ["Average of last 7 days", f"{o['ma7']['MAE']}", f"{o['ma7']['MAPE_%']}%"],
    ["Average of last 28 days", f"{o['ma28']['MAE']}", f"{o['ma28']['MAPE_%']}%"]], widths=[2.4, 2.2, 1.8])
B([f"The GRU is the most accurate method — **{T['gru_mae_improvement_vs_persistence_%']}% better** than simply using "
   "yesterday’s price, and clearly better than moving averages.",
   "**Honest reading:** for *tomorrow* the GRU and “yesterday’s price” are equally good (vegetable prices change slowly "
   "day to day). The GRU’s advantage appears for **3 to 7 days ahead** — exactly what a farmer planning a harvest needs.",
   f"**The range is trustworthy:** the real price fell inside the P10–P90 range **{T['interval_p10_p90_coverage_%']}%** "
   "of the time (the ideal is 80%).",
   f"**Speed:** one forecast takes about **{META['inference_latency_ms_cpu']} milliseconds** on a laptop — no special "
   "hardware is needed.",
   "**Where it fails:** sudden crashes or spikes (weather, transport problems) that are not visible in past prices. "
   "Example: a brinjal price that dropped from about ₹3,400 to ₹1,400 within days in October 2026."])
img(RA / "error_by_horizon.png", "Figure 4.2 — Error by number of days ahead: equal at day 1; the GRU pulls ahead "
                                  "from day 3.", 5.2)
img(RA / "sample_forecasts.png", "Figure 4.3 — Real prices (black) vs the GRU’s next-day guess (green) and its range "
                                  "on the unseen test months.", 4.6)
H("4.7 How the app uses the model live", 2)
N(["When the backend starts, it loads the saved model file `gru_forecaster.pt` once.",
   "A farmer opens an offer form → the app finds the **nearest market** to the farm that the model knows.",
   "The backend reads that market’s last 28 days of prices from the database and builds the **same inputs** as in "
   "training (shared code, so they can never differ).",
   "If fewer than 14 of those days are real, it answers “forecast not available” with the reason — it never invents a "
   "number.",
   "Otherwise the GRU runs, the answer is converted back to rupees (and ₹/kg for the farmer), saved in a cache, and "
   "shown with the data date and the market’s own test error."])
code_where(["`ml/fetch_agmarknet.py` — downloads the data · `ml/hc_forecast/data.py` — cleaning",
            "`ml/hc_forecast/features.py` — inputs, windows · `ml/hc_forecast/model.py` — the GRU and loss",
            "`ml/train.py` — experiments, evaluation, charts · `ml/artifacts/` — the trained model and its results",
            "`backend/app/ml_service.py` and `routers/prices.py` — using the model in the app"])
pagebreak()

# ------------------------------------------------------------------ part 5 other tech
H("Part 5 — Other technology")
H("5.1 The database", 2)
P("All information (users, farms, stock, requests, offers, orders, deliveries, prices, reviews, notifications) lives "
  "in **26 tables**. On your computer the database is a single file, **SQLite** (`backend/harvestcircle.db`). For a "
  "real launch it is designed to run on **PostgreSQL** (with **PostGIS** for faster map searches) — only one setting "
  "changes. **Alembic migrations** record every change to the table structure so any computer can build the same "
  "database.")
table(["Important tables", "What they hold"], [
    ["users, farmer_profiles, agent_profiles, consumer_addresses", "Accounts, farms, vehicles, delivery addresses"],
    ["crops, inventory_batches, inventory_reservations", "Crops, each harvest batch of stock, and stock held for orders"],
    ["demand_requests, offers, group_purchases, group_participants", "Requests, farmer offers, group buys"],
    ["orders, seller_orders, order_items, order_status_events", "Orders, per-farmer sub-orders, items, audit trail"],
    ["delivery_assignments, agent_locations", "Delivery jobs and location pings"],
    ["price_observations, price_forecasts", "Real AGMARKNET prices and cached forecasts"],
    ["reviews, complaints, notifications, admin_actions", "Ratings, disputes, messages, admin log"]], widths=[3.1, 3.3])
H("5.2 Maps and location", 2)
B(["**OpenStreetMap** provides the free map images (tiles).",
   "**Nominatim** (OpenStreetMap’s search service) turns a typed place into a point, and a point into an address. Our "
   "backend calls it on the user’s behalf (limited to India, 1 request per second, results remembered).",
   "**OSRM** (OpenStreetMap routing) draws the road route on the agent’s and consumer’s maps; if it is unavailable a "
   "straight line is shown.",
   "**Haversine formula** calculates the real distance between two GPS points on the curved Earth."])
H("5.3 Live updates (WebSockets)", 2)
P("A normal web page asks the server for information. A **WebSocket** is a phone line that stays open, so the "
  "**server can call the browser** the moment something happens: a new offer, an order status change, or the agent "
  "moving. Each user has a personal channel; each delivery has a tracking channel that only people in that order can "
  "join.")
H("5.4 Notifications", 2)
P("Every notification is saved in the database and pushed live to the browser (the bell icon and pop-up). Real SMS or "
  "email need a paid provider, so in this prototype SMS messages are **written to the server log** instead — this is "
  "stated honestly and can be switched on later with credentials.")
H("5.5 Payments", 2)
P("Payments are **simulated**: the app tracks the payment status (pending, held, paid, refunded) and amounts, but no "
  "money moves. A real UPI gateway can be connected later.")
H("5.6 Photos", 2)
P("Farmers can add a produce photo. The backend checks it is really an image, limits the size to 5 MB, resizes it and "
  "saves it as a fresh JPEG (which also strips hidden location data). Storage is a local folder now, or an online "
  "storage bucket (S3/R2) in production.")
H("5.7 Testing", 2)
table(["Kind of test", "Tool", "Result"], [
    ["Backend automated tests (102): login and permissions, privacy, stock races, the full order flow, group buys, "
     "delivery edge cases, distances, expiry rules, prices, metrics", "pytest", "102 / 102 pass"],
    ["Frontend automated tests (9): API helper, formatting, time zones", "Vitest", "9 / 9 pass"],
    ["Scripted end-to-end demo through the API", "`scripts/demo_flow.py`", "passes in ~2.5 s"],
    ["Manual end-to-end demo in a real browser", "—", "full order delivered"]], widths=[3.9, 1.3, 1.2])
P("Measured server speed (median): log in 268 ms (mostly password checking — deliberately slow for security), browse "
  "listings 5.8 ms, post a request with matching 14.9 ms, rank offers 6.0 ms, one forecast 1.86 ms.", 10.5)
H("5.8 Running the app", 2)
B(["**Start:** double-click `START_HARVESTCIRCLE.bat`. It opens two windows — the **backend** (port 8000) and the "
   "**website** (port 5173) — and opens the browser at `http://127.0.0.1:5173`.",
   "**Stop:** double-click `STOP_HARVESTCIRCLE.bat`.",
   "**Demo accounts:** buttons on the login page; password `Demo@1234`.",
   "**Two roles at once:** use `127.0.0.1:5173` in one window and `localhost:5173` in another."])
H("5.9 Deployment (putting it online)", 2)
P("The project includes ready-made deployment files: **Docker** files and `docker-compose.yml` (database + backend + "
  "website in containers), `render.yaml` (one-click setup on Render, a hosting service) and `vercel.json` (for hosting "
  "the website on Vercel). Secrets such as the database password and token key are kept in `.env` files, never in "
  "the website code. A public URL has not been created yet because it needs a hosting account.")
pagebreak()

# ------------------------------------------------------------------ part 6 marketing
H("Part 6 — Marketing and business")
simple("Who will use it, why they would choose it over what exists today, how it can earn money, and how we would "
       "launch it carefully in one area first.")
H("6.1 Who it is for, and what each gets", 2)
table(["Customer", "Their problem today", "What HarvestCircle gives them"], [
    ["Small and marginal farmers (about 86% of India’s holdings)", "Sell small lots through middlemen; little price "
     "information; no idea what nearby buyers want", "Real demand from nearby households, their own price, free "
     "listing, and a market price forecast"],
    ["Urban households", "Can only buy what shops stock, at shop prices", "Ask for exactly what they need; compare "
     "transparent farmer offers; delivery fee shown separately"],
    ["Delivery partners (two/three-wheelers)", "Irregular local work", "Paid trips near their area"],
    ["Farmer Producer Organisations (FPOs)", "Need new outlets for members", "A channel to bring many small farmers online"],
    ["Later: small eateries and shops", "Need regular fresh supply", "Recurring requests and group buys"]],
    widths=[1.7, 2.2, 2.5])
H("6.2 What makes it different (positioning)", 2)
table(["Existing option", "How it works", "HarvestCircle’s difference"], [
    ["eNAM", "Online trading between mandis and traders", "Serves households, not just traders"],
    ["Uzhavar Sandhai farmer markets", "Farmers sell directly, in person", "No need to be at a fixed place and time; "
     "pre-order and delivery"],
    ["Grocery / quick-commerce apps", "Fixed catalogue at the platform’s price", "Demand-first; the farmer sets the "
     "price; the buyer compares"],
    ["B2B agri-supply companies", "Supply shops and restaurants", "Starts with households and small farmers"]],
    widths=[1.7, 2.3, 2.4])
P("**Unique selling points:** demand-first requests · group buys with each member’s own price limit · transparent "
  "ranking that favours small farmers slightly · QR and OTP checks for trust · a deep-learning price reference for "
  "farmers · Tamil interface.")
H("6.3 How it makes money", 2)
B(["**Platform fee: 3% of the produce value, paid by the buyer.** (Implemented in the app.)",
   "**Delivery fee: ₹25 + ₹4 per km**, shown separately and passed to the delivery agent.",
   "**Farmers use the basic tools free** — to keep the barrier low.",
   "**Later:** premium analytics for farmers (deeper forecasts, demand trends) and partnership fees with FPOs."])
P("**Simple example (assumptions, not measured):**")
table(["Per order", "₹140 order", "₹500 order"], [
    ["Platform fee (3%)", "₹4.20", "₹15.00"], ["Messaging cost (assumed)", "−₹1.00", "−₹1.00"],
    ["Left over, if paid by UPI (assumed no fee)", "₹3.20", "₹14.00"],
    ["Left over, if paid by card (assumed 2% fee)", "−₹0.66 (a loss)", "₹2.72"]], widths=[3.2, 1.6, 1.6])
P("**Lesson:** small orders only work with UPI and with bigger or pooled baskets (which is why group buying matters). "
  "With an assumed hosting cost of ₹15,000 per month, about **1,070 orders of ₹500 a month** would cover it.", 10.5)
H("6.4 How we would launch (go-to-market)", 2)
N(["**Validate first:** a short survey of farmers and households to confirm the need (this has not been done yet).",
   "**Pilot in one cluster — Coimbatore:** recruit 20–30 farmers through an FPO or an Uzhavar Sandhai, and 100–200 "
   "households in two or three neighbourhoods.",
   "**Reach households** through neighbourhood groups (the group-buy feature is a natural invitation tool).",
   "**Run 8–12 weeks** and measure: % of requests that get an offer, how fast farmers reply, on-time delivery, and the "
   "farmer’s price compared with the mandi price.",
   "**Expand district by district** only where enough orders per area make delivery affordable."])
H("6.5 Risks and how we handle them", 2)
table(["Risk", "Response"], [
    ["Farmers not comfortable with apps", "Tamil interface, simple screens, FPO volunteers to help"],
    ["Not enough buyers or farmers at the start (“cold start”)", "Launch in one dense area; group buys; notify-me "
                                                                  "alerts"],
    ["Delivery too costly for small orders", "Show the fee openly; encourage group and larger baskets"],
    ["Trust between strangers", "QR and OTP checks, ratings, complaints, audit trail, admin dispute handling"],
    ["Forecast misunderstood as a fixed price", "Clear label: wholesale reference only; the farmer always decides"]],
    widths=[2.6, 3.8])
H("6.6 Business Model Canvas (summary)", 2)
table(["Block", "HarvestCircle"], [
    ["Customer segments", "Small/marginal farmers, FPOs, urban households, small eateries"],
    ["Value propositions", "Farmers: real demand, own pricing, price insight. Buyers: fresh, traceable, transparent offers"],
    ["Channels", "Mobile web app, FPO meetings, neighbourhood groups, farmer markets"],
    ["Customer relationships", "Self-service in Tamil/English, ratings, complaint handling, FPO support"],
    ["Revenue streams", "3% buyer fee; later premium analytics and FPO partnerships"],
    ["Key resources", "The platform, the GRU model and price data, farmer network, delivery partners"],
    ["Key activities", "Matching, delivery coordination, forecasting, trust and dispute handling"],
    ["Key partners", "FPOs, Uzhavar Sandhai committees, delivery partners, data.gov.in, UPI provider"],
    ["Cost structure", "Hosting, maintenance, support, messaging, customer acquisition (all assumed)"]],
    widths=[1.8, 4.6])
pagebreak()

# ------------------------------------------------------------------ part 7 glossary
H("Part 7 — Glossary (simple meanings)")
gloss = [
    ("API / endpoint", "A web address the frontend calls to ask the backend to do something, e.g. `/api/requests`."),
    ("Audit trail", "A permanent record of every status change: who, what, when."),
    ("Backend / frontend", "Backend = the server-side engine and rules. Frontend = the screens in the browser."),
    ("Baseline", "A simple method to compare against, e.g. “tomorrow’s price = today’s price”."),
    ("bcrypt / hashing", "Scrambling a password one way so it can be checked but never read back."),
    ("Component", "A reusable piece of the screen in React (a card, a button, a map)."),
    ("Embedding", "A small learned list of numbers that represents an item (a crop or market) for the model."),
    ("Epoch", "One full pass of the model over all the training data."),
    ("Early stopping", "Stopping training when the validation result stops improving, to avoid overfitting."),
    ("GRU", "Gated Recurrent Unit — a neural network that reads sequences step by step with a memory and gates."),
    ("Haversine", "The formula for the distance between two GPS points on the Earth."),
    ("Idempotency key", "A unique ID sent with an order so a repeated submission does not create a duplicate."),
    ("JSON", "A simple text format for sending data, like `{\"crop\": \"Tomato\", \"quantity\": 5}`."),
    ("JWT (token)", "A signed digital pass the browser shows with every request to prove who you are."),
    ("MAE / RMSE / MAPE", "Error measures: average error in ₹; error that punishes big misses more; error in %."),
    ("Migration", "A saved, versioned change to the database structure."),
    ("Modal price", "The most common trading price at a market on a day."),
    ("ORM", "A tool (SQLAlchemy) that lets code use database tables as normal objects."),
    ("OTP", "One-time password — the 6-digit code the buyer gives at delivery."),
    ("Overfitting", "When a model memorises the training data and does worse on new data."),
    ("P10 / P50 / P90 (quantiles)", "Likely low / most likely / likely high values of the forecast."),
    ("Pinball loss", "The training score used to teach a model to predict quantiles."),
    ("Rate limiting", "Blocking too many attempts in a short time (e.g. password guessing)."),
    ("Role-based access", "Each user type can only use the functions meant for it, checked on the server."),
    ("State machine", "A fixed set of statuses and allowed moves between them."),
    ("Transaction", "A group of database changes that either all happen or none happen."),
    ("Validation / test set", "Data kept aside: validation to choose the model, test to report the final result."),
    ("WebSocket", "A connection that stays open so the server can push updates instantly.")]
table(["Term", "Meaning"], [[f"**{a}**", b] for a, b in gloss], widths=[1.9, 4.5], size=9.5)
pagebreak()

# ------------------------------------------------------------------ part 8 viva
H("Part 8 — Likely viva questions, with short answers")
qa = [
    ("What problem does your project solve?",
     "Small farmers and households cannot easily trade directly. Buyers can only pick from fixed catalogues; farmers "
     "don’t see local demand or where prices are heading. HarvestCircle lets buyers post needs that nearby farmers "
     "answer, and gives farmers a price forecast."),
    ("Where exactly is the deep learning?",
     "In price forecasting: a GRU trained on 59,644 real AGMARKNET prices predicts the next 7 days (P10/P50/P90) for "
     "the nearest market. It is shown live on the farmer’s offer and listing forms."),
    ("Why a GRU and not an LSTM or a Transformer?",
     "The data is small (about 2.4 years). A GRU has fewer parameters than an LSTM, so it overfits less; Transformers "
     "need much more data. Our model has only 6,589 parameters."),
    ("Your model is only 3.2% better than yesterday’s price. Why use deep learning at all?",
     "Daily vegetable prices are very persistent, so “yesterday’s price” is a strong baseline. The GRU’s gain grows to "
     "about 3–5% for 3–7 days ahead, which is what farmers plan with, and it gives a calibrated range (78.6% coverage). "
     "Rule-based moving averages were 14–34% worse."),
    ("How did you avoid data leakage?",
     "Chronological split (train → validation → test in time order), scaling fitted on training data only, and the "
     "model chosen using validation only. The test set was used once at the end."),
    ("Why is the matching not done with AI?",
     "Matching must be explainable and fair, and there is no historical data to train on. Rules (distance, stock, time, "
     "quantity) and a transparent weighted score are clearer and auditable."),
    ("How do you stop the same stock being sold twice?",
     "One conditional database update that checks and reserves in a single step, plus a CHECK constraint. Tested with "
     "eight simultaneous buyers."),
    ("How is the delivery verified?",
     "A secret QR code unique to the order at the farm, and the buyer’s 6-digit OTP at the door (5 attempts)."),
    ("Is the user’s location safe?",
     "Location is asked only after explaining why; farmers see only an approximate buyer area; agent tracking is "
     "accepted only during an active delivery and stops automatically; photo location data is removed."),
    ("What if no farmer is nearby?",
     "The app says so honestly, names the nearest farmer and the distance, and offers to widen the search or notify "
     "the buyer later. It never invents availability."),
    ("How does the app make money?",
     "A 3% platform fee paid by the buyer; the delivery fee goes to the agent; farmers use basic tools free. Later: "
     "premium farmer analytics and FPO partnerships."),
    ("What are the limitations?",
     "Limited data history and no arrival/weather inputs for the model; demo data only and no user survey yet; not "
     "publicly deployed; payments and SMS simulated; Tamil partly translated."),
    ("Is it deployed?",
     "It runs locally with a one-click start. Docker and Render configuration files are included for cloud "
     "deployment, which needs a hosting account.")]
for q, a in qa:
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(1)
    rich(p, f"**Q. {q}**", 11)
    P(f"A. {a}", 10.5, 8, color=GREY)

doc.save(OUT)
print("saved", OUT)
