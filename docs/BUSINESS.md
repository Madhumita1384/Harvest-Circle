# HarvestCircle – Commercialisation Strategy

> **Read this first.** HarvestCircle is a course prototype running on demo data. This document contains **no
> market-size, adoption, farmer-income or survey figures**. Fee rules are taken from the implemented configuration
> (`backend/app/config.py`). All cost figures in §4 are **ASSUMPTIONS** chosen only to illustrate the arithmetic;
> they must be replaced with real quotes before any decision is made.

## 1. Value proposition by segment

| Segment | Pain today | HarvestCircle value | Implemented feature(s) |
|---|---|---|---|
| Small & marginal vegetable farmers | Produce first, look for buyers later; limited view of prices; price-taker | See real nearby demand **before** harvesting/transporting; set **their own** price; AI price range for the next 7 days from the nearest market; disclosed ranking boost for small/marginal holdings (≤ 2 ha) | Demand requests, offers, inventory batches, price insights (GRU P10/P50/P90), small-farmer factor (weight 0.05), Tamil UI |
| Households | Unknown origin, fixed retail prices, unpredictable delivery | Compare offers from named nearby farmers with an explainable score; delivery window; live tracking; OTP-verified hand-over | Requests, ranking with factors, WebSocket tracking, OTP |
| Neighbourhood groups / small shops | Small orders get poor prices | Combine demand; every household sets its own maximum price; nobody is charged if minimums are not met | Group purchases with consent-based max price |
| Delivery agents | Unclear pay; constant location tracking | Jobs within 30 km, fee shown up-front, tracking only during an active job, max 3 concurrent jobs | Assignment discovery, fee transparency, active-only tracking |
| FPOs (partners) | Need market access and price transparency for members | Channel to household demand; aggregated dashboards; same price reference | Future: FPO accounts and aggregation (not yet implemented) |

## 2. Revenue streams

| Stream | Status | Rule |
|---|---|---|
| **Buyer-side platform fee** | Implemented | 3 % of goods value (`platform_commission_pct = 3.0`), shown on the order; the farmer receives the full goods value at their own price |
| **Delivery fee** | Implemented (pass-through) | ₹25 + ₹4/km straight-line distance (`delivery_fee_base`, `delivery_fee_per_km`), shown separately and recorded as the agent's fee. The platform currently keeps **no** margin on delivery |
| Premium farmer tools | Proposed | E.g. longer-horizon/multi-market price views, demand insights by neighbourhood, SMS price alerts. The basic price reference stays free |
| FPO partnership plans | Proposed | Subscription or revenue share for FPO-level accounts, onboarding support and aggregated reporting |
| Institutional / CSR-funded pilots | Proposed | Grants or CSR funding for onboarding and training in a pilot cluster (no such funding exists today) |

Design principle: **the platform never takes a cut from the farmer's price** and never sets that price.

## 3. Cost structure

| Category | Driver | Notes |
|---|---|---|
| Cloud hosting | API instances, managed PostgreSQL, object storage, bandwidth | Prototype fits a single small instance; Docker Compose and Render blueprint exist (`docker-compose.yml`, `render.yaml`) |
| ML training & inference | CPU only | Training the selected model took 123.3 s on a CPU; inference 1.86 ms per forecast (see §5) |
| Maps & routing | OSM tiles, OSRM | The prototype uses public OSM tiles and the public OSRM demo server, which have fair-use policies; production needs a commercial tile/routing provider or self-hosting |
| SMS / messaging | Messages per order | Currently a logged outbox; real SMS/WhatsApp has a per-message cost |
| Payment processing | Gateway fees | Payments are simulated today; real fees depend on the instrument (UPI vs cards) |
| People | Support, dispute handling, agent verification, field onboarding of farmers | Likely the largest cost in a pilot |
| Compliance | Data protection, terms, agent KYC | Required before handling real payments/personal data |

## 4. Illustrative unit economics (ASSUMPTION-based)

**Assumptions (all illustrative, to be replaced with real quotes):**

* A1 – Basket 1 = the demo order: 5 kg tomato @ ₹28/kg = **₹140** goods (from the live demo).
* A2 – Basket 2 = a larger household/shop basket of **₹500** goods (assumed).
* A3 – Delivery distance 6 km ⇒ delivery fee ₹25 + ₹4 × 6 = **₹49** (formula as implemented; distance assumed). Passed fully to the agent.
* A4 – Payment cost: case U = **0 %** (UPI, assuming zero merchant fee – *to be verified for the business's situation*); case C = **2 %** of the amount collected (card/other; assumed).
* A5 – Messaging: 4 external messages per order at **₹0.25** each = ₹1.00 (assumed).
* A6 – Fixed monthly cost for a pilot-scale deployment (small API instance, managed DB, storage, domain, monitoring): **₹15,000/month** (assumed; staff costs excluded).

| | Basket 1, UPI | Basket 1, card | Basket 2, UPI | Basket 2, card |
|---|---|---|---|---|
| Goods value | ₹140.00 | ₹140.00 | ₹500.00 | ₹500.00 |
| Platform fee (3 %) | ₹4.20 | ₹4.20 | ₹15.00 | ₹15.00 |
| Payment cost | ₹0.00 | ₹3.86 (2 % of ₹193.20) | ₹0.00 | ₹11.28 (2 % of ₹564.00) |
| Messaging | ₹1.00 | ₹1.00 | ₹1.00 | ₹1.00 |
| **Contribution per order** | **₹3.20** | **−₹0.66** | **₹14.00** | **₹2.72** |
| Orders/month to cover A6 | ≈ 4,688 | never | ≈ 1,072 | ≈ 5,515 |

**What this illustrates (not a forecast):**

1. With small baskets the 3 % fee only works if payment costs are near zero (UPI) – card payments on a ₹140 order
   lose money.
2. Larger baskets – exactly what **group purchasing** produces – change the picture substantially.
3. Staff costs (support, onboarding) are excluded and would dominate at pilot scale; a pilot should be treated as
   grant/CSR- or partner-funded learning, not as a profitable unit.
4. Levers: minimum order value, group purchases, premium farmer tools, FPO plans, route batching for agents.

## 5. Cloud and inference cost notes

* The selected GRU has 6,589 parameters; the checkpoint is 43.9 KB. A forward pass takes **1.86 ms on a CPU**
  (batch of one). Even one million forecasts would need roughly 1,860 CPU-seconds (≈31 CPU-minutes) of model
  time – negligible next to web-serving costs. No GPU is needed for training (123.3 s on CPU) or serving.
* Forecasts are cached per (commodity, market, last data date, model version), so the model runs at most once per
  series per data update.
* The main infrastructure costs are the database, the always-on API (WebSockets need a persistent process),
  object storage for photos and, at scale, map tiles/routing.

## 6. Pilot plan – one cluster (Coimbatore)

| Phase | Duration (planned) | Activities | Exit criteria |
|---|---|---|---|
| 0. Preparation | ~1 month | Partner with an FPO or farmer group near an Uzhavar Sandhai (e.g. Vadavalli); legal terms, consent forms, UPI integration, SMS provider, agent verification process | Signed partner; payment & SMS working in staging |
| 1. Closed pilot | ~2 months | Onboard a small cohort of farmers (assisted, in Tamil) and households in 2–3 nearby neighbourhoods; tomato/onion/brinjal first; 2–3 vetted delivery agents | Orders completed end-to-end without manual DB intervention; no oversell or lost-OTP incidents |
| 2. Open pilot | ~3 months | Add neighbourhoods and crops, group purchases, premium-tool trial | KPI targets agreed with partner at the end of phase 1 |
| 3. Decision | – | Review KPIs, farmer and consumer interviews, unit economics with real costs | Go / adjust / stop |

Durations are planning estimates, not commitments.

## 7. KPIs

Already computed by the platform from recorded transactions (`backend/app/services/metrics.py`, admin dashboard):

| KPI | Definition |
|---|---|
| Request match rate | % of requests reaching offer_selected / partially_fulfilled / fulfilled |
| Median time to first offer | minutes from request creation to the first offer |
| Successful orders, cancellations/declines, disputes | counts of seller sub-orders by final status |
| Farmer decline rate | % of sub-orders declined by the farmer |
| On-time delivery | % delivered before the end of the delivery window |
| Delivery completion | % of accepted assignments that were delivered |
| Quantity sold by crop, delivered GMV | from delivered order items |

To be collected in a pilot (with consent): farmer realised price vs the Uzhavar Sandhai reference price on the
same day; repeat-purchase and farmer retention; share of orders from small/marginal farmers; complaint resolution
time; agent earnings per hour.

## 8. Risks and mitigations

| Risk | Mitigation |
|---|---|
| Not enough farmers or buyers in a cluster (cold start) | Start in one dense cluster with an FPO partner; "notify me when available"; direct listings when supply leads |
| Small baskets make the fee uneconomic | UPI-first payments, minimum order values, group purchases |
| Delivery reliability | Vetted agents, admin manual assignment, late alerts, self-pickup option |
| Quality disputes | Photos on listings, complaints with partial/full refunds, reliability score in ranking |
| Price forecast misread as a promise | Shown as a range with disclaimer, data date and the model's own error; farmer always sets the price |
| Data gaps / stale AGMARKNET feeds | Staleness warning (>14 days), "not available" instead of fabricated forecasts |
| Privacy and location data | Approximate locations, active-only tracking, EXIF stripping, role-based access |
| Dependence on free map/routing services | Commercial provider or self-hosted tiles/OSRM before scale |
| Regulatory (payments, data protection) | Use a licensed payment aggregator; privacy policy and consent flows before launch |
