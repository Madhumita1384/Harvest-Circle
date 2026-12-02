# HarvestCircle – A Deep Learning-Powered, Demand-Driven Marketplace Connecting Indian Farmers and Consumers

**Project report – Deep Learning course project (Industry / Society Innovation track)**

| | |
|---|---|
| Programme | B.Tech Computer Science and Engineering, 3rd year |
| Course | Deep Learning |
| Team members / Register numbers | *[to be filled in]* |
| Faculty guide | *[to be filled in]* |
| Institution | *[to be filled in]* |
| Date | December 2026 |
| Code base | `harvestcircle/` (backend: FastAPI; frontend: React; ml: PyTorch GRU) |

> **Honesty note.** Every number in this report is read from files in the repository (`ml/artifacts/metadata.json`,
> `ml/reports/*`, `backend/tests/RESULTS.md`) or from the recorded end-to-end demonstration. Marketplace users,
> listings and orders are **demo data** (clearly labelled `[DEMO]` in the application). Market price data is **real**
> AGMARKNET data from data.gov.in. No survey, market-size, income-impact or real-world adoption figures are claimed.

---

## Abstract

Small and marginal farmers sell perishable vegetables into a fragmented market in which they rarely know the
exact demand in advance and have limited visibility of prevailing prices. HarvestCircle is a working prototype of a
*demand-first* marketplace: a consumer states what they need, how much, where and by when; only farmers who are
nearby and actually able to supply are notified; they respond with their own price and quantity; the consumer
compares offers using a transparent ranking; the selected farmer explicitly confirms and stock is reserved
atomically; and a delivery agent completes the order with QR-verified pickup, live tracking and OTP-verified
hand-over. Direct listings and neighbourhood group purchases complement the request flow.

The deep-learning component is a global, multi-series GRU (gated recurrent unit) network that produces 1–7 day
quantile forecasts (P10/P50/P90) of wholesale modal prices for tomato, onion and brinjal across 31 markets in four
Tamil Nadu districts, trained on 59,644 cleaned daily observations from AGMARKNET. Using a strict chronological
split and model selection on the validation period only, the selected model (6,589 parameters) achieves a test MAE
of ₹377.6/quintal (MAPE 10.49 %) versus ₹390.1 for the previous-day price (persistence), ₹440.5 for a 7-day mean and
₹570.3 for a 28-day mean – a modest 3.2 % improvement over persistence overall that is essentially zero at a 1-day
horizon and grows to about 4.3 % at 6–7 days. The P10–P90 interval covers 78.6 % of test outcomes (nominal 80 %).
Inference takes 1.86 ms on a CPU. The forecast is shown to farmers only as an indicative reference next to their own
price, never as a price set by the platform. The backend passes 102 automated tests, and a complete order lifecycle
was demonstrated end-to-end in the browser.

---

## 1. Introduction and problem statement

### 1.1 Context

Indian agriculture is dominated by small operational holdings. According to the **Agriculture Census 2015-16**
(Ministry of Agriculture & Farmers Welfare), small and marginal holdings (below 2 hectares) make up roughly
**86 % of all operational holdings**. Such farmers typically have small, irregular surpluses of perishable produce,
little storage, and limited bargaining power. Vegetables such as tomato, onion and brinjal are especially exposed:
they must be sold within days of harvest, and their prices move sharply from day to day.

### 1.2 Problems addressed

1. **Fragmented, invisible demand.** Individual households and small shops buy in kilogram quantities, but this
   demand is not visible to the farmer before harvest or before travelling to a market. Farmers therefore produce and
   transport first and look for buyers afterwards.
2. **Price information gap.** Official daily wholesale prices exist (AGMARKNET), but they are published in
   ₹/quintal per market and are not presented to an individual farmer in a form that helps decide a fair asking
   price for tomorrow's sale.
3. **Trust and fulfilment risk.** Direct farmer–consumer selling needs reliable stock commitments (no overselling),
   verifiable hand-over, and fair, explainable comparison between sellers – otherwise either side bears the risk.
4. **Inclusion.** Interfaces must work in the local language (Tamil in our pilot region) and on devices where GPS,
   camera or SMS may not be available.

### 1.3 Objectives

* Build a demand-first marketplace in which **consumers express needs and farmers decide whether and at what price
  to supply** – the platform never sets the farmer's price.
* Provide farmers with a **deep-learning price reference** (multi-day, with uncertainty) trained on real public data,
  evaluated honestly against simple baselines.
* Guarantee **operational correctness**: no oversell, explicit farmer confirmation, audited order state machine,
  QR/OTP-verified delivery, privacy-preserving data exposure.
* Deliver a working, tested prototype with role-specific dashboards for consumers, farmers, delivery agents and
  administrators, in English and Tamil.

### 1.4 Scope

The pilot scope is the Coimbatore region (demo marketplace data) with price modelling over Coimbatore, Madurai,
Salem and Dindigul districts of Tamil Nadu for three commodities (Tomato, Onion, Brinjal). Payments are simulated;
SMS is written to a notification outbox (log) because live SMS requires paid provider credentials.

---

## 2. Research background and related work

### 2.1 Public market-information and trading infrastructure

* **AGMARKNET** – the national agricultural marketing information network maintained by the Directorate of
  Marketing & Inspection (DMI), Ministry of Agriculture & Farmers Welfare. It publishes daily arrivals and prices
  reported by regulated markets. Our training data comes from the Open Government Data (OGD) platform resource
  *"Variety-wise Daily Market Prices Data of Commodity"* (data.gov.in, resource id
  `35985678-0d79-46b4-9ed6-6f13308a1d24`).
* **eNAM (National Agriculture Market)** – an online trading portal launched by the Government of India in 2016 that
  links regulated APMC mandis to enable electronic, inter-market wholesale trading. eNAM is oriented to wholesale lots
  traded through mandis and licensed traders, not to small household-level demand.
* **Uzhavar Sandhai (farmers' markets), Tamil Nadu** – state-run markets (introduced by the Tamil Nadu government
  around 1999–2000; *date to be verified*) where registered farmers sell directly to consumers without
  intermediaries, with a daily price fixed by market officials. Most of the dense, recent records in our dataset
  come from Uzhavar Sandhai markets (e.g. Vadavalli, R.S. Puram, Singanallur in Coimbatore), which makes them a
  natural price reference for a direct farmer-to-consumer platform.
* **Farmer Producer Organisations (FPOs)** – collectives that aggregate members' produce and inputs. Government
  schemes promote FPO formation; FPOs are potential institutional partners for a platform like ours (aggregation,
  quality checks, onboarding).

### 2.2 Existing digital commerce models

Consumer grocery apps (large e-grocers and "quick-commerce" services) are **supply-first**: they buy or aggregate
stock, hold inventory in warehouses or dark stores, set retail prices and then sell. B2B agri-supply-chain platforms
buy from farmers or aggregators for retailers and restaurants. Both models create value through logistics scale,
but the farmer is usually a price-taker at the start of a long chain.

HarvestCircle is **demand-first and seller-priced**: a consumer request is broadcast only to eligible nearby
farmers; farmers decide whether to respond and at what price; the platform holds no inventory. Mechanism B
(direct listings) and group purchasing exist for when supply leads. This positioning is closest in spirit to the
Uzhavar Sandhai idea (farmer sells directly, price transparency) but moves discovery and logistics online.

### 2.3 Deep learning for agricultural price forecasting

Agricultural commodity price forecasting has traditionally used statistical models (ARIMA-family, exponential
smoothing). Recurrent neural networks – in particular the **Long Short-Term Memory** network
(Hochreiter & Schmidhuber, 1997) and the simpler **Gated Recurrent Unit** (Cho et al., 2014) – are widely applied to
price time series because they learn non-linear dependence on recent history and can share parameters across many
related series (a *global* model, as popularised for probabilistic forecasting by DeepAR, Salinas et al., 2020).
**Quantile regression** with the pinball loss (Koenker & Bassett, 1978) gives prediction intervals without assuming
a distribution. A recurring lesson in the forecasting literature (e.g. Hyndman & Koehler, 2006 on accuracy measures)
is that models must be compared against naive baselines – for highly persistent daily prices, "tomorrow = today"
is hard to beat. We therefore report every metric against persistence and moving-average baselines.

**Why a GRU here?** The data set is small (≈2.4 years of dense data) and many series are short; a GRU has fewer
parameters than an LSTM of the same width and trained stably in our experiments. A Transformer was not attempted
because the data volume does not justify it.

---

## 3. Market analysis (qualitative)

No market-size or adoption numbers are claimed; this section describes stakeholders and positioning.

### 3.1 Stakeholders and needs

| Stakeholder | Need | What HarvestCircle offers |
|---|---|---|
| Small / marginal farmer | Know demand before harvest/transport; set a fair price; get paid for what is actually delivered | Requests from nearby buyers, own-price offers, price reference with uncertainty band, small-farmer boost in ranking, Tamil UI |
| Urban/peri-urban household | Fresh produce, known origin, predictable delivery time | Requests with delivery window, transparent offer comparison, live tracking, OTP hand-over |
| Neighbourhood groups / small shops | Better price for larger combined quantity | Group purchase with each household's own maximum price (consent) |
| Delivery agent (gig / local) | Nearby jobs, clear fee, no off-duty surveillance | Jobs within 30 km, fee shown up-front (₹25 + ₹4/km as configured), tracking only during an active job |
| FPOs / Uzhavar Sandhai ecosystem | Market access for members, price transparency | Institutional onboarding and aggregation (future), same public price reference |
| Administrator / operator | Safety, dispute handling, oversight | Agent approval, manual assignment, complaints/refunds, audit trail, KPIs |

### 3.2 Competitive landscape and positioning

| Model | Who sets price | Inventory | Farmer visibility of demand | HarvestCircle difference |
|---|---|---|---|---|
| E-grocery / quick-commerce apps | Platform (retail) | Platform-held | None | No inventory; farmer sets price; consumer sees farmer and distance |
| B2B agri supply-chain platforms | Platform/buyer | Aggregated | Indirect (orders from platform) | Consumer-level demand reaches the farmer directly |
| eNAM / APMC mandis | Auction | Market yard | Wholesale only | Household-scale demand, delivery to door |
| Uzhavar Sandhai | Officials (daily) | Farmer brings stock | Footfall on the day | Demand known in advance; uses Uzhavar Sandhai price as reference |
| Classifieds / social-media groups | Seller | Seller | Ad-hoc | Reservation guarantees, verified hand-over, ranking, disputes |

**Positioning statement.** *For small vegetable farmers and nearby households who want to trade directly,
HarvestCircle is a demand-first marketplace that lets farmers see real requests before they harvest and price
their produce with an AI price reference – unlike grocery apps, it holds no stock and never sets the farmer's price.*

---

## 4. System architecture

The detailed architecture (component diagram, sequence diagram of the demonstrated order and the order state
machine) is in [`architecture.md`](architecture.md). Figure 1 is a static rendering.

![Figure 1 – HarvestCircle system architecture](architecture.png)

*Figure 1 – System architecture.*

**Frontend.** React 19 + TypeScript, Tailwind CSS 4, Leaflet with OpenStreetMap tiles, Recharts for price charts,
i18next for English/Tamil, `html5-qrcode` for camera QR scanning. Role-specific route trees: `/consumer`, `/farmer`,
`/agent`, `/admin`. The Vite dev server proxies `/api`, `/api/ws` (WebSockets) and `/uploads` to the API.

**Backend.** FastAPI with 12 routers (`auth`, `profile`, `listings`, `requests`, `groups`, `orders`, `delivery`,
`admin`, `feedback`, `notifications`, `dashboards`, `prices`) mounted under `/api`. Business logic is in services:
`matching` (eligibility + ranking), `inventory` (atomic reservation), `orders` (state machine, fees, audit),
`delivery` (assignment, QR, OTP, tracking), `sweeper` (time rules), `notifications`, `realtime` (WebSocket hub),
`storage` (image sanitising; local or S3) and `metrics` (KPIs computed from records). A timing middleware adds an
`X-Response-Time-ms` header to every response.

**Data.** SQLAlchemy 2 models with Alembic migrations; SQLite (WAL mode) for the prototype and PostgreSQL/PostGIS in
the Docker/Render deployment configuration.

**ML module.** `ml/hc_forecast` contains data cleaning, feature construction, the network and the inference class;
it is imported both by `ml/train.py` and by `backend/app/ml_service.py`, so training and serving use identical
feature code. The checkpoint (`gru_forecaster.pt`, 43.9 KB) stores weights, vocabularies and per-series
normalisation statistics. Forecasts are cached in the `price_forecasts` table keyed by series, last data date and
model version.

**Real-time.** A WebSocket hub exposes `user:<id>` channels (notifications, order status) and `track:<suborder>`
channels (live agent location). Messages are queued on the database session and published **only after the
transaction commits**, so clients never see an event for a change that was rolled back.

---

## 5. Database design

The schema has 26 tables; the full ER diagram and constraint list are in
[`database_schema.md`](database_schema.md). Key design decisions:

* **Split orders per farmer.** An `orders` row (consumer-facing) contains one `seller_orders` row per farmer, each
  with its own status, money, QR token, OTP and delivery assignment. Partial fulfilment by two farmers therefore
  never mixes their stock, earnings or history.
* **Inventory as batches.** `inventory_batches` track `quantity_total`, `quantity_reserved` and `quantity_sold`.
  `inventory_reservations` move `held → committed` (at QR-verified pickup) or `held → released` (decline, cancel,
  timeout).
* **Database-enforced invariants.** `CHECK (quantity_reserved + quantity_sold <= quantity_total)` (no oversell),
  positive quantities/prices, `CHECK (request_id IS NOT NULL OR group_id IS NOT NULL)` on offers, rating range 1–5.
* **Idempotency.** `UNIQUE (consumer_id, idempotency_key)` on orders; the frontend generates a UUID per submission.
* **Audit.** `order_status_events` is append-only (from, to, actor, role, note); `admin_actions` logs admin actions.
* **Real price data alongside demo data.** `price_observations` (unique per commodity/market/date) holds the cleaned
  AGMARKNET series; all demo entities carry an `is_demo` flag.

---

## 6. Dataset

### 6.1 Source and acquisition

* **Source:** AGMARKNET via the OGD platform, resource *"Variety-wise Daily Market Prices Data of Commodity"*
  (`35985678-0d79-46b4-9ed6-6f13308a1d24`).
* **Scope:** Tomato, Onion and Brinjal in Coimbatore, Madurai, Salem and Dindigul districts, Tamil Nadu (12
  commodity × district downloads).
* **Acquisition:** `ml/fetch_agmarknet.py` pages through the API with pacing and exponential back-off on HTTP
  429/5xx, checkpoints each page to a `.partial.jsonl` file so downloads can resume, and writes raw records
  unchanged to `ml/data/raw/<commodity>_<district>.csv`. (The public sample key returns 10 records per call; a
  personal key allows 1,000.)
* **Fields:** State, District, Market, Commodity, Variety, Grade, Arrival_Date (dd/mm/yyyy), Min_Price, Max_Price,
  Modal_Price (₹/quintal), Commodity_Code.

### 6.2 Inspection findings

* **78,743 raw rows** were downloaded.
* **No arrivals (quantity) field** exists in this resource, so arrival volumes could not be used as a feature.
* Dense daily data exists only from **mid-2024**, mainly from Uzhavar Sandhai markets; older records (2005–2018)
  are a few hundred scattered points and were excluded.
* Exact duplicate rows and multiple rows per market-day (different varieties/grades) occur.
* A few implausible values exist – e.g. Palladam brinjal at ₹30–45/quintal in July 2024, or isolated spikes such as
  Anaiyur brinjal at ₹7,000 on 2025-03-12 relative to its neighbouring days.

### 6.3 Cleaning (real counts from `ml/reports/data_report.json`)

| Step | Rule | Rows / series affected |
|---|---|---|
| Raw input | – | 78,743 rows |
| Unparseable dates | `Arrival_Date` not dd/mm/yyyy | 0 |
| Exact duplicates | identical rows dropped | 3,284 removed |
| Before 2024-01-01 | sparse historical records excluded | 652 removed |
| Min > Max | values swapped | 1 row |
| Modal outside [min, max] | clipped to range | 0 rows |
| Same-day multi-variety rows | collapsed to one row per (commodity, market, date) using medians | 296 rows involved |
| Anomalies | modal > 2.5× or < 1/2.5× of centred 15-day rolling median → treated as missing | 10 removed |
| Short series | fewer than 400 observations | 144 series dropped |
| **Clean output** | `ml/data/processed/prices_clean.csv` | **59,644 rows, 92 series, 31 markets, 2024-06-18 → 2026-11-30** |

No values were invented: anomalies become missing days, which are masked out of both the loss and the metrics.

---

## 7. Model development

### 7.1 Problem formulation

For each series (commodity × market) and forecast origin *t*, predict the modal price on days *t+1 … t+7* as three
quantiles (P10, P50, P90), from the previous **28 days**.

### 7.2 Features (per day, `ml/hc_forecast/features.py`)

| # | Feature | Notes |
|---|---|---|
| 0–2 | standardised log modal, min, max price | `(log p − μ_s) / σ_s`, with μ_s, σ_s from the **training period of that series only** |
| 3 | observed-day mask | 1 if a real observation exists, 0 if forward-filled |
| 4 | days since last real observation / 7 | gaps longer than 7 days are not filled and break the window |
| 5–6 | day-of-week sin/cos | weekly pattern |
| (7–8) | month-of-year sin/cos | **only in experiments A and D; removed in the selected model** |
| – | commodity embedding (dim 4), market embedding (dim 4) | concatenated to every time step |

**Target:** the *change* in standardised log modal price relative to the last input day,
`z(t+h) − z(t)`. Predicting the change makes "no change" (persistence) the natural zero point the network must
improve on. Days without a real observation are masked out of the loss.

### 7.3 Windowing and chronological split

A window is used only if all 28 input days are valid, at least 14 are real observations and the last input day is a
real observation. Splits are strictly chronological:

| Split | Period | Windows | Evaluated (window, horizon) points |
|---|---|---|---|
| Train | 2024-06-18 – 2025-12-31 | 34,371 | – |
| Validation | 2026-01-01 – 2026-05-31 | 4,756 | 31,625 |
| Test | 2026-06-01 – 2026-11-30 | 14,732 | 96,454 |

Forecast origins in train and validation are cut 6 days before the split end so that no target falls into a later
split. Normalisation statistics come from training data only, and series need ≥ 120 training observations.

### 7.4 Architecture (`ml/hc_forecast/model.py`)

```
input  [B, 28, 7] ⊕ commodity-emb(4) ⊕ market-emb(4)   →  [B, 28, 15]
GRU    1 layer, hidden 32                              →  last hidden state [B, 32]
Head   Linear(32,32) – ReLU – Dropout(0.3) – Linear(32, 7×3)
Output non-crossing quantiles:  P50 = q_mid,
       P10 = P50 − softplus(q_lo),  P90 = P50 + softplus(q_hi)
```

The selected network has **6,589 trainable parameters**. The softplus construction guarantees
P10 ≤ P50 ≤ P90 for every output, so the interval shown to farmers can never be inverted.

### 7.5 Loss and training

* **Pinball (quantile) loss** averaged over quantiles {0.1, 0.5, 0.9} and over observed target days only.
* Adam (lr 5×10⁻⁴, weight decay 10⁻⁴), batch 256, gradient clipping at 1.0, `ReduceLROnPlateau` (factor 0.5,
  patience 3), early stopping with patience 8, seed 42.
* The selected run trained for 21 epochs in 123.3 s on a CPU; the best validation pinball loss (0.09343) was reached
  at epoch 13, after which validation loss stopped improving and the learning rate was halved twice
  (0.0005 → 0.00025 → 0.000125).

![Figure 2 – Training and validation pinball loss](../ml/reports/training_curves.png)

*Figure 2 – Training curves of the selected model (`ml/reports/training_history.csv`).*

### 7.6 Baselines

* **Persistence** – last observed price for all horizons.
* **MA-7** – mean of the last 7 days' observed prices.
* **MA-28** – mean of the last 28 days' observed prices.

### 7.7 Experiments and model selection

A small grid of four configurations was declared in advance (`ml/train.py`). **The model was chosen by the lowest
validation P50 MAE only**; test metrics were logged for transparency but not used for selection.

| Config | Month feat. | Hidden / layers | Dropout | LR / WD | Epochs | Val pinball | **Val MAE** | Val MAE persist. | Test MAE | Test cov. % |
|---|---|---|---|---|---|---|---|---|---|---|
| A_h64_month | yes | 64 / 2 | 0.2 | 1e-3 / 1e-5 | 9 | 0.1061 | 346.1 | 321.6 | 391.4 | 74.7 |
| B_h64_nomonth | no | 64 / 2 | 0.2 | 1e-3 / 1e-5 | 14 | 0.09338 | 322.5 | 321.6 | 381.6 | 76.9 |
| **C_h32_nomonth_reg** | no | 32 / 1 | 0.3 | 5e-4 / 1e-4 | 21 | 0.09343 | **313.9** | 321.6 | 377.6 | 78.6 |
| D_h32_month_reg | yes | 32 / 1 | 0.3 | 5e-4 / 1e-4 | 10 | 0.1037 | 333.5 | 321.6 | 390.0 | 79.5 |

(MAE in ₹/quintal; source `ml/reports/experiments.csv`.)

**Findings.** The month-of-year features *hurt*: both configurations with them (A, D) had a higher validation
pinball loss and a validation MAE worse than persistence (346.1 and 333.5 vs 321.6), and they stopped early
(9–10 epochs). With only about 1.5 years in the training period each calendar month is seen once or twice, so the
network memorises month-specific levels that do not generalise – a classic overfitting symptom. Removing month
features and using a smaller, more regularised network (C) gave the best validation MAE and was selected.
Configuration B has a marginally lower validation pinball loss (0.09338 vs 0.09343) but a worse validation MAE;
the selection rule (P50 MAE, the quantity shown to users) was fixed before the runs.

---

## 8. Evaluation

All metrics below are on the **held-out test period (2026-06-01 – 2026-11-30)**, computed in ₹/quintal on days with
a real observation only (96,454 points). Divide by 100 for ₹/kg (e.g. MAE 377.6 ₹/quintal ≈ ₹3.78/kg).

### 8.1 Overall test metrics

| Model | MAE | RMSE | MAPE % | sMAPE % |
|---|---|---|---|---|
| **GRU (P50)** | **377.6** | **588.5** | **10.49** | **10.37** |
| Persistence (previous price) | 390.1 | 622.6 | 10.87 | 10.68 |
| MA-7 | 440.5 | 648.0 | 12.33 | 12.09 |
| MA-28 | 570.3 | 784.6 | 15.96 | 15.61 |

The GRU improves MAE by **3.19 % over persistence** (RMSE by 5.5 %), by 14.3 % over MA-7 and by 33.8 % over MA-28.
On the validation period the improvement over persistence was 2.39 % (MAE 313.9 vs 321.6).

### 8.2 Error by horizon

| Horizon (days) | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|---|
| GRU MAE | 230.3 | 313.9 | 364.4 | 397.9 | 427.8 | 450.5 | 465.4 |
| Persistence MAE | 230.2 | 317.5 | 375.0 | 412.6 | 446.8 | 469.7 | 486.3 |
| MA-7 MAE | 336.5 | 378.1 | 414.7 | 447.6 | 478.2 | 504.8 | 529.5 |
| GRU gain vs persistence | ≈0 % | 1.1 % | 2.8 % | 3.6 % | 4.3 % | 4.1 % | 4.3 % |
| GRU MAPE % | 6.30 | 8.65 | 10.07 | 11.08 | 11.89 | 12.60 | 13.01 |

![Figure 3 – Test MAE by horizon](../ml/reports/error_by_horizon.png)

*Figure 3 – Test MAE by forecast horizon, GRU vs baselines.*

At one day ahead the GRU is **indistinguishable from persistence** (230.3 vs 230.2): Uzhavar Sandhai prices are
fixed daily by officials and change in steps, so the best one-day forecast is usually "no change", and the network
has learned exactly that (the "accurate examples" in the error analysis are all 1-day forecasts equal to the last
price). The value of the model appears at longer horizons, where it learns partial mean reversion and weekly
effects, and is consistently 4 % better than persistence at 5–7 days.

### 8.3 Error by commodity

| Commodity | GRU MAE | Persist. MAE | GRU MAPE % | Persist. MAPE % | MA-7 MAPE % |
|---|---|---|---|---|---|
| Brinjal | 485.0 | 499.6 | 11.04 | 11.44 | 12.23 |
| Onion | 252.6 | 252.4 | 5.35 | 5.35 | 6.30 |
| Tomato | 388.0 | 409.5 | 14.45 | 15.14 | 17.67 |

![Figure 4 – Test MAPE by commodity](../ml/reports/mape_by_commodity.png)

*Figure 4 – Test MAPE by commodity.*

Onion (storable, less volatile) is easiest and the GRU merely matches persistence. Tomato is the most volatile
(highest MAPE) and is where the GRU helps most (≈5.3 % lower MAE than persistence).

### 8.4 Uncertainty and direction

* **Interval coverage:** 78.6 % of test outcomes fell inside the P10–P90 interval (nominal 80 %); validation 79.3 %.
  The intervals are therefore close to calibrated, slightly narrow. Mean interval width ₹1,243/quintal.
* **Direction accuracy:** on test days where the price moved by more than 2 % from the last observation, the GRU
  predicted the correct direction in **58.8 %** of cases (validation 62.4 %) – better than a coin flip but far from
  reliable, which is why the UI presents a range rather than a "price will rise" signal.

![Figure 5 – Distribution of test errors](../ml/reports/error_distribution.png)

*Figure 5 – Distribution of GRU P50 percentage errors on the test set (clipped to ±80 %).*

![Figure 6 – Sample one-day-ahead forecasts with P10–P90 band](../ml/reports/sample_forecasts.png)

*Figure 6 – One-day-ahead forecasts with P10–P90 band for three test series.*

### 8.5 Error analysis (`ml/reports/error_analysis.json`)

* **Best series (1-day MAE, ₹/quintal):** Onion at Athur (Uzhavar Sandhai) 42.5, R.S. Puram 56.9, Hasthampatti
  57.1, Ammapet 64.7, Kurichi 73.4 – all onion, all stable farmer-market series.
* **Worst series:** Brinjal at Dindigul (Uzhavar Sandhai) 944.9, Onion at Melur 566.7, Brinjal at Vedasanthur 515.9,
  Anna Nagar 514.4, Anaiyur 478.1.
* **Largest errors are sudden price crashes**, which no model using price history alone can foresee. Examples:
  Brinjal at Anna Nagar, origin 2026-10-10, h = 6: actual ₹1,400, GRU ₹3,544, persistence ₹3,375 (APE 153 %);
  Tomato at Vedasanthur, origin 2026-06-24, h = 3: actual ₹1,750, GRU ₹4,205, persistence ₹4,250. In every one of
  the ten largest errors persistence was wrong by a similar amount – these are supply shocks, not model bugs.
* **Accurate examples** are 1-day forecasts on stable days where the price did not change (APE 0 %), confirming
  that the model correctly defaults to persistence when there is no signal.

### 8.6 Latency

* Model forward pass, batch of one, CPU: **1.86 ms** (mean of 200 runs after warm-up, `metadata.json`).
* Each API forecast also records its measured latency in `price_forecasts.latency_ms`, and repeated requests are
  served from the cache until new data arrives.

### 8.7 Honest assessment

The deep-learning model is **useful but modest**. It never does worse than the best naive baseline overall, gives
calibrated-looking intervals and improves multi-day forecasts by about 4 %, which matters for a farmer deciding a
price for produce that will be harvested or delivered in several days. It does **not** materially beat "tomorrow =
today" for the next day, and it cannot anticipate shocks. The application therefore labels the forecast as an
*indicative wholesale reference*, shows the range, the data date and the model's own test error for that series,
and leaves the price decision to the farmer.

---

## 9. Implementation

### 9.1 Mechanism A – demand-first requests

A consumer creates a request (crop, optional variety, quantity, budget, required date and delivery window, delivery
or self-pickup, whether partial fulfilment is allowed, search radius, address via saved address / GPS / map pin).
`matching.eligible_farmers` selects farmers who are (i) active, (ii) inside the radius (bounding-box SQL pre-filter
+ exact Haversine), (iii) either hold unexpired harvested stock of the crop **or** declared the crop as available on
the required date with enough lead time, and (iv) can cover the quantity or partial is allowed. Only these
farmers are notified. If none are eligible the consumer is told immediately and can widen the radius or ask to be
notified when supply appears; if no offer arrives within 3 hours the sweeper sends one alert with options.

### 9.2 Mechanism B – direct listings

Farmers can list an inventory batch (photo, price, quantity, minimum order quantity, validity, farm pickup or
platform delivery). Consumers browse by distance/price; placing an order reserves stock immediately with a hold that
expires if the farmer does not confirm within the confirmation window (120 minutes).

### 9.3 Group purchasing with consent-based maximum price

A consumer creates a neighbourhood group (join radius 3 km by default, minimum households and total quantity, join
and offer deadlines). Each participant states their own quantity **and the maximum price per unit they consent
to**. If minimums are not met by the join deadline the group fails and nobody is charged. Otherwise farmers within
the farmer radius are notified and can offer all or part of the total. Allocation is cheapest-offer-first and only
to participants whose maximum price is at least the offer price; each participant receives a **separate order**.

### 9.4 Transparent ranking with a small-farmer boost

Offers are ranked by a weighted score (weights in `config.py`, shown to the user):

| Factor | Weight | Definition |
|---|---|---|
| Price | 0.35 | (max price − offer price) / (max − min) among offers |
| Distance | 0.20 | 1 − distance / max(search radius, farthest offer) |
| Quantity coverage | 0.15 | min(offered / requested, 1) |
| Fulfilment time | 0.10 | 1 if ready ≥ 6 h before deadline, linear to 0 at the deadline |
| Reliability | 0.15 | 0.6 × Bayesian-smoothed fulfilment rate (prior 4/5) + 0.4 × smoothed rating |
| Small/marginal farmer | 0.05 | 1 if land ≤ 4.94 acres (≤ 2 ha, Govt. of India small+marginal definition) |

Every factor is returned and displayed, the boost is disclosed, and ranking never auto-selects. In the live demo
Lakshmi's 3 kg @ ₹25/kg scored **83.8** (#1) and Murugan's 5 kg @ ₹28/kg scored **53.0** (#2); the consumer
nevertheless chose Murugan because he could supply the full 5 kg – the ranking informs, the consumer decides.

### 9.5 Atomic reservation (no overselling)

```sql
UPDATE inventory_batches SET quantity_reserved = quantity_reserved + :q
WHERE id = :id AND status = 'active' AND valid_until >= :now
  AND quantity_total - quantity_reserved - quantity_sold >= :q
```

The availability check and increment are one statement, so two buyers can never both reserve the last kilograms
(SQLite serialises writers; PostgreSQL row-locks). If no row is updated the API returns 409 with the currently
available quantity. The `ck_batch_no_oversell` CHECK constraint is the final safety net. Reservations are
committed to *sold* only when the agent scans the pickup QR.

### 9.6 Order lifecycle, state machine and audit

`services/orders.py` defines an explicit transition table (see `architecture.md` §3). Any other transition is
rejected with 409. Each change writes an `order_status_events` row (from, to, actor, role, note), recomputes the
consumer-level order status and money, and pushes a WebSocket event to consumer, farmer and agent. A farmer must
**explicitly confirm** an order (and choose the batch to reserve from) before it becomes `confirmed`; unconfirmed
orders are cancelled by the sweeper after 120 minutes and the hold released. Decline or cancellation releases held
stock and records a refund if the (simulated) payment had been authorised.

**Fees (as configured).** Delivery fee = ₹25 + ₹4 × distance (km), shown separately and passed to the agent as
`agent_fee`. Platform fee = 3 % of goods value, charged on the buyer side; the farmer receives the full goods value
at their own price.

### 9.7 Delivery: QR pickup, live tracking, OTP hand-over

* Approved, available agents within 30 km of the pickup are notified; if none exist, admins are alerted for manual
  assignment. An agent may hold at most 3 active jobs and can release a job before pickup (it re-opens for others).
* **Pickup:** the farmer's screen shows a QR code (random token); the agent scans it (or types it if the camera is
  unavailable). The token is compared in constant time (`hmac.compare_digest`); a wrong code is rejected.
* **Tracking:** location is accepted **only while the assignment is active** (`tracking_active`); pings are sent at
  most every 15 s and broadcast on `track:<suborder>` with remaining distance and ETA (straight-line × 1.3 at
  22 km/h). Routes use the public OSRM server with a straight-line fallback.
* **Hand-over:** the consumer sees a 6-digit OTP; the agent enters it. Wrong OTPs are counted (max 5) and then
  locked out; a correct OTP marks the order delivered and stops tracking immediately.
* **Self-pickup** orders skip the agent and are handed over directly.

### 9.8 GPS, maps and manual fallback

All location inputs work without GPS: users can drop a pin on the OpenStreetMap map, and `location_source`
(`gps` / `manual` / `geocoded`) is stored. If the agent's GPS permission is denied or the signal is lost, the UI
says so ("customers will not see live tracking – you can still complete the delivery") and the delivery continues
via QR and OTP.

### 9.9 Privacy rules (`serializers.py`)

* Farmers see a buyer's request location rounded to 2 decimals (≈1 km) and no phone number; on orders they see
  the consumer's name and area only.
* Public farmer cards show village and approximate location, never phone or exact address.
* The pickup address and farmer phone are shown to the assigned agent only while the job is active; the drop
  address and consumer phone likewise. The OTP is shown only to the consumer, the QR token only to the farmer.
* Uploaded photos are re-encoded, which strips EXIF metadata including embedded GPS coordinates.

### 9.10 Notifications

Every notification is stored (in-app inbox) and pushed over WebSocket. Important events (new order, confirmation,
out for delivery, cancellation) are additionally sent to an external channel; in the prototype this is a logged
**SMS outbox** because live SMS requires paid credentials. The channel is configurable.

### 9.11 Internationalisation

The UI is available in English and Tamil (i18next; `en.ts`, `ta.ts`), and crop names are stored with Tamil names.
In the demo the farmer confirmed the order using the Tamil interface.

### 9.12 Security

* Passwords hashed with **bcrypt** (cost 12); **JWT** (HS256) bearer tokens with 12-hour expiry.
* **Server-side RBAC** via `require_roles(...)` dependencies on every endpoint; delivery agents additionally need
  admin approval. Object-level checks (e.g. a consumer can only view their own orders).
* **Rate limiting:** login 10 attempts / minute per IP+identifier, registration 20 / hour per IP (in-memory
  sliding window; Redis recommended when scaled out); OTP attempts capped at 5.
* **Safe image upload:** Pillow decode + verify, JPEG/PNG/WEBP only, 5 MB limit, resized to ≤1600 px, re-encoded to
  JPEG under a random name; local disk or S3-compatible storage.
* Database integrity errors map to 409; unhandled errors return a generic 500 without stack traces.

### 9.13 Price insights in the app

For a farmer's crop, the API picks the nearest AGMARKNET market (approximate market coordinates in
`ml/data/markets.json`) and returns recent history plus the 7-day P10/P50/P90 forecast, the data date and staleness
warning, the series' own test MAE, and a disclaimer. In the demo the reference market shown to the farmer was
**Vadavalli Uzhavar Sandhai**. If the model or series is unavailable the API says so instead of fabricating a value.

---

## 10. Testing

### 10.1 Automated backend tests

`backend/tests` contains 94 test functions which, with parametrisation, run as **102 tests: 102 passed, 0 failed**
(`backend/tests/RESULTS.md`, pytest, Python 3.15.2, Windows 11). Each test uses a temporary SQLite database.

| File | Functions | Covers |
|---|---|---|
| `test_admin_permissions.py` | 14 | 401/403 rules, role isolation, pending/rejected agents, privacy of locations and contacts, admin logging |
| `test_auth.py` | 11 | registration per role, duplicates, validation, login by email/phone, rate limiting, deactivated users, bad tokens |
| `test_listings_inventory.py` | 18 | listings, oversell prevention, concurrent sessions, DB CHECK, idempotency, decline/cancel release + refunds, timezone-aware datetimes |
| `test_requests_offers.py` | 12 | full request flow, offer validation, out-of-radius farmers, no match & expand, expired offers, split orders, partial rules |
| `test_delivery.py` | 11 | reject/release, admin assignment, unavailable/far agents, tracking only while active, OTP lockout, job limit, self-pickup, late alert |
| `test_geo_matching.py` | 6 | Haversine, bounding box, ETA, radius filter, eligibility, reliability prior |
| `test_groups.py` | 4 | group end-to-end, minimums not met, sweeper close, validation/leave |
| `test_feedback.py` | 5 | reviews after delivery only, complaints, partial/full refunds |
| `test_prices.py` | 5 | health, model info, unknown series explanation, history/reference |
| `test_sweeper.py` | 4 | expiry, unanswered alert once, unconfirmed order reopens request |
| `test_metrics.py` | 3 | KPI consistency |
| `test_zz_timing.py` | 1 | latency measurement |

### 10.2 Measured server-side latency (TestClient, SQLite, single process)

| Endpoint | Median (ms) | Min | Max |
|---|---|---|---|
| `POST /api/auth/login` (bcrypt cost 12) | 245.5 | 241.6 | 249.9 |
| `GET /api/listings` (9 listings, 25 km) | 4.4 | 3.8 | 6.6 |
| `POST /api/requests` (matching + notifications, 3 farmers) | 15.5 | 14.6 | 17.7 |
| `GET /api/requests/{id}/offers` (3 ranked offers) | 6.4 | 5.6 | 9.8 |

Login is dominated by deliberate bcrypt cost; marketplace operations are in the low milliseconds.

### 10.3 Scenario tests

| Scenario | Expected behaviour | Test(s) |
|---|---|---|
| Insufficient inventory | 409 with available quantity; no partial reservation | `test_listing_order_reserves_and_prevents_oversell`, `test_service_reserve_exact_remaining_then_fail`, `test_concurrent_sessions_cannot_oversell`, `test_db_check_constraint_blocks_oversell` |
| No nearby farmers | Consumer told immediately; can widen radius / be notified | `test_no_match_and_expand`, `test_notify_when_available`, `test_far_farmer_cannot_offer` |
| Expired offers | Cannot be selected; sweeper expires and reopens request | `test_expired_offer_cannot_be_selected`, `test_offer_expiry_reopens_request`, `test_request_offer_sweeper_expiry` |
| Rejected / declined orders | Stock released, refund recorded, request reopened | `test_farmer_decline_releases_stock`, `test_farmer_decline_after_confirmation_refunds`, `test_unconfirmed_request_order_reopens_request` |
| Unavailable agents | Offline agents see nothing; admins alerted; manual assignment | `test_unavailable_agent_sees_offline`, `test_far_agent_does_not_see_assignment`, `test_admin_manual_assign` |
| Interrupted GPS / tracking misuse | Pings rejected outside an active job; delivery still completes via QR/OTP | `test_tracking_only_during_active_assignment` (+ UI fallback message) |
| Duplicate orders | Same idempotency key → one order, one reservation | `test_idempotency_key_reserves_once` |
| Failed OTP | Attempts counted, lockout after 5 | `test_otp_lockout_after_max_attempts` |

### 10.4 End-to-end demonstration (browser)

A full lifecycle was executed manually through an automated in-app browser session using demo accounts:
a consumer requested **5 kg tomato for the next day before 6 PM**; **4 eligible farmers within 25 km** were
notified; two offered (Lakshmi 3 kg @ ₹25/kg, ranked #1 with score 83.8; Murugan 5 kg @ ₹28/kg, #2 with 53.0); the
consumer selected Murugan's full 5 kg; the farmer confirmed **in the Tamil UI** and stock was reserved; the agent
accepted; a **wrong QR was rejected** and the correct code accepted; live WebSocket tracking updated the consumer's
map with distance/ETA; a **wrong OTP was rejected** and the correct OTP completed the delivery; tracking stopped; the
farmer dashboard showed ₹252 earnings from 2 sales (including seeded demo history); the admin saw the transaction.
The median first-offer response in that session was 1.2 minutes – a property of the scripted demo, **not** a
real-world measurement. The same scenario is scripted against the API in `scripts/demo_flow.py`.

### 10.5 Defects found and fixed during testing

* The nearest-market price lookup ignored the farmer's coordinates (fixed: uses farmer lat/lng).
* Refunds were not recorded when an authorised order was cancelled (fixed: `_record_refund`, now tested).
* Timezone-aware ISO datetimes from the browser were rejected/mis-parsed (fixed; tests for timezone-aware batch
  validity and offer ETA added).
* WebSocket location timestamps lacked a UTC marker, so browsers showed wrong "last seen" times (fixed: `Z` suffix).
* A full-page loading spinner on refetch unmounted forms and lost user input (fixed in the frontend).

### 10.6 Frontend tests

Frontend automated testing is limited: a small Vitest suite (`frontend/src/__tests__/lib.test.ts`) covers
formatting helpers (Indian rupee format, IST→UTC conversion, delivery windows) and the API client (bearer token,
error messages, 401 logout, network errors, idempotency keys); its 9 tests pass (`npm test`, 2026-12-01). There
are no automated component or browser tests; UI flows were verified by the manual browser run.

---

## 11. Deployment

* **Local development:** `alembic upgrade head`, `python -m app.seed` (demo data + real prices), `uvicorn
  app.main:app` on port 8000; `npm run dev` (Vite, port 5173) proxies API and WebSocket traffic.
* **Docker Compose** (`docker-compose.yml`): PostGIS 16 database, API container (`deploy/backend.Dockerfile` – CPU
  PyTorch, runs migrations and seeding, then Uvicorn) and an Nginx container serving the built frontend on port 8080.
* **Render blueprint** (`render.yaml`): managed PostgreSQL, Dockerised API with `/api/health` health check and a
  generated `JWT_SECRET`, and a static frontend site.
* **Configuration** via environment variables (`DATABASE_URL`, `JWT_SECRET`, `CORS_ORIGINS`, `STORAGE_BACKEND`,
  `S3_*`, `NOTIFICATION_CHANNEL`, business-rule parameters).
* **ML in production:** the checkpoint is copied into the API image; inference runs on CPU in-process. Retraining is
  an offline job (`fetch_agmarknet.py` → `train.py`) followed by redeploying the artefacts; the cache key includes
  the model version.
* **Scaling notes:** for more than one API instance, move WebSocket fan-out and rate limits to Redis, use PostGIS
  `ST_DWithin` for radius queries and object storage for photos (Render's disk is ephemeral).

---

## 12. Commercialisation (summary)

The full strategy is in [`BUSINESS.md`](BUSINESS.md) and the one-page canvas in
[`business_model_canvas.html`](business_model_canvas.html) (also exported as `business_model_canvas.pdf` / `.png`).

* **Revenue:** a 3 % buyer-side platform fee on goods value (implemented); delivery fee shown separately and passed
  to agents (₹25 + ₹4/km as configured); optional premium farmer tools (extended forecasts, demand insights) and
  FPO partnership plans in future.
* **Costs:** cloud hosting, maps/routing at scale, SMS, payment-gateway fees, customer support and field onboarding.
  Model inference is negligible (1.86 ms CPU per forecast).
* **Go-to-market:** a pilot in one cluster (Coimbatore) with farmers near Uzhavar Sandhai markets and nearby
  residential neighbourhoods, ideally through an FPO partner, measuring the KPIs that the platform already computes
  (match rate, time to first offer, on-time delivery, farmer decline rate, GMV).

---

## 13. Limitations and future work

**Data and model**

* Only about 2.4 years of dense daily data; yearly seasonality cannot be learned (month features overfit).
* No arrivals/quantity data in the resource, and no weather or transport signals – supply shocks are invisible.
* Prices are mostly Uzhavar Sandhai prices fixed daily by officials; other mandis and retail prices differ.
* Gains over persistence are modest (≈0 % at 1 day, ≈4 % at 5–7 days); direction accuracy 58.8 %.
* *Future:* add arrivals from other AGMARKNET resources, weather (IMD) features, more districts and commodities,
  probabilistic calibration (conformal intervals), scheduled retraining and drift monitoring.

**Platform**

* Payments are simulated and SMS is a logged outbox; integrating a payment gateway (UPI) and an SMS provider is
  required for real use.
* Demo data only: no real users, so no evidence yet on adoption, farmer income or delivery economics.
* Single-process WebSocket hub and in-memory rate limiter; SQLite in the prototype.
* Frontend automated tests are limited; accessibility and low-bandwidth testing have not been done.
* *Future:* voice/IVR and WhatsApp interfaces for farmers, FPO accounts, quality grading with photos,
  route batching for agents, PostGIS, and a field pilot with consent-based data collection.

---

## 14. Conclusion

HarvestCircle demonstrates that a demand-first, farmer-priced marketplace can be built with strong operational
guarantees – atomic reservations, an audited state machine, explicit farmer confirmation and QR/OTP-verified
delivery – and validated by 102 passing backend tests and a complete end-to-end browser run. The deep-learning
component, a compact GRU quantile forecaster trained on real AGMARKNET data with a leakage-free chronological
protocol, gives farmers a calibrated price range and beats all naive baselines overall, while honestly showing that
its advantage over "tomorrow = today" is small for next-day prices and grows only at multi-day horizons. The
natural next step is a small field pilot in Coimbatore with an FPO partner to measure real-world outcomes.

---

## References

1. Hochreiter, S. and Schmidhuber, J. (1997). Long Short-Term Memory. *Neural Computation*, 9(8), 1735–1780.
2. Cho, K., van Merriënboer, B., Gulcehre, C., Bahdanau, D., Bougares, F., Schwenk, H. and Bengio, Y. (2014).
   Learning Phrase Representations using RNN Encoder–Decoder for Statistical Machine Translation. *EMNLP 2014*.
3. Koenker, R. and Bassett, G. (1978). Regression Quantiles. *Econometrica*, 46(1), 33–50.
4. Salinas, D., Flunkert, V., Gasthaus, J. and Januschowski, T. (2020). DeepAR: Probabilistic forecasting with
   autoregressive recurrent networks. *International Journal of Forecasting*, 36(3), 1181–1191.
5. Hyndman, R. J. and Koehler, A. B. (2006). Another look at measures of forecast accuracy. *International Journal
   of Forecasting*, 22(4), 679–688.
6. Kingma, D. P. and Ba, J. (2015). Adam: A Method for Stochastic Optimization. *ICLR 2015*.
7. Open Government Data Platform India – "Variety-wise Daily Market Prices Data of Commodity" (AGMARKNET),
   resource `35985678-0d79-46b4-9ed6-6f13308a1d24`, https://www.data.gov.in/ (accessed 2026).
8. Ministry of Agriculture & Farmers Welfare, Government of India. *Agriculture Census 2015-16* (All India report on
   number and area of operational holdings).
9. National Agriculture Market (eNAM), https://enam.gov.in/ (accessed 2026).
10. Agmarknet portal, Directorate of Marketing & Inspection, https://agmarknet.gov.in/ (accessed 2026).
11. OpenStreetMap contributors (map data, ODbL); Leaflet; OSRM (Open Source Routing Machine) project.
