from datetime import timedelta

from sqlalchemy import select

from app.database import utcnow
from app.models import GroupPurchase, InventoryBatch, Order
from app.services.sweeper import sweep
from conftest import CONSUMER


def _group_body(world, **kw):
    now = utcnow()
    body = {"title": "R.S. Puram tomato group", "crop_id": world.crops["Tomato"], "neighbourhood": "R.S. Puram",
            "lat": CONSUMER[0], "lng": CONSUMER[1], "join_radius_km": 3, "farmer_radius_km": 30,
            "min_participants": 3, "min_total_quantity": 10,
            "join_deadline": (now + timedelta(hours=6)).isoformat(),
            "offer_deadline": (now + timedelta(hours=20)).isoformat(),
            "fulfilment_date": (world.tomorrow() + timedelta(days=1)).isoformat(),
            "window_start": "07:00", "window_end": "10:00",
            "my_quantity": 4, "my_max_price": 30, "address_line": "1 Creator St"}
    body.update(kw)
    return body


def _join(consumer, gid, qty, max_price, lat=CONSUMER[0] + 0.005, lng=CONSUMER[1]):
    return consumer.post(f"/api/groups/{gid}/join", {"quantity": qty, "max_price_per_unit": max_price,
                                                     "address_line": "Nearby street", "lat": lat, "lng": lng})


def _group_offer(world, farmer, gid, qty, price, batch_id=None):
    return farmer.post("/api/offers", {"group_id": gid, "quantity_offered": qty, "price_per_unit": price,
                                       "harvest_date": world.tomorrow().isoformat(),
                                       "estimated_fulfilment_at": (utcnow() + timedelta(hours=30)).isoformat(),
                                       "batch_id": batch_id})


def test_group_purchase_end_to_end(world, db):
    creator = world.register_consumer("Priya N")
    c2 = world.register_consumer("Arun V")
    c3 = world.register_consumer("Meena J")
    far = world.register_consumer("Far Away")
    farmer = world.register_farmer()
    batch = world.add_batch(farmer, qty=50, price=24)

    g = creator.post("/api/groups", _group_body(world))
    assert g.status_code == 201, g.text
    g = g.json()
    gid = g["id"]
    assert g["status"] == "collecting" and g["participant_count"] == 1 and g["is_creator"] is True

    assert _join(c2, gid, 4, 28).status_code == 200
    assert _join(far, gid, 4, 40, lat=11.10, lng=76.95).status_code == 422  # ~10 km away
    j = _join(c3, gid, 3, 20)  # low price ceiling
    assert j.status_code == 200 and j.json()["participant_count"] == 3 and j.json()["total_quantity"] == 11
    assert j.json()["minimums_met"] is True
    near = c2.get("/api/groups", params={"lat": CONSUMER[0], "lng": CONSUMER[1]}).json()
    assert near[0]["id"] == gid and near[0]["can_join"] is True

    # only the coordinator may close joining / award
    assert c2.post(f"/api/groups/{gid}/close-joining").status_code == 403
    closed = creator.post(f"/api/groups/{gid}/close-joining")
    assert closed.status_code == 200 and closed.json()["status"] == "offers_open"
    assert any(n["kind"] == "group_demand" for n in farmer.get("/api/notifications").json()["items"])
    assert _join(far, gid, 1, 40).status_code == 409  # joining closed
    assert any(x["id"] == gid for x in farmer.get("/api/farmer/groups").json())

    # farmer offers 25/kg for the full quantity
    off = _group_offer(world, farmer, gid, 12, 25, batch_id=batch["id"])
    assert off.status_code == 422  # more than the aggregated quantity
    off = _group_offer(world, farmer, gid, 11, 25, batch_id=batch["id"])
    assert off.status_code == 201, off.text
    oid = off.json()["id"]
    detail = creator.get(f"/api/groups/{gid}").json()
    assert detail["offers"][0]["id"] == oid and detail["best_offer_price"] == 25

    assert c2.post(f"/api/groups/{gid}/award", {"offer_ids": [oid]}).status_code == 403
    aw = creator.post(f"/api/groups/{gid}/award", {"offer_ids": [oid]})
    assert aw.status_code == 201, aw.text
    aw = aw.json()
    assert aw["group"]["status"] == "awarded" and len(aw["orders_created"]) == 2

    orders = db.scalars(select(Order).where(Order.group_id == gid)).all()
    assert {o.consumer_id for o in orders} == {creator.id, c2.id}  # separate order per participant
    for o in orders:
        assert len(o.suborders) == 1 and o.suborders[0].items[0].price_per_unit == 25
        assert o.suborders[0].status == "farmer_confirmation_pending"
    assert {o.goods_total for o in orders} == {100}
    # c3's max price (20) < 25 -> unallocated, no order, not charged
    c3_view = c3.get(f"/api/groups/{gid}").json()["my_participation"]
    assert c3_view["status"] == "unallocated" and c3_view["quantity_allocated"] == 0
    assert c3.get("/api/orders").json()["total"] == 0
    assert any(n["kind"] == "group_unallocated" for n in c3.get("/api/notifications").json()["items"])
    assert c2.get(f"/api/groups/{gid}").json()["my_participation"]["status"] == "allocated"

    # farmer confirms each participant's order from the batch
    for o in orders:
        r = farmer.post(f"/api/farmer/orders/{o.suborders[0].id}/confirm", {})
        assert r.status_code == 200, r.text
    db.expire_all()
    assert db.get(InventoryBatch, batch["id"]).quantity_reserved == 8


def test_group_minimums_not_met_fails(world, db):
    creator = world.register_consumer()
    c2 = world.register_consumer("Arun V")
    gid = creator.post("/api/groups", _group_body(world)).json()["id"]
    _join(c2, gid, 2, 30)
    r = creator.post(f"/api/groups/{gid}/close-joining")
    assert r.status_code == 200 and r.json()["status"] == "failed"
    assert any(n["kind"] == "group_update" for n in c2.get("/api/notifications").json()["items"])
    farmer = world.register_farmer()
    assert _group_offer(world, farmer, gid, 5, 20).status_code == 409


def test_group_sweeper_closes_after_deadline(world, db):
    creator = world.register_consumer()
    c2 = world.register_consumer("Arun V")
    gid = creator.post("/api/groups", _group_body(world, min_participants=2, min_total_quantity=5)).json()["id"]
    _join(c2, gid, 3, 30)
    g = db.get(GroupPurchase, gid)
    g.join_deadline = utcnow() - timedelta(minutes=1)
    db.commit()
    assert sweep(db)["groups_closed"] == 1
    db.expire_all()
    assert db.get(GroupPurchase, gid).status == "offers_open"
    g = db.get(GroupPurchase, gid)
    g.offer_deadline = utcnow() - timedelta(minutes=1)
    db.commit()
    sweep(db)
    db.expire_all()
    assert db.get(GroupPurchase, gid).status == "failed"


def test_group_validation_and_leave(world):
    creator = world.register_consumer()
    bad = _group_body(world, offer_deadline=(utcnow() + timedelta(hours=1)).isoformat())
    assert creator.post("/api/groups", bad).status_code == 422  # offer deadline before join deadline
    past = _group_body(world, join_deadline=(utcnow() - timedelta(hours=1)).isoformat())
    assert creator.post("/api/groups", past).status_code == 422
    gid = creator.post("/api/groups", _group_body(world)).json()["id"]
    c2 = world.register_consumer("Arun V")
    assert c2.post(f"/api/groups/{gid}/leave").status_code == 404
    _join(c2, gid, 2, 30)
    left = c2.post(f"/api/groups/{gid}/leave")
    assert left.status_code == 200 and left.json()["participant_count"] == 1
    assert len(c2.get("/api/groups/mine").json()) == 1
