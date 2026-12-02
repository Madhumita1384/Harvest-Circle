import random
from datetime import timedelta

import pytest

from app.services.geo import bounding_box, eta_minutes, haversine_km, valid_coords
from app.services.matching import eligible_farmers, farmer_reliability
from app.utils import today_ist
from conftest import CONSUMER, FARM

COIMBATORE = (11.0168, 76.9558)
MADURAI = (9.9252, 78.1198)


def test_haversine_sanity():
    d = haversine_km(*COIMBATORE, *MADURAI)  # city centres; great-circle distance is ~176 km
    assert 160 <= d <= 180
    assert haversine_km(*COIMBATORE, *COIMBATORE) == 0
    assert haversine_km(*COIMBATORE, *MADURAI) == pytest.approx(haversine_km(*MADURAI, *COIMBATORE))
    # one degree of latitude ~ 111 km
    assert haversine_km(10, 77, 11, 77) == pytest.approx(111.2, abs=0.3)


@pytest.mark.parametrize("radius", [1, 5, 25, 100])
def test_bounding_box_contains_radius(radius):
    lat, lng = COIMBATORE
    lo_lat, hi_lat, lo_lng, hi_lng = bounding_box(lat, lng, radius)
    rnd = random.Random(42)
    for _ in range(2000):
        p = (lat + rnd.uniform(-2, 2) * radius / 111, lng + rnd.uniform(-2, 2) * radius / 109)
        if haversine_km(lat, lng, *p) <= radius:
            assert lo_lat <= p[0] <= hi_lat and lo_lng <= p[1] <= hi_lng, p
    # the box is not absurdly large: its corners are outside the circle
    assert haversine_km(lat, lng, hi_lat, hi_lng) > radius


def test_eta_and_coords():
    assert eta_minutes(0) == 5
    assert eta_minutes(22) == round(22 * 1.3 / 22 * 60)
    assert valid_coords(11, 77) and not valid_coords(91, 0) and not valid_coords(0, 181)


def test_nearby_farmers_filter_by_radius(world, client):
    near = world.register_farmer("Near N")  # ~12 km
    world.register_farmer("Madurai M", lat=MADURAI[0], lng=MADURAI[1])
    world.add_batch(near, crop="Tomato")
    world.declare_crop(near, "Onion")
    r = client.get("/api/farmers/nearby", params={"lat": CONSUMER[0], "lng": CONSUMER[1], "radius_km": 25})
    assert r.status_code == 200
    rows = r.json()
    assert [x["id"] for x in rows] == [near.id]
    assert 10 < rows[0]["distance_km"] < 15 and rows[0]["crops_listed"] == ["Tomato"]
    assert rows[0]["crops_grown"] == ["Onion"]
    assert "lat" not in rows[0] and "phone" not in rows[0]
    wide = client.get("/api/farmers/nearby", params={"lat": CONSUMER[0], "lng": CONSUMER[1],
                                                     "radius_km": 100}).json()
    assert len(wide) == 1  # Madurai is ~165 km
    tiny = client.get("/api/farmers/nearby", params={"lat": CONSUMER[0], "lng": CONSUMER[1],
                                                     "radius_km": 5}).json()
    assert tiny == []
    by_crop = client.get("/api/farmers/nearby", params={"lat": CONSUMER[0], "lng": CONSUMER[1],
                                                        "crop_id": world.crops["Brinjal"]}).json()
    assert by_crop == []
    onion = client.get("/api/farmers/nearby", params={"lat": CONSUMER[0], "lng": CONSUMER[1],
                                                      "crop_id": world.crops["Onion"]}).json()
    assert len(onion) == 1
    prof = client.get(f"/api/farmers/{near.id}").json()
    assert prof["reliability"]["score"] > 0 and len(prof["listings"]) == 1


def test_eligibility_rules(world, db):
    tomorrow = today_ist() + timedelta(days=1)
    stock = world.register_farmer("Stock S")
    world.add_batch(stock, qty=3)
    declared = world.register_farmer("Declared D")
    world.declare_crop(declared, capacity=100)
    slow = world.register_farmer("Slow S")
    world.declare_crop(slow, lead=96)  # needs 4 days -> cannot make tomorrow
    world.register_farmer("Nothing N")
    consumer = world.register_consumer()
    res = eligible_farmers(db, world.crops["Tomato"], 10, *CONSUMER, 25, tomorrow, allow_partial=True)
    ids = {e.farmer_id: e for e in res}
    assert set(ids) == {stock.id, declared.id}
    assert ids[stock.id].can_cover_full is False and ids[stock.id].stock_available == 3
    assert ids[declared.id].can_cover_full is True
    strict = eligible_farmers(db, world.crops["Tomato"], 10, *CONSUMER, 25, tomorrow, allow_partial=False)
    assert {e.farmer_id for e in strict} == {declared.id}
    # the consumer never matches with themselves and deactivated farmers are excluded
    world.admin().post(f"/api/admin/users/{declared.id}/deactivate", {"reason": "test"})
    db.expire_all()
    res = eligible_farmers(db, world.crops["Tomato"], 10, *CONSUMER, 25, tomorrow, allow_partial=True,
                           exclude_user=consumer.id)
    assert {e.farmer_id for e in res} == {stock.id}
    assert res[0].distance_km == pytest.approx(haversine_km(*FARM, *CONSUMER), abs=0.01)


def test_reliability_prior_for_new_farmer(world, db):
    f = world.register_farmer()
    rel = farmer_reliability(db, f.id)
    assert rel["is_new"] is True and rel["completed_orders"] == 0
    assert rel["score"] == pytest.approx(0.6 * 0.8 + 0.4 * 0.8)
