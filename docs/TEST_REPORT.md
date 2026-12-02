# HarvestCircle – Consolidated Testing and Evaluation Report

Date: 1 December 2026. Sources: `backend/tests/` and `backend/tests/RESULTS.md` (pytest run 2026-12-01 21:05,
Python 3.15.2, Windows 11), `frontend/src/__tests__/`, `ml/artifacts/metadata.json`, `ml/reports/*`, and the
manual end-to-end browser run. Nothing in this report is estimated: where something was not tested, it says so.

## 1. Summary

| Area | Method | Result |
|---|---|---|
| Backend API & business logic | pytest, FastAPI `TestClient`, temporary SQLite DB per test | **102 passed, 0 failed, 0 errors, 0 skipped** |
| Server-side latency | `X-Response-Time-ms` header, 9 samples per endpoint | 4.4–15.5 ms median for marketplace endpoints; login 245.5 ms (bcrypt) |
| Frontend | Vitest (jsdom), `frontend/src/__tests__/lib.test.ts` | 9 tests passed (1 file) – utility and API-client level only |
| End-to-end | Manual run through an automated in-app browser session, demo accounts | Full order lifecycle completed; negative checks (wrong QR, wrong OTP) behaved correctly |
| Deep-learning model | Held-out chronological test period 2026-06-01 – 2026-11-30 | GRU MAE 377.6 vs persistence 390.1 ₹/quintal (−3.19 %); 78.6 % P10–P90 coverage |

## 2. Backend test inventory

94 test functions; parametrised tests expand them to 102 test cases.

| File | Test functions | What is verified |
|---|---|---|
| `test_admin_permissions.py` | 14 | Unauthenticated → 401; consumers cannot call farmer endpoints; farmers cannot call admin endpoints (parametrised over URLs) or approve agents; pending/rejected agents forbidden; consumers cannot view other consumers' orders/requests; farmers see only approximate consumer location and no contact details; farmers outside the radius cannot see a request; agents cannot access requests; admin actions are logged; admin can suspend a listing |
| `test_auth.py` | 11 | Registration for every role; admin notified of agent registration; duplicate phone/email/vehicle → conflict; weak/invalid input rejected; login by email and by phone; wrong password / unknown user; **login rate limiting**; deactivated users blocked; invalid and foreign tokens; profile update |
| `test_listings_inventory.py` | 18 | Create and list batches; validation; timezone-aware datetimes; browse filters and sorting; **listing order reserves stock and prevents oversell**; order rules; saved address; **idempotency key reserves once**; farmer decline releases stock; decline after confirmation refunds; consumer cancel releases and refunds; batch cannot be reduced below committed stock; sweeper cancels expired confirmation window; reserve exact remainder then fail; reserve respects status/validity; **concurrent sessions cannot oversell**; **DB CHECK blocks oversell**; sweeper expires listings |
| `test_requests_offers.py` | 12 | Full request → offer → select → confirm flow; offer validation; timezone-aware ETA; far farmer cannot offer; request validation; no match and radius expansion; notify-when-available; **expired offer cannot be selected**; withdrawn offer and request cancel; **split order between two farmers**; disallow-partial requires a single offer; sweeper expiry of requests/offers |
| `test_delivery.py` | 11 | Rejected job hidden from that agent only; release after accept re-opens; cannot release after pickup; admin manual assignment; **unavailable agent sees nothing**; far agent does not see job; **tracking only during an active assignment**; **OTP lockout after max attempts**; max active jobs per agent; self-pickup hand-over; late-delivery alert |
| `test_geo_matching.py` | 6 | Haversine sanity; bounding box contains the radius (parametrised); ETA and coordinate validation; radius filter; eligibility rules; reliability prior for new farmers |
| `test_groups.py` | 4 | Group purchase end-to-end with consent-based allocation; minimums not met → failed; sweeper closes after deadline; validation and leaving |
| `test_feedback.py` | 5 | Review only after delivery and only once; quality complaint → dispute → partial refund; full refund marks refunded; late complaint targets agent without dispute; complaint access and rejection |
| `test_prices.py` | 5 | Health endpoint; model-info shape; unknown series returns an explanation (no fabricated forecast); reference without data; history and reference with observations |
| `test_sweeper.py` | 4 | No-op on empty DB; offer expiry re-opens request; unanswered-request alert sent once; unconfirmed order re-opens request |
| `test_metrics.py` | 3 | KPI values consistent with executed flows; empty database; demand insights |
| `test_zz_timing.py` | 1 | Latency measurement for key endpoints (collected and written to RESULTS.md by `conftest.py`) |

### 2.1 Scenario coverage (requested edge cases)

| Scenario | Covered by | Expected and observed behaviour |
|---|---|---|
| Insufficient inventory | `test_listing_order_reserves_and_prevents_oversell`, `test_service_reserve_exact_remaining_then_fail`, `test_concurrent_sessions_cannot_oversell`, `test_db_check_constraint_blocks_oversell` | HTTP 409 with currently available quantity; DB constraint rejects any oversell |
| No nearby farmers | `test_no_match_and_expand`, `test_notify_when_available`, `test_far_farmer_cannot_offer` | Consumer told 0 eligible farmers, can widen radius or opt in to notification |
| Expired offers | `test_expired_offer_cannot_be_selected`, `test_offer_expiry_reopens_request`, `test_request_offer_sweeper_expiry` | Selection refused; sweeper marks expired and re-opens the request |
| Rejected / declined orders | `test_farmer_decline_releases_stock`, `test_farmer_decline_after_confirmation_refunds`, `test_unconfirmed_request_order_reopens_request`, `test_expired_confirm_window_is_cancelled_by_sweeper` | Held stock released; refund recorded if authorised; request re-opened |
| Unavailable agents | `test_unavailable_agent_sees_offline`, `test_far_agent_does_not_see_assignment`, `test_admin_manual_assign` | No job shown; admins alerted; manual assignment works |
| Interrupted GPS | `test_tracking_only_during_active_assignment` (server side); UI fallback message in `pages/agent/Assignment.tsx` | Pings outside an active job rejected (409); delivery can complete via QR + OTP without tracking. GPS loss in the browser itself is not covered by an automated test |
| Duplicate orders | `test_idempotency_key_reserves_once` | Same idempotency key returns the same order; stock reserved once |
| Failed OTP | `test_otp_lockout_after_max_attempts` | Each wrong OTP counted; after 5 attempts HTTP 429 lockout |

## 3. Measured server-side latency

From `backend/tests/RESULTS.md` (single process, temporary SQLite DB, no network):

| Endpoint | Samples | Median (ms) | Min (ms) | Max (ms) |
|---|---|---|---|---|
| `POST /api/auth/login` | 9 | 245.5 | 241.6 | 249.9 |
| `GET /api/listings` (9 listings, radius 25 km) | 9 | 4.4 | 3.8 | 6.6 |
| `POST /api/requests` (matching + notifications, 3 farmers) | 9 | 15.5 | 14.6 | 17.7 |
| `GET /api/requests/{id}/offers` (3 ranked offers) | 9 | 6.4 | 5.6 | 9.8 |

Login latency is dominated by bcrypt (cost 12), which is intentional. These are in-process measurements; network
latency and PostgreSQL behaviour under load have **not** been measured (no load testing was done).

## 4. Frontend tests

Frontend automated testing is **limited**. A small Vitest suite exists in `frontend/src/__tests__/lib.test.ts`
(run with `npm test`; 9 tests passed on 2026-12-01):

* Formatting helpers: Indian rupee formatting, quantities with units, IST → UTC conversion for the API, delivery
  window text.
* API client: FastAPI validation errors become readable messages; bearer token and JSON body are sent; a 401 clears
  the token and triggers logout; network failures are reported without raw `TypeError`s; idempotency keys are unique
  UUIDs.

There are no automated component or browser (e.g. Playwright) tests. UI behaviour was verified by the manual
end-to-end run below.

## 5. End-to-end demonstration (manual, automated in-app browser session)

Demo accounts and demo data were used; prices shown to the farmer are real AGMARKNET data.

| Step | Outcome |
|---|---|
| Consumer requests 5 kg tomato for the next day before 6 PM | Request created; **4 eligible farmers within 25 km** notified |
| Two farmers offer | Lakshmi 3 kg @ ₹25/kg → ranked **#1 (score 83.8)**; Murugan 5 kg @ ₹28/kg → **#2 (score 53)** |
| Consumer selects Murugan's full 5 kg | Order created, awaiting farmer confirmation |
| Farmer confirms in the **Tamil** UI | Stock reserved; consumer notified in real time |
| Price reference shown to farmer | Nearest market **Vadavalli Uzhavar Sandhai** |
| Agent accepts | Assignment active |
| Pickup with a **wrong QR** | Rejected |
| Pickup with the correct code | Collected / out for delivery |
| Live tracking | WebSocket updates moved the agent marker on the consumer's map with distance/ETA |
| **Wrong OTP** | Rejected |
| Correct OTP | Delivered; tracking stopped |
| Farmer dashboard | ₹252 earnings from 2 sales |
| Admin | Transaction visible |

Median time to first offer in this session was 1.2 minutes. This reflects a scripted demo with the presenters
acting as farmers and is **not** a real-world measurement. The same scenario is scripted against the API in
`scripts/demo_flow.py`.

### 5.1 Defects found during testing (all fixed)

1. Nearest-market price lookup did not use the farmer's coordinates.
2. Refunds were not recorded when an authorised order was cancelled.
3. Timezone-aware ISO datetimes from the browser were not parsed correctly (regression tests added:
   `test_batch_accepts_timezone_aware_datetimes`, `test_offer_accepts_timezone_aware_eta`).
4. WebSocket location timestamps lacked a UTC marker (`Z`), so "last seen" times were shifted in the browser.
5. A full-page loading spinner shown during refetch unmounted forms and discarded user input.

## 6. Deep-learning model evaluation

Real AGMARKNET data (data.gov.in resource `35985678-0d79-46b4-9ed6-6f13308a1d24`); 59,644 clean rows, 92 series,
31 markets; chronological split train 2024-06-18 – 2025-12-31 / validation 2026-01-01 – 2026-05-31 / test
2026-06-01 – 2026-11-30. Model selected by validation MAE only (`C_h32_nomonth_reg`).

**Test set (96,454 points, ₹/quintal):**

| Model | MAE | RMSE | MAPE % | sMAPE % |
|---|---|---|---|---|
| GRU P50 | 377.6 | 588.5 | 10.49 | 10.37 |
| Persistence | 390.1 | 622.6 | 10.87 | 10.68 |
| MA-7 | 440.5 | 648.0 | 12.33 | 12.09 |
| MA-28 | 570.3 | 784.6 | 15.96 | 15.61 |

* MAE improvement over persistence: 3.19 % (validation 2.39 %).
* By horizon: equal to persistence at 1 day (230.3 vs 230.2); 465.4 vs 486.3 at 7 days.
* By commodity (MAE): Brinjal 485.0 vs 499.6; Onion 252.6 vs 252.4; Tomato 388.0 vs 409.5.
* P10–P90 coverage 78.6 % (nominal 80 %); mean interval width ₹1,243.3/quintal.
* Direction accuracy on moves > 2 %: 58.8 %.
* Inference latency 1.86 ms per forecast on CPU.

Experiments (`ml/reports/experiments.csv`): validation MAE A 346.1, B 322.5, **C 313.9**, D 333.5 (persistence
321.6); configurations with month-of-year features (A, D) overfit.

## 7. Known limitations of the testing

* No load or concurrency testing beyond the two-session oversell test; no PostgreSQL test run (SQLite only).
* No automated browser/UI tests; the end-to-end run was manual (driven through an automated in-app browser).
* SMS and payments are simulated (logged outbox, simulated payment status), so provider integrations are untested.
* GPS behaviour was tested at the API level; real-device GPS loss, low bandwidth and accessibility were not tested.
* The model is evaluated on one 6-month test window; performance under different seasons or new markets is unknown.
* Demo data only: no evidence on real-world matching rates, delivery times or farmer income.
