from datetime import timedelta

import pytest
from sqlalchemy import select

from app.database import utcnow
from app.models import InventoryBatch, InventoryReservation, Order, SellerOrder
from app.services import inventory
from app.services.inventory import InsufficientStock
from app.services.sweeper import sweep
from conftest import CONSUMER, SessionLocal


def _batch(db, batch_id) -> InventoryBatch:
    b = db.get(InventoryBatch, batch_id)
    db.refresh(b)
    return b


def test_farmer_creates_and_lists_batch(world, client):
    f = world.register_farmer()
    b = world.add_batch(f, qty=10, price=32)
    assert b["quantity_total"] == 10 and b["quantity_available"] == 10 and b["status"] == "active"
    assert b["batch_code"].startswith("B")
    listings = client.get("/api/listings", params={"lat": CONSUMER[0], "lng": CONSUMER[1]}).json()
    assert listings["total"] == 1
    item = listings["items"][0]
    assert item["farmer"]["distance_km"] > 0 and "quantity_reserved" not in item  # public view
    assert "lat" not in item["farmer"] and "approx_lat" in item["farmer"]
    detail = client.get(f"/api/listings/{b['id']}").json()
    assert detail["farmer"]["reliability"]["is_new"] is True


def test_batch_validation(world):
    f = world.register_farmer()
    tomato = world.crops["Tomato"]
    base = {"crop_id": tomato, "quantity_total": 5, "price_per_unit": 20,
            "harvest_date": world.tomorrow().isoformat(), "valid_until": (utcnow() + timedelta(days=1)).isoformat()}
    assert f.post("/api/farmer/inventory", base).status_code == 422  # harvested but future date
    base["harvest_date"] = (world.tomorrow() - timedelta(days=1)).isoformat()
    past = {**base, "valid_until": (utcnow() - timedelta(hours=1)).isoformat()}
    assert f.post("/api/farmer/inventory", past).status_code == 422
    assert f.post("/api/farmer/inventory", {**base, "price_per_unit": 0}).status_code == 422
    assert f.post("/api/farmer/inventory", {**base, "crop_id": 9999}).status_code == 404
    onion_variety = world.crops["Onion"]  # variety ids == crop ids in the seed (one variety per crop)
    assert f.post("/api/farmer/inventory", {**base, "variety_id": onion_variety}).status_code == 422


def test_batch_accepts_timezone_aware_datetimes(world):
    """Browsers send ISO strings with 'Z'; these must not crash naive-UTC comparisons."""
    f = world.register_farmer()
    valid = (utcnow() + timedelta(days=1)).replace(microsecond=0).isoformat() + "Z"
    b = world.add_batch(f, valid_until=valid)
    assert b["valid_until"] == valid
    r = f.patch(f"/api/farmer/inventory/{b['id']}", {"valid_until": valid.replace("Z", "+05:30")})
    assert r.status_code == 200


def test_browse_filters_and_sorting(world, client):
    f1 = world.register_farmer("Murugan K")
    f2 = world.register_farmer("Far Farmer", lat=9.93, lng=78.12)  # Madurai, ~170 km away
    world.add_batch(f1, crop="Tomato", price=40)
    world.add_batch(f1, crop="Onion", price=25)
    world.add_batch(f2, crop="Tomato", price=10)
    near = client.get("/api/listings", params={"lat": CONSUMER[0], "lng": CONSUMER[1], "radius_km": 25}).json()
    assert near["total"] == 2
    by_price = client.get("/api/listings", params={"sort": "price"}).json()["items"]
    assert [i["price_per_unit"] for i in by_price] == [10, 25, 40]
    tomatoes = client.get("/api/listings", params={"crop_id": world.crops["Tomato"]}).json()
    assert tomatoes["total"] == 2
    q = client.get("/api/listings", params={"q": "oni"}).json()
    assert q["total"] == 1 and q["items"][0]["crop"]["name"] == "Onion"
    paged = client.get("/api/listings", params={"size": 1, "page": 2, "sort": "price"}).json()
    assert paged["total"] == 3 and paged["items"][0]["price_per_unit"] == 25


def test_listing_order_reserves_and_prevents_oversell(world, db):
    f = world.register_farmer()
    c1 = world.register_consumer("Priya N")
    c2 = world.register_consumer("Arun V")
    b = world.add_batch(f, qty=10, price=30)
    r1 = world.listing_order(c1, b["id"], 6)
    assert r1.status_code == 201, r1.text
    o1 = r1.json()
    assert o1["status"] == "farmer_confirmation_pending" and o1["goods_total"] == 180
    assert o1["delivery_fee"] > 0 and o1["platform_fee"] == round(180 * 0.03, 2)
    assert _batch(db, b["id"]).quantity_reserved == 6
    r2 = world.listing_order(c2, b["id"], 6)
    assert r2.status_code == 409 and "available: 4" in r2.json()["detail"]
    batch = _batch(db, b["id"])
    assert batch.quantity_reserved == 6 and batch.quantity_available == 4
    # remaining 4 can still be bought, after which the batch is sold out and leaves browse
    assert world.listing_order(c2, b["id"], 4).status_code == 201
    batch = _batch(db, b["id"])
    assert batch.quantity_reserved == 10 and batch.status == "sold_out"
    assert world.client.get("/api/listings").json()["total"] == 0
    assert world.listing_order(c2, b["id"], 1).status_code == 404
    assert db.scalar(select(InventoryReservation).where(InventoryReservation.batch_id == b["id"],
                                                       InventoryReservation.quantity > 6)) is None


def test_listing_order_rules(world):
    f = world.register_farmer()
    c = world.register_consumer()
    b = world.add_batch(f, qty=10, min_order_qty=2)
    assert world.listing_order(c, b["id"], 1).status_code == 422  # below minimum
    assert world.listing_order(c, b["id"], 2, fulfilment="self_pickup").status_code == 422
    pick = world.add_batch(f, qty=10, fulfilment_mode="farm_pickup")
    assert world.listing_order(c, pick["id"], 2).status_code == 422
    r = world.listing_order(c, pick["id"], 2, fulfilment="self_pickup")
    assert r.status_code == 201 and r.json()["delivery_fee"] == 0
    assert c.post(f"/api/listings/{b['id']}/order", {"quantity": 2}).status_code == 422  # no address
    assert world.listing_order(c, 9999, 1).status_code == 404


def test_listing_order_with_saved_address(world):
    f = world.register_farmer()
    c = world.register_consumer()
    other = world.register_consumer("Arun V")
    b = world.add_batch(f)
    addr = c.user["addresses"][0]["id"]
    r = c.post(f"/api/listings/{b['id']}/order", {"quantity": 2, "address_id": addr})
    assert r.status_code == 201 and r.json()["delivery_address"] == "12 West St, R.S. Puram"
    assert other.post(f"/api/listings/{b['id']}/order", {"quantity": 2, "address_id": addr}).status_code == 404


def test_idempotency_key_reserves_once(world, db):
    f = world.register_farmer()
    c = world.register_consumer()
    b = world.add_batch(f, qty=10)
    r1 = world.listing_order(c, b["id"], 3, idempotency_key="tap-1")
    r2 = world.listing_order(c, b["id"], 3, idempotency_key="tap-1")
    assert r1.status_code == 201 and r2.status_code == 201
    assert r1.json()["id"] == r2.json()["id"]
    assert _batch(db, b["id"]).quantity_reserved == 3
    assert len(db.scalars(select(Order)).all()) == 1


def test_farmer_decline_releases_stock(world, db):
    f = world.register_farmer()
    c = world.register_consumer()
    b = world.add_batch(f, qty=10)
    order = world.listing_order(c, b["id"], 10).json()
    assert _batch(db, b["id"]).status == "sold_out"
    sub = order["suborders"][0]["id"]
    r = f.post(f"/api/farmer/orders/{sub}/decline", {"reason": "Rain damaged the crop"})
    assert r.status_code == 200 and r.json()["status"] == "farmer_declined"
    batch = _batch(db, b["id"])
    assert batch.quantity_reserved == 0 and batch.status == "active"
    o = c.get(f"/api/orders/{order['id']}").json()
    assert o["status"] == "cancelled" and o["goods_total"] == 0
    assert o["payment_status"] == "pending" and o["refund_amount"] == 0  # nothing was ever charged
    assert any(n["kind"] == "order_declined" for n in c.get("/api/notifications").json()["items"])
    # declined twice -> conflict
    assert f.post(f"/api/farmer/orders/{sub}/decline", {"reason": "again"}).status_code == 409


def test_farmer_decline_after_confirmation_refunds(world, db):
    f = world.register_farmer()
    c = world.register_consumer()
    o = world.confirmed_listing_order(f, c, qty=4)
    before = c.get(f"/api/orders/{o['order_id']}").json()
    assert before["payment_status"] == "authorized"
    r = f.post(f"/api/farmer/orders/{o['sub_id']}/decline", {"reason": "Pests damaged the batch"})
    assert r.status_code == 200
    after = c.get(f"/api/orders/{o['order_id']}").json()
    assert after["status"] == "cancelled" and after["payment_status"] == "refunded"
    assert after["refund_amount"] == before["goods_total"] + before["delivery_fee"]
    assert _batch(db, o["batch"]["id"]).quantity_reserved == 0
    dl = world.admin().get("/api/admin/deliveries", params={"status": "cancelled"}).json()
    assert len(dl) == 1  # the open delivery job was withdrawn


def test_consumer_cancel_releases_and_refunds(world, db):
    f = world.register_farmer()
    c = world.register_consumer()
    o = world.confirmed_listing_order(f, c, qty=4)
    before = c.get(f"/api/orders/{o['order_id']}").json()
    assert before["payment_status"] == "authorized"
    r = c.post(f"/api/orders/{o['order_id']}/suborders/{o['sub_id']}/cancel", {"reason": "changed plans"})
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "cancelled" and body["payment_status"] == "refunded"
    assert body["refund_amount"] == before["goods_total"] + before["delivery_fee"]
    assert _batch(db, o["batch"]["id"]).quantity_reserved == 0


def test_update_batch_cannot_drop_below_committed(world):
    f = world.register_farmer()
    c = world.register_consumer()
    b = world.add_batch(f, qty=10)
    world.listing_order(c, b["id"], 6)
    assert f.patch(f"/api/farmer/inventory/{b['id']}", {"quantity_total": 5}).status_code == 409
    r = f.patch(f"/api/farmer/inventory/{b['id']}", {"quantity_total": 12, "price_per_unit": 35})
    assert r.status_code == 200 and r.json()["quantity_available"] == 6
    other = world.register_farmer("Lakshmi R")
    assert other.patch(f"/api/farmer/inventory/{b['id']}", {"price_per_unit": 1}).status_code == 404


def test_expired_confirm_window_is_cancelled_by_sweeper(world, db):
    f = world.register_farmer()
    c = world.register_consumer()
    b = world.add_batch(f, qty=10)
    order = world.listing_order(c, b["id"], 5).json()
    sub_id = order["suborders"][0]["id"]
    sub = db.get(SellerOrder, sub_id)
    sub.confirm_deadline = utcnow() - timedelta(minutes=1)
    db.commit()
    assert f.post(f"/api/farmer/orders/{sub_id}/confirm", {}).status_code == 409
    stats = sweep(db)  # note: no admin exists in this DB
    assert stats["orders_unconfirmed"] == 1
    db.expire_all()
    assert db.get(SellerOrder, sub_id).status == "cancelled"
    assert _batch(db, b["id"]).quantity_reserved == 0
    res = db.scalars(select(InventoryReservation)).all()
    assert [r.status for r in res] == ["released"]
    kinds = [n["kind"] for n in c.get("/api/notifications").json()["items"]]
    assert "order_unconfirmed" in kinds


# ---------- service-level atomic reservation ----------
def _fixture_suborder(db, world) -> tuple[int, int]:
    f = world.register_farmer()
    c = world.register_consumer()
    b = world.add_batch(f, qty=10)
    o = Order(order_code="HCTEST001", consumer_id=c.id, source="listing", delivery_address="x", delivery_lat=1,
              delivery_lng=1)
    db.add(o)
    db.flush()
    s = SellerOrder(order_id=o.id, farmer_id=f.id, pickup_qr_token="tok-test-0001", delivery_otp="123456")
    db.add(s)
    db.commit()
    return b["id"], s.id


def test_service_reserve_exact_remaining_then_fail(world, db):
    bid, sid = _fixture_suborder(db, world)
    r1 = inventory.reserve(db, bid, 7, sid)
    db.commit()
    assert r1.status == "held"
    with pytest.raises(InsufficientStock) as exc:
        inventory.reserve(db, bid, 3.5, sid)
    assert exc.value.status_code == 409 and "3" in exc.value.detail
    db.rollback()
    r2 = inventory.reserve(db, bid, 3, sid)  # exactly the remaining stock
    db.commit()
    b = _batch(db, bid)
    assert b.quantity_reserved == 10 and b.quantity_available == 0 and b.status == "sold_out"
    with pytest.raises(InsufficientStock):
        inventory.reserve(db, bid, 0.01, sid)
    db.rollback()
    with pytest.raises(Exception):
        inventory.reserve(db, bid, 0, sid)
    db.rollback()

    inventory.release(db, r2)
    db.commit()
    b = _batch(db, bid)
    assert b.quantity_reserved == 7 and b.status == "active" and r2.status == "released"
    inventory.release(db, r2)  # idempotent
    db.commit()
    assert _batch(db, bid).quantity_reserved == 7

    inventory.commit(db, r1)
    db.commit()
    b = _batch(db, bid)
    assert (b.quantity_reserved, b.quantity_sold, b.quantity_available) == (0, 7, 3)
    assert r1.status == "committed"
    inventory.commit(db, r1)  # idempotent
    inventory.release(db, r1)  # committed stock is not released
    db.commit()
    b = _batch(db, bid)
    assert (b.quantity_reserved, b.quantity_sold) == (0, 7)


def test_service_reserve_respects_status_and_validity(world, db):
    bid, sid = _fixture_suborder(db, world)
    b = db.get(InventoryBatch, bid)
    b.status = "paused"
    db.commit()
    with pytest.raises(InsufficientStock):
        inventory.reserve(db, bid, 1, sid)
    db.rollback()
    b = db.get(InventoryBatch, bid)
    b.status, b.valid_until = "active", utcnow() - timedelta(minutes=1)
    db.commit()
    with pytest.raises(InsufficientStock):
        inventory.reserve(db, bid, 1, sid)
    db.rollback()


def test_concurrent_sessions_cannot_oversell(world, db):
    """Eight threads with independent sessions race for 3 kg each of a 10 kg batch: exactly 3 may win."""
    import threading
    bid, sid = _fixture_suborder(db, world)
    results: list[str] = []
    lock = threading.Lock()
    start = threading.Barrier(8)

    def buyer():
        s = SessionLocal()
        try:
            start.wait()
            inventory.reserve(s, bid, 3, sid)
            s.commit()
            out = "ok"
        except InsufficientStock:
            s.rollback()
            out = "409"
        finally:
            s.close()
        with lock:
            results.append(out)

    threads = [threading.Thread(target=buyer) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(60)
    assert sorted(results) == ["409"] * 5 + ["ok"] * 3
    b = _batch(db, bid)
    assert b.quantity_reserved == 9 and b.quantity_available == 1


def test_db_check_constraint_blocks_oversell(world, db):
    from sqlalchemy.exc import IntegrityError
    bid, _ = _fixture_suborder(db, world)
    b = db.get(InventoryBatch, bid)
    b.quantity_reserved = 11
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_sweeper_expires_listings(world, db):
    f = world.register_farmer()
    b = world.add_batch(f)
    batch = db.get(InventoryBatch, b["id"])
    batch.valid_until = utcnow() - timedelta(minutes=1)
    db.commit()
    assert sweep(db)["listings_expired"] == 1
    assert _batch(db, b["id"]).status == "expired"
    assert world.client.get("/api/listings").json()["total"] == 0
