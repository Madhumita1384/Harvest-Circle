# HarvestCircle – Speaker Notes and Live-Demo Script

Deck: `docs/HarvestCircle_presentation.pptx` (12 slides, ~12 minutes + 5–6 minute live demo + Q&A).
All numbers below are taken from `ml/artifacts/metadata.json`, `ml/reports/experiments.csv`,
`backend/tests/RESULTS.md` and the recorded end-to-end demo. Say "demo data" whenever showing marketplace figures.

---

## Speaker notes per slide

**1 – Title (20 s).** Introduce the team and the one-line idea: a marketplace where demand comes first and the
farmer sets the price, supported by a deep-learning price reference trained on real government data.

**2 – Problem (1 min).** Small and marginal holdings are about 86 % of operational holdings (Agriculture Census
2015-16). The core issue is *timing*: farmers harvest and travel before they know who will buy. Official prices
exist (AGMARKNET) but in ₹/quintal per market – not a decision aid. Direct selling also needs trust: no
overselling, verified hand-over, fair comparison. Why these crops: perishable, volatile, and good daily data exists
for 31 markets. Note the persistence MAPE on the test set – tomato 15.1 % – to show volatility.

**3 – Solution (1 min).** Three ways to trade (request, listing, group) plus the AI reference. Stress two
principles: the platform holds no stock, and it never sets or cuts the farmer's price (3 % fee is on the buyer side,
delivery fee goes to the agent).

**4 – How it works (1 min).** Walk through the eight steps exactly as we executed them in the browser. Point out
that ranking *informs* but does not decide: Lakshmi ranked #1 (83.8) on price, but the consumer chose Murugan
(53.0) because he could supply the whole 5 kg. Wrong QR and wrong OTP were both rejected in the run.

**5 – Architecture (1 min).** React frontend → FastAPI routers → services. Highlight three services: matching
(eligibility + ranking), inventory (single atomic UPDATE), orders (state machine with audit). WebSocket messages
are published only after the DB commit. The ML module shares one code path (`hc_forecast`) for training and serving.

**6 – Data and model (1.5 min).** 78,743 raw rows → 59,644 clean rows, 92 series, 31 markets. Explain each
cleaning step briefly and that no values were invented (anomalies become missing days and are masked). Model: 28-day
window, 7-day quantiles, 1-layer GRU with 32 units plus commodity and market embeddings, 6,589 parameters; the
softplus trick guarantees P10 ≤ P50 ≤ P90. Strict chronological split with train-only normalisation. Four configs;
month features overfit (validation MAE worse than persistence), so the chosen model has none.

**7 – Results (1.5 min).** Be upfront: test MAE 377.6 vs 390.1 for "tomorrow = today" – 3.19 % better overall,
RMSE 5.5 % better. At one day ahead the GRU equals persistence (230.3 vs 230.2), because farmer-market prices are
fixed daily and change in steps; the gain grows to about 4 % at 5–7 days. Intervals cover 78.6 % (nominal 80 %).
Direction on >2 % moves is 58.8 % – so we show a range, never a "price will rise" signal. Largest errors are price
crashes that persistence also misses (e.g. Brinjal, Anna Nagar: actual ₹1,400 vs ₹3,544 forecast). Inference
1.86 ms on CPU.

**8 – Application (45 s).** Four role dashboards; mention Tamil UI, manual map-pin fallback for GPS, camera-or-typed
QR, tracking only during an active job, and the admin model card. (Live demo follows.)

**9 – Testing (1 min).** 102 backend tests pass. Read out the latencies: listings 4.4 ms, request creation with
matching 15.5 ms, ranked offers 6.4 ms; login 245.5 ms is deliberately slow (bcrypt). Mention the scenario list and
the five bugs we found and fixed. Be honest: frontend automated tests are a small Vitest suite; the UI was verified
by a manual browser run.

**10 – Business model (1 min).** Implemented: 3 % buyer-side fee, delivery fee to the agent. Proposed: premium
farmer tools, FPO plans. The unit-economics numbers are *illustrative assumptions* – they show that small card
payments lose money, so UPI and larger (group) baskets matter. No market-size claims.

**11 – Pilot & roadmap (45 s).** One dense cluster (Coimbatore) with an FPO partner; KPIs are already computed in
the app (match rate, time to first offer, on-time %, decline %, GMV). Model roadmap: arrivals and weather features,
more districts, calibrated intervals, scheduled retraining.

**12 – Conclusion (30 s).** Working, tested platform; honest deep-learning result; next step is a consented field
pilot. Invite questions, then run the demo.

---

## Live-demo script (5–6 minutes)

### Preparation (before the session)

1. Start the API from `harvestcircle/backend`:
   `..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000`
   (the database is already migrated and seeded; to reset: `..\.venv\Scripts\python.exe -m app.seed --reset`).
2. Start the frontend from `harvestcircle/frontend`: `npm run dev` (port 5173).
3. Check `http://127.0.0.1:8000/api/health` shows `"model_loaded": true`.
4. **Separate sessions trick:** the login token is stored per browser origin, so `http://localhost:5173` and
   `http://127.0.0.1:5173` are two independent sessions in the same browser. For four roles use:
   * Window A – `http://localhost:5173` → **consumer**
   * Window B – `http://127.0.0.1:5173` → **farmer**
   * Window C – InPrivate/Incognito window on `http://localhost:5173` → **delivery agent**
   * Window D – a second browser (or log out in window B later) → **admin**
5. Demo accounts (password for all: **`Demo@1234`**):

   | Role | Email |
   |---|---|
   | Consumer | `consumer1@demo.harvestcircle.in` |
   | Farmer (Murugan) | `farmer1@demo.harvestcircle.in` |
   | Farmer (Lakshmi) | `farmer2@demo.harvestcircle.in` |
   | Delivery agent | `agent1@demo.harvestcircle.in` |
   | Admin | `admin@demo.harvestcircle.in` |

   Make sure the agent's **availability** toggle is on in the agent dashboard before starting.
6. Backup: `..\.venv\Scripts\python.exe scripts\demo_flow.py` runs the same scenario against the API and prints a
   timed step log, in case the browser demo fails.

### Steps

| # | Window | Action | What to say / point at |
|---|---|---|---|
| 1 | A (consumer) | Log in → **New request**: Tomato, 5 kg, tomorrow, deliver before 18:00, radius 25 km, saved address (or drop a map pin) → Submit | "Only eligible nearby farmers are notified" – the screen shows how many (4 in our run) |
| 2 | B (farmer2 – Lakshmi) | Log in → **Requests** → open the tomato request → offer **3 kg @ ₹25/kg** | Show the **price insight** panel (nearest market, e.g. Vadavalli Uzhavar Sandhai, 7-day P10–P90 range, disclaimer). The farmer sets their own price |
| 3 | B | Log out → log in as **farmer1** (Murugan) → offer **5 kg @ ₹28/kg** | Two farmers, two prices |
| 4 | A | Open the request → **Offers** | Ranked list with factor breakdown (price, distance, quantity, time, reliability, small-farmer boost). Lakshmi #1 (≈83.8), Murugan #2 (≈53). Explain why we still pick Murugan: full quantity |
| 5 | A | Select Murugan's offer for the full 5 kg | Order created; status *awaiting farmer confirmation*; nothing reserved yet |
| 6 | B (farmer1) | Switch language to **தமிழ்** → Orders → open the order → choose batch → **Confirm** | Stock reserved atomically; consumer window updates live (WebSocket). Show the **pickup QR** on the farmer screen |
| 7 | C (agent1) | Log in → nearby job with fee shown → **Accept** | Agent now sees pickup/drop details; tracking becomes allowed |
| 8 | C | **Pickup** → type a wrong code → rejected; then scan/type the correct code from the farmer screen | "QR does not match this order" → then *collected / out for delivery* |
| 9 | C | **Start sharing location** (allow GPS or use browser sensor override) | Window A map shows the agent marker with distance and ETA updating |
| 10 | C | Enter a wrong OTP → rejected with attempts left; read the real OTP from window A → enter it | Order **delivered**, tracking stops immediately |
| 11 | B | Farmer dashboard | Earnings updated (₹252 from 2 sales in our run, incl. one seeded demo sale) |
| 12 | D (admin) | Log in → **Orders** → open the order → audit timeline; **Model** page | Every status change with actor and time; model card with test metrics vs baselines |

### If something goes wrong

* **No GPS / permission denied:** say so – the UI shows "customers will not see live tracking; you can still
  complete the delivery"; continue with QR and OTP.
* **Camera unavailable for QR:** type the code shown on the farmer screen.
* **Farmer does not see the request:** check the farmer is within the radius and has stock or declared the crop;
  widen the radius from the consumer screen.
* **OTP locked (5 wrong attempts):** use a fresh request; explain that this is the lockout protection.

### Likely questions

* *Why not an LSTM/Transformer?* Small data (≈2.4 years dense); a 1-layer GRU (6,589 parameters) already matches
  or beats baselines; bigger models and month features overfit in our experiments.
* *Is 3 % improvement meaningful?* Overall it is modest; the useful part is the multi-day horizon (≈4 %) and the
  calibrated range. We report it against persistence precisely so it is not overstated.
* *How do you prevent overselling?* A single conditional `UPDATE` plus a DB `CHECK` constraint; tested with two
  concurrent sessions.
* *Is any of this real-world data?* Prices are real AGMARKNET data; users, orders and the 1.2-minute first-offer
  time are demo data, not field results.
