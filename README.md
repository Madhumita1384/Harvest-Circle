# HarvestCircle 🌾

**A Deep Learning-powered, demand-driven marketplace connecting Indian farmers and consumers.**

Buyers post what they need ("5 kg tomatoes, tomorrow before 6 PM"). Nearby farmers who grow it are notified and reply with their *real* quantity, price and timing. The buyer compares transparently ranked offers and chooses. The farmer then confirms, and the stock is reserved atomically. A delivery agent collects the order at the farm with a QR code and hands it over with the buyer's OTP. Farmers also see an **indicative wholesale price reference with a 7-day GRU forecast**, trained on real **AGMARKNET** mandi data. They always set their own prices.

> Academic prototype (3rd-year B.Tech CSE, Deep Learning). All users, farms, listings and orders in the seed are **clearly labelled DEMO**. Market prices are **real** AGMARKNET records (Open Government Data, data.gov.in). Payments are **simulated**; no money moves.

---

## Contents
- [What's implemented](#whats-implemented)
- [Architecture](#architecture)
- [Repository layout](#repository-layout)
- [Quick start (local)](#quick-start-local)
- [Demo accounts & demo script](#demo-accounts--demo-script)
- [Deep learning pipeline](#deep-learning-pipeline)
- [Testing](#testing)
- [Deployment](#deployment)
- [Configuration](#configuration)
- [Limitations (honest)](#limitations-honest)
- [Academic deliverables](#academic-deliverables)

## What's implemented

| Area | Implementation |
|---|---|
| **Roles & auth** | Farmer, Consumer, Delivery Agent, Admin; separate registration flows; bcrypt password hashing; JWT; **server-side role checks** on every endpoint; login rate limiting; new agents need admin approval. |
| **Mechanism A: demand-first** | Requests (crop, variety, qty, unit, budget, date, time window, address, radius, split allowed). Eligibility = crop + radius + declared availability or stock + quantity + deadline. Eligible farmers are notified. Offers (qty, price, harvest date, ready-by time, expiry). Ranked comparison with **visible factor scores**. Single or split selection. **Farmer must confirm before the order is confirmed**, and stock is reserved at that moment. |
| **Mechanism B: direct listings** | Browse/search/map of harvested batches; ordering **atomically reserves** stock (conditional SQL `UPDATE … WHERE available >= qty` plus a DB `CHECK` against overselling); the farmer still confirms; unconfirmed holds expire. |
| **Group purchasing** | Neighbourhood groups: join radius, min households and min quantity, join/offer deadlines. Each member sets their **own max price (consent)**. Coordinator awards offers. **Separate order per household**. Groups that miss the minimums fail with nobody charged. |
| **Matching & ranking** | Rule-based and explainable: price, distance, quantity coverage, time vs deadline, Bayesian reliability, and a small disclosed boost for small/marginal farmers (weights configurable). Never auto-selects. No-match → widen radius / change time / notify-me. |
| **Orders & delivery** | One seller sub-order per farmer (partial fulfilment never mixes farmers' stock). Explicit state machine (`farmer_confirmation_pending → confirmed → agent_assigned → collected → out_for_delivery → delivered`, plus `cancelled`, `farmer_declined`, `disputed`), **every transition audited**. Agents get nearby jobs and can accept, reject or release; admin can assign manually. QR pickup, OTP hand-over with attempt limits, refunds, complaints/disputes. |
| **Location** | GPS with consent explanation **or** manual map pin (stored as `gps`/`manual`). Leaflet + OpenStreetMap. Radius search (bounding box + Haversine; PostGIS-ready). Live agent tracking over WebSocket **only during an active assignment**, stopped automatically at delivery or cancel. OSRM road route with straight-line fallback. Google Maps / OSM navigation links. |
| **Deep learning** | GRU, global multi-series, quantile outputs (P10/P50/P90), trained on **59,644 cleaned real AGMARKNET observations** (92 market series, Tomato/Onion/Brinjal, 4 TN districts). Compared with persistence and moving-average baselines. The checkpoint is served by the API (`/api/prices/*`). |
| **Real-time & notifications** | WebSocket push for notifications, order status and tracking. SMS/email are logged server-side (paid credentials are needed for real sending). |
| **Background rules** | Offer, listing and request expiry; unconfirmed-order cancellation with stock release; unanswered-request alerts; group deadlines; missed-delivery-window alerts. |
| **UI** | React + TypeScript + Tailwind, mobile-first (bottom nav on phones), English + **Tamil** (i18next; add a language with one file), empty, error and loading states throughout. |
| **Admin** | Users (deactivate/flag), agent approvals, orders and transactions with audit trail, manual assignment, listing suspension, complaint resolution with refunds, live outcome metrics, model card. |

## Architecture

```mermaid
flowchart LR
  subgraph Client["React + TS (Vite) · Leaflet/OSM · Recharts · i18n EN/TA"]
    C[Consumer] --- F[Farmer] --- A[Agent] --- AD[Admin]
  end
  Client -- REST /api --> API[FastAPI routers]
  Client <-- WebSocket /api/ws --> HUB[Realtime hub]
  API --> SVC[Services: matching · inventory · orders state machine · delivery · groups · metrics]
  SVC --> DB[(PostgreSQL / SQLite via SQLAlchemy + Alembic)]
  SVC --> HUB
  SWEEP[Sweeper: expiry rules] --> DB
  API --> ML[ml_service → hc_forecast GRU checkpoint]
  ML --> DB
  API --> ST[Photo storage: local / S3-compatible]
  PIPE[ml/fetch_agmarknet.py → train.py] -- data.gov.in --> AG[(AGMARKNET)]
  PIPE --> CKPT[ml/artifacts/gru_forecaster.pt]
  CKPT --> ML
```

More diagrams (sequence, state machine, ER schema) are in [`docs/`](docs).

## Repository layout

```
harvestcircle/
├── backend/                 FastAPI app
│   ├── app/
│   │   ├── models/          SQLAlchemy models (users, catalog/inventory, demand, orders/delivery, misc)
│   │   ├── routers/         auth, profile, listings, requests+offers, groups, orders, delivery, admin, feedback,
│   │   │                    notifications+websockets, dashboards, prices
│   │   ├── services/        matching, inventory (atomic), orders (state machine), delivery, groups, geo,
│   │   │                    realtime, notifications, metrics, sweeper, storage, markets
│   │   ├── ml_service.py    loads the GRU checkpoint, caches forecasts, measures latency
│   │   ├── seed.py          DEMO data + real price history loader
│   │   └── main.py
│   ├── migrations/          Alembic
│   └── tests/               pytest suite (102 tests) + RESULTS.md
├── ml/
│   ├── fetch_agmarknet.py   resumable downloader (data.gov.in API)
│   ├── hc_forecast/         shared feature engineering, GRU model, inference (used by training AND the API)
│   ├── train.py             cleaning → chronological split → experiments → evaluation → artifacts
│   ├── data/raw/            downloaded AGMARKNET CSVs (unmodified)
│   ├── data/processed/      cleaned daily observations
│   ├── artifacts/           gru_forecaster.pt + metadata.json (metrics, splits, hyper-parameters)
│   └── reports/             plots, experiments.csv, error analysis, data report
├── frontend/                React 19 + TS + Tailwind 4 (+ vitest)
├── scripts/demo_flow.py     scripted end-to-end run of the main demo scenario
├── deploy/                  Dockerfiles + nginx
├── docker-compose.yml       Postgres/PostGIS + API + web
├── render.yaml              Render blueprint
└── docs/                    report, diagrams, schema, business model, slides
```

## Quick start (local)

Prerequisites: **Python 3.13+** (tested on 3.15) and **Node 20+** (tested on 22).

```powershell
# 1) Python environment (from the repository root)
python -m venv .venv
.\.venv\Scripts\activate                     # Linux/macOS: source .venv/bin/activate
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -r backend/requirements-dev.txt

# 2) Database + demo data + real price history (SQLite by default)
cd backend
copy .env.example .env                        # then set JWT_SECRET
alembic upgrade head
python -m app.seed                            # use --reset to recreate demo data
uvicorn app.main:app --reload --port 8000     # API docs: http://127.0.0.1:8000/docs

# 3) Frontend (new terminal)
cd frontend
npm install
npm run dev                                   # http://127.0.0.1:5173 (proxies /api to :8000)
```

The trained checkpoint (`ml/artifacts/gru_forecaster.pt`) and the cleaned price data are included, so retraining is optional.

## Demo accounts & demo script

Password for all: **`Demo@1234`**. The login page also has one-click demo buttons.

| Role | Email | Notes |
|---|---|---|
| Consumer | `consumer1@demo.harvestcircle.in` | Priya, R.S. Puram, Coimbatore |
| Farmer | `farmer1@demo.harvestcircle.in` | Murugan, Thondamuthur (small farmer, UI in Tamil) |
| Farmer | `farmer2@demo.harvestcircle.in` | Lakshmi, Madampatti |
| Delivery agent | `agent1@demo.harvestcircle.in` | approved, online |
| Delivery agent (pending) | `agent3@demo.harvestcircle.in` | awaiting admin approval |
| Admin | `admin@demo.harvestcircle.in` | |

**Main demo (§14):** consumer → *Request produce* → Tomato, 5 kg, tomorrow before 6 PM → farmers 1 and 2 each open the request and send an offer (the price-reference panel shows the GRU forecast) → consumer compares and selects → farmer 1 *Orders → Confirm & reserve stock* (QR appears) → agent accepts, *Start sharing location*, scans the QR (or types the code under it) → consumer shares the OTP → agent completes the delivery → farmer dashboard, consumer history and admin overview all update.

Tip: logins are stored per origin, so run two roles side by side using `http://127.0.0.1:5173` and `http://localhost:5173` (or two browser profiles).

**Scripted version** (needs the API running): `python scripts/demo_flow.py`. It runs the same scenario through the API and prints each step with timings.

## Deep learning pipeline

```powershell
copy ml\.env.example ml\.env                 # add your free data.gov.in API key
python ml/fetch_agmarknet.py                 # raw CSVs → ml/data/raw (resumable; public key works but is throttled)
python ml/train.py                           # clean → split → 4 experiments → select on VALIDATION → evaluate → save
cd backend; python -m app.seed               # reload cleaned prices into the app DB
```

- **Data:** AGMARKNET "Variety-wise Daily Market Prices Data of Commodity" (data.gov.in resource `35985678-0d79-46b4-9ed6-6f13308a1d24`). Inspection found 78,743 raw rows, dense daily data only from mid-2024 (older years are sparse and excluded), **no arrival-quantity field**, 3,284 exact duplicate rows, multi-variety same-day rows (median-aggregated) and a few anomalous prices. Short series were dropped. Result: 59,644 cleaned observations in 92 series.
- **Model:** a global GRU with commodity and market embeddings. Input is 28 days of standardised log modal/min/max prices, an observed-day mask, the gap length and day-of-week. Output is the 7-day change, as P10/P50/P90 quantiles (pinball loss, non-crossing). Normalisation is fitted on **training data only**. The split is chronological: train to 2025-12-31, validation Jan–May 2026, test Jun–Nov 2026.
- **Model selection:** chosen by validation MAE among 4 pre-declared configs (`ml/reports/experiments.csv`). Removing month-of-year features fixed overfitting.
- **Test results** (96,454 forecast points, ₹/quintal):

  | Model | MAE | RMSE | MAPE |
  |---|---|---|---|
  | **GRU (P50)** | **377.6** | **588.5** | **10.5 %** |
  | Previous-day price | 390.1 | 622.6 | 10.9 % |
  | 7-day mean | 440.5 | 648.0 | 12.3 % |
  | 28-day mean | 570.3 | 784.6 | 16.0 % |

  That is a 3.2 % MAE improvement over persistence. The gain is ≈0 at 1 day ahead and grows with horizon. P10–P90 coverage is 78.6 % (ideal 80 %). Inference takes ≈2 ms per series on CPU. Exact numbers and per-horizon/per-commodity breakdowns are in `ml/artifacts/metadata.json`; plots are in `ml/reports/`.
- **In the app:** the farmer's listing and offer forms and the Insights page show the nearest market's latest price plus the forecast and its uncertainty band, the data date and the model's test error. It is a *wholesale reference only*: the farmer sets the price, and the forecast is never used to set it.

## Testing

```powershell
cd backend;  python -m pytest -q        # 102 tests: auth/RBAC, privacy, atomic reservation & races, full demand flow,
                                        # groups, delivery edge cases, geo, sweeper/expiry, feedback, prices, metrics
cd frontend; npm test                   # vitest: API client and formatting/timezone helpers
python scripts/demo_flow.py             # end-to-end scenario against a running server
```

Measured median latencies are in `backend/tests/RESULTS.md`; response time is also returned in the `X-Response-Time-ms` header on every response. The full test and evaluation write-up is in `docs/TEST_REPORT.md`.

## Deployment

**Recommended: Render, one service.** The root `Dockerfile` builds the React app and serves it from the FastAPI backend at the same address, so there are no API URLs or CORS settings to configure. `render.yaml` creates that web service plus a free PostgreSQL database. In Render: *New → Blueprint →* pick this repository *→ Apply*. On every start the container runs `alembic upgrade head` and `python -m app.seed` (both safe to repeat). Before release this setup was rehearsed locally against PostgreSQL 17 in production mode: migrations, seeding, the full test suite (102/102) and `scripts/demo_flow.py` all pass.

Free-plan notes: the service sleeps after ~15 minutes idle, so the first visit takes about a minute to wake it; Render's free PostgreSQL expires after 30 days unless upgraded; uploaded photos do not survive restarts (use `STORAGE_BACKEND=s3`).

Other options:

- **Docker Compose (any VM):** `docker compose up --build` gives PostgreSQL/PostGIS, the API and nginx-served frontend at `http://localhost:8080`.
- **Vercel/Netlify (frontend) + Render/Railway/Fly (API):** build the frontend with `VITE_API_URL=https://<api-host>`; `frontend/vercel.json` handles SPA routing.
- On first start the API container runs `alembic upgrade head` and `python -m app.seed`, which is idempotent.
- For production photo storage, set `STORAGE_BACKEND=s3` with an S3/R2 bucket, because container disks are ephemeral.

## Configuration

All secrets and settings are environment variables (`backend/.env.example`, `ml/.env.example`). Nothing secret is in frontend code. In `ENVIRONMENT=production` the API refuses to start without a strong `JWT_SECRET`. Business rules (fees, confirmation windows, offer validity, ranking weights, radii) are configurable.

## Limitations (honest)

- **Forecasting:** only ~2.4 years of dense data exist, so yearly seasonality isn't learned. Daily prices are highly persistent, so the GRU's edge over the previous-day baseline is modest (3.2 % MAE overall, mostly at 3–7 day horizons). Uzhavar Sandhai prices are farmer-market prices fixed daily by officials and may differ from other mandis. Arrival quantities are unavailable in this resource.
- **Prototype infrastructure:** SQLite locally; PostgreSQL/PostGIS is configured via Docker but was **not run in this environment**. Geo queries use bounding box + Haversine (PostGIS `ST_DWithin` is a drop-in upgrade). The rate limiter is in-memory (use Redis when scaling out). WebSocket fan-out is single-process.
- **Integrations:** payments are simulated; SMS/email are logged rather than sent; OSRM's public demo server is used for routing; the map uses OSM tiles (respect the tile usage policy, and use a tile provider for production).
- **i18n:** navigation, statuses, actions, landing and forms are in Tamil; some page body text is still English only.
- **Evidence:** all application metrics shown are computed from database records, which are **demo data** in this prototype. No real-world farmer income or market impact is claimed.

## Academic deliverables

See [`docs/`](docs): project report (`REPORT.md` / `.docx`), architecture and sequence diagrams, ER schema, business model and one-page canvas, presentation (`.pptx`) with speaker notes and live-demo script, and the test report.

---
Market price data © Government of India, AGMARKNET, published on data.gov.in under the Government Open Data License – India (GODL). Map data © OpenStreetMap contributors.
