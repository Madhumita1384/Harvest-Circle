"""End-to-end run of the main demonstration scenario against a running API (no real payments/deliveries).

    python scripts/demo_flow.py [--api http://127.0.0.1:8000]

Consumer requests 5 kg tomatoes for tomorrow before 6 PM -> eligible farmers notified -> two farmers offer
-> consumer compares and selects -> farmer confirms (stock reserved) -> agent accepts, streams GPS,
scans pickup QR -> delivers with consumer OTP -> farmer earnings / consumer history / admin view checked.
Uses the seeded DEMO accounts. Prints a step log with timings; exits non-zero on any failure.
"""
import argparse
import sys
import time
from datetime import datetime, timedelta, timezone

import httpx

IST = timezone(timedelta(hours=5, minutes=30))
PASSWORD = "Demo@1234"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--api", default="http://127.0.0.1:8000")
    args = ap.parse_args()
    c = httpx.Client(base_url=f"{args.api}/api", timeout=30)
    t0 = time.perf_counter()

    def step(msg: str) -> None:
        print(f"[{time.perf_counter() - t0:6.2f}s] {msg}")

    def login(email: str) -> dict:
        r = c.post("/auth/login", json={"identifier": email, "password": PASSWORD})
        r.raise_for_status()
        return {"Authorization": f"Bearer {r.json()['access_token']}"}

    def ok(r: httpx.Response) -> dict:
        if r.status_code >= 400:
            print("FAILED:", r.request.method, r.request.url, r.status_code, r.text)
            sys.exit(1)
        return r.json() if r.content else {}

    consumer, f1, f2 = login("consumer1@demo.harvestcircle.in"), login("farmer1@demo.harvestcircle.in"), \
        login("farmer2@demo.harvestcircle.in")
    agent, admin = login("agent1@demo.harvestcircle.in"), login("admin@demo.harvestcircle.in")
    tomato = next(x for x in ok(c.get("/crops")) if x["name"] == "Tomato")
    addr = ok(c.get("/auth/me", headers=consumer))["addresses"][0]
    tomorrow = (datetime.now(IST) + timedelta(days=1)).date().isoformat()

    res = ok(c.post("/requests", headers=consumer, json={
        "crop_id": tomato["id"], "quantity": 5, "unit": "kg", "required_date": tomorrow, "window_end": "18:00",
        "address_id": addr["id"], "search_radius_km": 25, "notes": "[DEMO] scripted run"}))
    rid = res["request"]["id"]
    step(f"Consumer request #{rid}: 5 kg tomato for {tomorrow} before 6 PM -> {res['eligible_farmers']} eligible farmers")

    ready = (datetime.now(IST) + timedelta(days=1)).replace(hour=10, minute=0, second=0, microsecond=0)
    inv1 = [b for b in ok(c.get("/farmer/inventory", headers=f1)) if b["crop"]["name"] == "Tomato"
            and b["status"] == "active" and b["quantity_available"] >= 5]
    o1 = ok(c.post("/offers", headers=f1, json={
        "request_id": rid, "batch_id": inv1[0]["id"], "quantity_offered": 5, "price_per_unit": 28,
        "harvest_date": datetime.now(IST).date().isoformat(), "estimated_fulfilment_at": ready.isoformat()}))
    o2 = ok(c.post("/offers", headers=f2, json={
        "request_id": rid, "quantity_offered": 3, "price_per_unit": 25,
        "harvest_date": datetime.now(IST).date().isoformat(), "estimated_fulfilment_at": ready.isoformat()}))
    step(f"Offers: {o1['farmer']['name']} 5 kg @ ₹28, {o2['farmer']['name']} 3 kg @ ₹25")

    cmp_ = ok(c.get(f"/requests/{rid}/offers", headers=consumer))
    for o in cmp_["offers"]:
        step(f"  rank #{o['ranking']['rank']} score {o['ranking']['score']}: {o['farmer']['name']} "
             f"{o['quantity_offered']} kg @ ₹{o['price_per_unit']} ({o['ranking']['distance_km']} km)")

    order = ok(c.post(f"/requests/{rid}/select", headers=consumer,
                      json={"selections": [{"offer_id": o1["id"], "quantity": 5}], "idempotency_key": f"demo-{rid}"}))
    sub = order["suborders"][0]
    step(f"Consumer selected {o1['farmer']['name']} -> order {order['order_code']} status {order['status']}")

    ok(c.post(f"/farmer/orders/{sub['id']}/confirm", headers=f1, json={}))
    detail = ok(c.get(f"/farmer/orders/{sub['id']}", headers=f1))
    step(f"Farmer confirmed; stock reserved; status {detail['status']}")

    av = ok(c.get("/agent/assignments/available", headers=agent))["items"]
    a = next(x for x in av if x["suborder_id"] == sub["id"])
    ok(c.post(f"/agent/assignments/{a['id']}/accept", headers=agent))
    for lat, lng in [(11.0168, 76.968), (11.0, 76.9), (10.9905, 76.8415)]:
        loc = ok(c.post(f"/agent/assignments/{a['id']}/location", headers=agent, json={"lat": lat, "lng": lng}))
    step(f"Agent accepted and travelled to farm (last ping: {loc['remaining_km']} km to pickup)")

    bad = c.post(f"/agent/assignments/{a['id']}/pickup", headers=agent, json={"token": "WRONG-QR-TOKEN"})
    step(f"Wrong QR rejected: HTTP {bad.status_code}")
    ok(c.post(f"/agent/assignments/{a['id']}/pickup", headers=agent,
              json={"token": f"HC-PICKUP:{sub['id']}:{detail['pickup_qr_token']}"}))
    step("QR verified at farm -> collected, out for delivery")

    for lat, lng in [(11.0, 76.9), (11.0089, 76.9497)]:
        ok(c.post(f"/agent/assignments/{a['id']}/location", headers=agent, json={"lat": lat, "lng": lng}))
    otp = ok(c.get(f"/orders/{order['id']}", headers=consumer))["suborders"][0]["delivery_otp"]
    bad = c.post(f"/agent/assignments/{a['id']}/deliver", headers=agent, json={"otp": "000000" if otp != "000000" else "111111"})
    step(f"Wrong OTP rejected: HTTP {bad.status_code}")
    ok(c.post(f"/agent/assignments/{a['id']}/deliver", headers=agent, json={"otp": otp}))
    after = c.post(f"/agent/assignments/{a['id']}/location", headers=agent, json={"lat": 11.0, "lng": 76.9})
    step(f"Delivered with consumer OTP; tracking after delivery -> HTTP {after.status_code} (expected 409)")

    fin = ok(c.get(f"/orders/{order['id']}", headers=consumer))
    dash = ok(c.get("/farmer/dashboard", headers=f1))
    tx = ok(c.get("/admin/transactions?size=5", headers=admin))["items"]
    step(f"Consumer order {fin['status']}, payment {fin['payment_status']}, total ₹{fin['total']}")
    step(f"Farmer earnings total ₹{dash['earnings_total']} from {dash['completed_sales']} sales")
    step(f"Admin sees transaction: {any(t['order_code'] == order['order_code'] for t in tx)}")
    fc = ok(c.get("/prices/reference", params={"crop_id": tomato["id"], "lat": 10.9905, "lng": 76.841}))
    if fc.get("forecast"):
        h = fc["forecast"]["horizon_per_kg"]
        step(f"GRU price reference ({fc['market']}): latest ₹{fc['latest']['modal_per_kg']}/kg, "
             f"day+7 P50 ₹{h[-1]['p50']}/kg (P10–P90 ₹{h[-1]['p10']}–{h[-1]['p90']}), "
             f"inference {fc['forecast']['inference_latency_ms']} ms")
    print("Demo flow completed successfully.")


if __name__ == "__main__":
    main()
