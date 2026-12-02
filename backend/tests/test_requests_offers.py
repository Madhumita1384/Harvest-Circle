"""Mechanism A: consumer request -> farmer offers -> ranked comparison -> selection -> farmer confirmation
-> delivery (agent, QR pickup, OTP hand-over) -> payment, earnings, audit trail."""
from datetime import datetime, time, timedelta

from sqlalchemy import select

from app.database import utcnow
from app.models import DemandRequest, InventoryBatch, Offer, OrderStatusEvent
from app.utils import today_ist
from conftest import FARM2


def _kinds(actor):
    return [n["kind"] for n in actor.get("/api/notifications", params={"size": 100}).json()["items"]]


def test_full_request_flow(world, db):
    # --- actors: two nearby farmers, one consumer, one approved online agent, one admin
    f1 = world.register_farmer("Murugan K", land=2.0)
    f2 = world.register_farmer("Lakshmi R", lat=FARM2[0], lng=FARM2[1], land=8.0)
    world.declare_crop(f1, "Tomato")
    b2 = world.add_batch(f2, qty=20, price=28)  # f2 qualifies through harvested stock
    b1 = world.add_batch(f1, qty=8, price=30, listed=False)
    consumer = world.register_consumer()
    agent = world.approved_agent()
    admin = world.admin()

    # --- consumer posts the request: 5 kg tomatoes tomorrow 16:00-18:00 IST
    r = world.create_request(consumer, qty=5, budget_per_unit=35)
    assert r.status_code == 201, r.text
    body = r.json()
    req = body["request"]
    rid = req["id"]
    assert body["eligible_farmers"] == 2 and "no_match" not in body
    assert req["status"] == "open" and req["window_start"] == "16:00:00" and req["window_end"] == "18:00:00"
    # deadline = tomorrow 18:00 IST = 12:30 UTC
    assert req["expires_at"] == datetime.combine(world.tomorrow(), time(12, 30)).isoformat() + "Z"
    assert "new_request" in _kinds(f1) and "new_request" in _kinds(f2)
    assert any(x["id"] == rid for x in f1.get("/api/farmer/requests").json())

    # --- both farmers offer
    o1 = f1.post("/api/offers", world.offer_body(rid, 5, 32, batch_id=b1["id"]))
    o2 = f2.post("/api/offers", world.offer_body(rid, 4, 27, batch_id=b2["id"], note="Fresh, picked today"))
    assert o1.status_code == 201 and o2.status_code == 201, (o1.text, o2.text)
    o1, o2 = o1.json(), o2.json()
    assert "new_offer" in _kinds(consumer)
    assert consumer.get(f"/api/requests/{rid}").json()["status"] == "offers_received"

    # --- comparison: both ranked with explainable factors
    cmp = consumer.get(f"/api/requests/{rid}/offers")
    assert cmp.status_code == 200
    cmp = cmp.json()
    assert len(cmp["offers"]) == 2 and cmp["ranking_explanation"]
    assert [x["ranking"]["rank"] for x in cmp["offers"]] == [1, 2]
    for x in cmp["offers"]:
        rk = x["ranking"]
        assert set(rk["factors"]) == {"price", "distance", "quantity", "time", "reliability", "smallholder"}
        assert 0 <= rk["score"] <= 100 and rk["meets_deadline"] is True
        assert all(0 <= v <= 1 for v in rk["factors"].values())
    by_id = {x["id"]: x["ranking"] for x in cmp["offers"]}
    assert by_id[o2["id"]]["factors"]["price"] == 1.0 and by_id[o1["id"]]["factors"]["price"] == 0.0
    assert by_id[o1["id"]]["factors"]["quantity"] == 1.0 and by_id[o2["id"]]["factors"]["quantity"] == 0.8
    assert by_id[o1["id"]]["factors"]["smallholder"] == 1.0 and by_id[o2["id"]]["factors"]["smallholder"] == 0.0
    assert cmp["offers"][0]["farmer"]["distance_km"] > 0

    # --- invalid selections
    too_much = consumer.post(f"/api/requests/{rid}/select",
                             {"selections": [{"offer_id": o2["id"], "quantity": 4.5}]})
    assert too_much.status_code == 422  # more than offered
    over_need = consumer.post(f"/api/requests/{rid}/select",
                              {"selections": [{"offer_id": o1["id"], "quantity": 5},
                                              {"offer_id": o2["id"], "quantity": 1}]})
    assert over_need.status_code == 422  # more than requested

    # --- consumer selects farmer 1
    sel = consumer.post(f"/api/requests/{rid}/select",
                        {"selections": [{"offer_id": o1["id"], "quantity": 5}], "idempotency_key": "sel-1"})
    assert sel.status_code == 201, sel.text
    order = sel.json()
    oid = order["id"]
    sub_id = order["suborders"][0]["id"]
    assert order["status"] == "farmer_confirmation_pending" and order["source"] == "request"
    assert order["goods_total"] == 160
    again = consumer.post(f"/api/requests/{rid}/select",
                          {"selections": [{"offer_id": o1["id"], "quantity": 5}], "idempotency_key": "sel-1"})
    assert again.json()["id"] == oid
    rq = consumer.get(f"/api/requests/{rid}").json()
    assert rq["status"] == "offer_selected" and rq["quantity_confirmed"] == 0  # NOT fulfilled yet
    assert db.get(InventoryBatch, b1["id"]).quantity_reserved == 0  # nothing reserved before confirmation
    assert "delivery_otp" not in consumer.get(f"/api/orders/{oid}").json()["suborders"][0]
    assert "order_pending" in _kinds(f1)

    # --- farmer confirms with a batch -> stock reserved, request fulfilled, delivery opened
    wrong_batch = f1.post(f"/api/farmer/orders/{sub_id}/confirm", {"batch_id": b2["id"]})
    assert wrong_batch.status_code == 422  # someone else's batch
    conf = f1.post(f"/api/farmer/orders/{sub_id}/confirm", {"batch_id": b1["id"]})
    assert conf.status_code == 200, conf.text
    assert conf.json()["status"] == "confirmed" and conf.json()["pickup_qr_token"]
    assert f1.post(f"/api/farmer/orders/{sub_id}/confirm", {"batch_id": b1["id"]}).status_code == 409
    db.expire_all()
    assert db.get(InventoryBatch, b1["id"]).quantity_reserved == 5
    rq = consumer.get(f"/api/requests/{rid}").json()
    assert rq["status"] == "fulfilled" and rq["quantity_confirmed"] == 5
    co = consumer.get(f"/api/orders/{oid}").json()
    assert co["status"] == "confirmed" and co["payment_status"] == "authorized"
    otp = co["suborders"][0]["delivery_otp"]
    assert len(otp) == 6
    assert db.get(Offer, o2["id"]).status == "submitted"

    # --- agent discovers, accepts, tracks
    assert "assignment_available" in _kinds(agent)
    avail = agent.get("/api/agent/assignments/available").json()
    assert avail["online"] is True and len(avail["items"]) == 1
    a = avail["items"][0]
    aid = a["id"]
    assert a["suborder_id"] == sub_id and "detail" not in a and "pickup" not in a  # coarse until accepted
    assert a["distance_to_pickup_km"] < 30
    acc = agent.post(f"/api/agent/assignments/{aid}/accept")
    assert acc.status_code == 200 and acc.json()["status"] == "accepted" and "pickup" in acc.json()
    assert consumer.get(f"/api/orders/{oid}").json()["status"] == "agent_assigned"
    loc = agent.post(f"/api/agent/assignments/{aid}/location", {"lat": 11.0, "lng": 76.9, "accuracy_m": 8})
    assert loc.status_code == 200 and loc.json()["phase"] == "to_pickup" and loc.json()["eta_min"] >= 5
    tr = consumer.get(f"/api/orders/{oid}/tracking/{sub_id}").json()
    assert tr["tracking_active"] is True and tr["agent"]["lat"] == 11.0

    # --- pickup with wrong QR, wrong suborder payload, then correct full QR payload
    assert agent.post(f"/api/agent/assignments/{aid}/pickup", {"token": "definitely-wrong"}).status_code == 400
    token = f1.get(f"/api/farmer/orders/{sub_id}").json()["pickup_qr_token"]
    bad_payload = f"HC-PICKUP:{sub_id + 99}:{token}"
    assert agent.post(f"/api/agent/assignments/{aid}/pickup", {"token": bad_payload}).status_code == 400
    qr = f1.get(f"/api/farmer/orders/{sub_id}/qr.png")
    assert qr.status_code == 200 and qr.headers["content-type"] == "image/png" and qr.content[:4] == b"\x89PNG"
    pk = agent.post(f"/api/agent/assignments/{aid}/pickup", {"token": f"HC-PICKUP:{sub_id}:{token}"})
    assert pk.status_code == 200, pk.text
    assert pk.json()["status"] == "in_transit"
    assert consumer.get(f"/api/orders/{oid}").json()["status"] == "out_for_delivery"
    db.expire_all()
    b = db.get(InventoryBatch, b1["id"])
    assert (b.quantity_reserved, b.quantity_sold) == (0, 5)
    assert "pickup_qr_token" not in f1.get(f"/api/farmer/orders/{sub_id}").json()  # no longer exposed
    assert f1.get(f"/api/farmer/orders/{sub_id}/qr.png").status_code == 409

    # --- wrong OTP counted, then the right one
    wrong = "000000" if otp != "000000" else "111111"
    w = agent.post(f"/api/agent/assignments/{aid}/deliver", {"otp": wrong})
    assert w.status_code == 400 and "4 attempt" in w.json()["detail"]
    detail = admin.get(f"/api/orders/{oid}").json()
    assert detail["status"] == "out_for_delivery"
    from app.models import SellerOrder
    db.expire_all()
    assert db.get(SellerOrder, sub_id).otp_attempts == 1
    ok = agent.post(f"/api/agent/assignments/{aid}/deliver", {"otp": otp})
    assert ok.status_code == 200 and ok.json()["status"] == "delivered"
    co = consumer.get(f"/api/orders/{oid}").json()
    assert co["status"] == "delivered" and co["payment_status"] == "paid"
    assert "delivery_otp" not in co["suborders"][0]
    # tracking stops
    assert agent.post(f"/api/agent/assignments/{aid}/location", {"lat": 11.0, "lng": 76.9}).status_code == 409
    assert consumer.get(f"/api/orders/{oid}/tracking/{sub_id}").json()["tracking_active"] is False

    # --- downstream views
    dash = f1.get("/api/farmer/dashboard").json()
    assert dash["earnings_total"] == 160 and dash["completed_sales"] == 1
    assert dash["reliability"]["completed_orders"] == 1
    earn = agent.get("/api/agent/earnings").json()
    assert earn["completed_deliveries"] == 1 and earn["total_earnings"] == a["agent_fee"]
    tx = admin.get("/api/admin/transactions").json()
    row = next(t for t in tx["items"] if t["suborder_id"] == sub_id)
    assert row["status"] == "delivered" and row["payment_status"] == "paid" and row["agent"] == "Ravi D"
    assert row["goods_total"] == 160
    cd = consumer.get("/api/consumer/dashboard").json()
    assert cd["delivered_orders"] == 1 and cd["total_spent"] == co["total"]

    # --- audit trail
    events = db.scalars(select(OrderStatusEvent).where(OrderStatusEvent.suborder_id == sub_id)
                        .order_by(OrderStatusEvent.id)).all()
    assert [e.to_status for e in events] == ["farmer_confirmation_pending", "confirmed", "agent_assigned",
                                             "collected", "out_for_delivery", "delivered"]
    assert {e.actor_role for e in events} == {"consumer", "farmer", "agent"}
    timeline = consumer.get(f"/api/orders/{oid}").json()["events"]
    assert timeline[-1]["to"] == "delivered"


def test_offer_validation_rules(world, db):
    f = world.register_farmer()
    world.declare_crop(f)
    b = world.add_batch(f, qty=3)
    c = world.register_consumer()
    rid = world.create_request(c, qty=5).json()["request"]["id"]
    late = world.offer_body(rid, 5, 30, estimated_fulfilment_at=datetime.combine(
        world.tomorrow(), time(13, 0)).isoformat())  # 18:30 IST > 18:00 IST deadline
    assert f.post("/api/offers", late).status_code == 422
    assert f.post("/api/offers", world.offer_body(rid, 6, 30)).status_code == 422  # more than requested
    assert f.post("/api/offers", world.offer_body(rid, 4, 30, batch_id=b["id"])).status_code == 409  # batch too small
    assert f.post("/api/offers", world.offer_body(rid, 4, 30, expires_at=(utcnow() - timedelta(minutes=1))
                                                  .isoformat())).status_code == 422
    assert f.post("/api/offers", {**world.offer_body(rid, 4, 30), "group_id": 1}).status_code == 422
    # revising replaces the live offer instead of creating a second one
    first = f.post("/api/offers", world.offer_body(rid, 4, 30)).json()
    second = f.post("/api/offers", world.offer_body(rid, 5, 29)).json()
    assert first["id"] == second["id"] and second["price_per_unit"] == 29
    assert len(db.scalars(select(Offer)).all()) == 1
    # offer expiry defaults to <= buyer's deadline
    assert second["expires_at"] <= c.get(f"/api/requests/{rid}").json()["expires_at"]


def test_offer_accepts_timezone_aware_eta(world):
    f = world.register_farmer()
    world.declare_crop(f)
    c = world.register_consumer()
    rid = world.create_request(c, qty=5).json()["request"]["id"]
    eta = datetime.combine(world.tomorrow(), time(9, 0)).isoformat() + "Z"
    r = f.post("/api/offers", world.offer_body(rid, 5, 30, estimated_fulfilment_at=eta))
    assert r.status_code == 201, r.text
    assert r.json()["estimated_fulfilment_at"] == eta


def test_far_farmer_cannot_offer(world):
    far = world.register_farmer("Far", lat=9.93, lng=78.12)
    c = world.register_consumer()
    rid = world.create_request(c).json()["request"]["id"]
    assert far.post("/api/offers", world.offer_body(rid, 5, 30)).status_code == 403


def test_request_validation(world):
    c = world.register_consumer()
    yesterday = today_ist() - timedelta(days=1)
    assert world.create_request(c, day=yesterday).status_code == 422
    assert world.create_request(c, ws="18:00", we="16:00").status_code == 422
    assert world.create_request(c, qty=0).status_code == 422
    assert world.create_request(c, crop="Tomato", crop_id=9999).status_code == 404
    # double-submit within 2 minutes returns the same request
    a = world.create_request(c).json()
    b = world.create_request(c).json()
    assert b.get("duplicate") is True and b["request"]["id"] == a["request"]["id"]


def test_no_match_and_expand(world):
    c = world.register_consumer()
    f = world.register_farmer()
    world.add_batch(f, crop="Tomato")  # nobody grows carrots
    far = world.register_farmer("Far Carrot", lat=11.30, lng=76.95)  # ~32 km north of the consumer
    world.declare_crop(far, "Carrot")
    pre = c.post("/api/requests/preview", {"crop_id": world.crops["Carrot"], "quantity": 3,
                                          "required_date": world.tomorrow().isoformat(), "address_line": "x st",
                                          "lat": 11.008, "lng": 76.95})
    assert pre.status_code == 200 and pre.json()["eligible_count"] == 0
    r = world.create_request(c, crop="Carrot", qty=3, radius=10).json()
    assert r["eligible_farmers"] == 0
    actions = [o["action"] for o in r["no_match"]["options"]]
    assert actions == ["expand_radius", "change_date", "notify"]
    assert r["no_match"]["options"][0]["search_radius_km"] == 20
    rid = r["request"]["id"]
    still = c.post(f"/api/requests/{rid}/expand", {"search_radius_km": 20}).json()
    assert still["eligible_farmers"] == 0 and "no_match" in still
    wide = c.post(f"/api/requests/{rid}/expand", {"search_radius_km": 40})
    assert wide.status_code == 200 and wide.json()["eligible_farmers"] == 1
    assert wide.json()["request"]["search_radius_km"] == 40
    assert "new_request" in _kinds(far)


def test_notify_when_available(world):
    c = world.register_consumer()
    rid = world.create_request(c, crop="Onion", qty=3).json()["request"]["id"]
    f = world.register_farmer()
    world.add_batch(f, crop="Onion")
    kinds = _kinds(c)
    assert "produce_available" in kinds
    assert rid


def test_expired_offer_cannot_be_selected(world, db):
    f = world.register_farmer()
    world.declare_crop(f)
    c = world.register_consumer()
    rid = world.create_request(c).json()["request"]["id"]
    oid = f.post("/api/offers", world.offer_body(rid, 5, 30)).json()["id"]
    o = db.get(Offer, oid)
    o.expires_at = utcnow() - timedelta(minutes=1)
    db.commit()
    cmp = c.get(f"/api/requests/{rid}/offers").json()
    assert cmp["offers"] == [] and cmp["inactive_offers"][0]["id"] == oid
    r = c.post(f"/api/requests/{rid}/select", {"selections": [{"offer_id": oid, "quantity": 5}]})
    assert r.status_code == 409


def test_withdrawn_offer_and_cancel_request(world):
    f = world.register_farmer()
    world.declare_crop(f)
    c = world.register_consumer()
    rid = world.create_request(c).json()["request"]["id"]
    oid = f.post("/api/offers", world.offer_body(rid, 5, 30)).json()["id"]
    w = f.post(f"/api/offers/{oid}/withdraw")
    assert w.status_code == 200 and w.json()["status"] == "withdrawn"
    assert c.get(f"/api/requests/{rid}").json()["status"] == "open"
    assert c.post(f"/api/requests/{rid}/select", {"selections": [{"offer_id": oid, "quantity": 5}]}).status_code == 409
    oid2 = f.post("/api/offers", world.offer_body(rid, 5, 31)).json()["id"]
    assert oid2 != oid
    cancel = c.post(f"/api/requests/{rid}/cancel")
    assert cancel.status_code == 200 and cancel.json()["status"] == "cancelled"
    assert "request_cancelled" in _kinds(f)
    assert f.post("/api/offers", world.offer_body(rid, 5, 30)).status_code == 409


def test_split_order_between_two_farmers(world, db):
    f1 = world.register_farmer("Murugan K")
    f2 = world.register_farmer("Lakshmi R", lat=FARM2[0], lng=FARM2[1])
    b1 = world.add_batch(f1, qty=10)
    b2 = world.add_batch(f2, qty=10)
    c = world.register_consumer()
    rid = world.create_request(c, qty=6).json()["request"]["id"]
    o1 = f1.post("/api/offers", world.offer_body(rid, 3, 30, batch_id=b1["id"])).json()["id"]
    o2 = f2.post("/api/offers", world.offer_body(rid, 4, 28, batch_id=b2["id"])).json()["id"]
    order = c.post(f"/api/requests/{rid}/select", {"selections": [{"offer_id": o1, "quantity": 3},
                                                                  {"offer_id": o2, "quantity": 3}]}).json()
    assert len(order["suborders"]) == 2
    s1 = next(s for s in order["suborders"] if s["farmer"]["id"] == f1.id)["id"]
    s2 = next(s for s in order["suborders"] if s["farmer"]["id"] == f2.id)["id"]
    # farmers only see their own part of the order
    assert [s["id"] for s in f1.get(f"/api/orders/{order['id']}").json()["suborders"]] == [s1]
    assert f1.post(f"/api/farmer/orders/{s1}/confirm", {}).status_code == 200  # uses the offer's batch
    rq = c.get(f"/api/requests/{rid}").json()
    assert rq["status"] == "partially_fulfilled" and rq["quantity_confirmed"] == 3
    # second farmer declines -> request goes back to needing an offer, first part stays confirmed
    assert f2.post(f"/api/farmer/orders/{s2}/decline", {"reason": "Transport unavailable"}).status_code == 200
    rq = c.get(f"/api/requests/{rid}").json()
    assert rq["status"] == "partially_fulfilled"
    o = c.get(f"/api/orders/{order['id']}").json()
    assert o["status"] == "confirmed" and o["goods_total"] == 90
    assert db.get(DemandRequest, rid).quantity_confirmed == 3


def test_disallow_partial_requires_single_offer(world):
    f1 = world.register_farmer("Murugan K")
    f2 = world.register_farmer("Lakshmi R", lat=FARM2[0], lng=FARM2[1])
    world.add_batch(f1, qty=10)
    world.add_batch(f2, qty=10)
    c = world.register_consumer()
    rid = world.create_request(c, qty=6, allow_partial=False).json()["request"]["id"]
    o1 = f1.post("/api/offers", world.offer_body(rid, 3, 30)).json()["id"]
    o2 = f2.post("/api/offers", world.offer_body(rid, 3, 30)).json()["id"]
    r = c.post(f"/api/requests/{rid}/select", {"selections": [{"offer_id": o1, "quantity": 3},
                                                              {"offer_id": o2, "quantity": 3}]})
    assert r.status_code == 422


def test_request_offer_sweeper_expiry(world, db):
    from app.services.sweeper import sweep
    f = world.register_farmer()
    world.declare_crop(f)
    c = world.register_consumer()
    rid = world.create_request(c).json()["request"]["id"]
    oid = f.post("/api/offers", world.offer_body(rid, 5, 30)).json()["id"]
    req = db.get(DemandRequest, rid)
    req.expires_at = utcnow() - timedelta(minutes=1)
    db.commit()
    stats = sweep(db)
    assert stats["requests_expired"] == 1
    db.expire_all()
    assert db.get(DemandRequest, rid).status == "expired"
    assert db.get(Offer, oid).status == "expired"
    assert "request_expired" in _kinds(c)
