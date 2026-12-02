from datetime import timedelta

from app.database import utcnow
from app.models import DemandRequest, Offer, SellerOrder
from app.services.sweeper import sweep


def test_sweep_noop_on_empty_db(client, db):
    assert sweep(db) == {"offers_expired": 0, "listings_expired": 0, "orders_unconfirmed": 0,
                         "requests_expired": 0, "unanswered_alerts": 0, "groups_closed": 0, "late_alerts": 0}


def test_offer_expiry_reopens_request(world, db):
    f = world.register_farmer()
    world.declare_crop(f)
    c = world.register_consumer()
    rid = world.create_request(c).json()["request"]["id"]
    oid = f.post("/api/offers", world.offer_body(rid, 5, 30)).json()["id"]
    db.get(Offer, oid).expires_at = utcnow() - timedelta(seconds=1)
    db.commit()
    stats = sweep(db)
    assert stats["offers_expired"] == 1
    db.expire_all()
    assert db.get(Offer, oid).status == "expired"
    assert db.get(DemandRequest, rid).status == "open"
    assert any(n["kind"] == "offer_expired" for n in f.get("/api/notifications").json()["items"])


def test_unanswered_request_alert_sent_once(world, db):
    c = world.register_consumer()
    rid = world.create_request(c, crop="Carrot").json()["request"]["id"]
    db.get(DemandRequest, rid).created_at = utcnow() - timedelta(hours=4)
    db.commit()
    assert sweep(db)["unanswered_alerts"] == 1
    assert sweep(db)["unanswered_alerts"] == 0
    assert any(n["kind"] == "request_unanswered" for n in c.get("/api/notifications").json()["items"])


def test_unconfirmed_request_order_reopens_request(world, db):
    world.admin()
    f = world.register_farmer()
    world.add_batch(f)
    c = world.register_consumer()
    rid = world.create_request(c).json()["request"]["id"]
    oid = f.post("/api/offers", world.offer_body(rid, 5, 30)).json()["id"]
    order = c.post(f"/api/requests/{rid}/select", {"selections": [{"offer_id": oid, "quantity": 5}]}).json()
    sub_id = order["suborders"][0]["id"]
    db.get(SellerOrder, sub_id).confirm_deadline = utcnow() - timedelta(seconds=1)
    db.commit()
    assert sweep(db)["orders_unconfirmed"] == 1
    db.expire_all()
    assert db.get(SellerOrder, sub_id).status == "cancelled"
    assert db.get(Offer, oid).status == "rejected"
    assert db.get(DemandRequest, rid).status == "open"
    o = c.get(f"/api/orders/{order['id']}").json()
    assert o["status"] == "cancelled" and o["payment_status"] == "pending"  # nothing was charged
