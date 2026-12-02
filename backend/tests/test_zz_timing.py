"""Server-side latency of key endpoints, read from the X-Response-Time-ms header (measured by the app's
timing middleware). Results are collected into LATENCIES and written to tests/RESULTS.md by conftest."""
from statistics import median

import pytest

from conftest import CONSUMER, FARM2, LATENCIES

N = 9


def _ms(r) -> float:
    assert r.status_code < 300, r.text
    return float(r.headers["X-Response-Time-ms"])


@pytest.mark.real_bcrypt
def test_measure_key_endpoint_latency(world, client):
    farmers = [world.register_farmer("Murugan K"), world.register_farmer("Lakshmi R", lat=FARM2[0], lng=FARM2[1]),
               world.register_farmer("Selvaraj P", lat=10.95, lng=76.90)]
    for i, f in enumerate(farmers):
        for crop in ("Tomato", "Onion", "Brinjal"):
            world.add_batch(f, crop=crop, qty=50, price=20 + i)
    consumer = world.register_consumer()

    login = [_ms(client.post("/api/auth/login", json={"identifier": consumer.user["phone"],
                                                      "password": "Secret123"})) for _ in range(N)]
    browse = [_ms(client.get("/api/listings", params={"lat": CONSUMER[0], "lng": CONSUMER[1], "radius_km": 25}))
              for _ in range(N)]
    create = []
    rids = []
    for i in range(N):
        r = world.create_request(consumer, qty=5 + i)  # distinct quantities avoid the double-submit guard
        create.append(_ms(r))
        rids.append(r.json()["request"]["id"])
    rid = rids[0]
    for i, f in enumerate(farmers):
        assert f.post("/api/offers", world.offer_body(rid, 5, 30 - i)).status_code == 201
    compare = []
    for _ in range(N):
        r = consumer.get(f"/api/requests/{rid}/offers")
        assert len(r.json()["offers"]) == 3
        compare.append(_ms(r))

    LATENCIES.update({
        "POST /api/auth/login": login,
        "GET /api/listings (9 listings, radius 25 km)": browse,
        "POST /api/requests (matching + notifications, 3 farmers)": create,
        "GET /api/requests/{id}/offers (3 ranked offers)": compare,
    })
    for samples in LATENCIES.values():
        assert median(samples) < 5000
