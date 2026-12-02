from datetime import timedelta

from app.database import utcnow
from app.models import Order
from app.services.sweeper import sweep
from conftest import AGENT


def _available_ids(agent):
    r = agent.get("/api/agent/assignments/available")
    assert r.status_code == 200
    return [a["id"] for a in r.json()["items"]]


def test_reject_hides_assignment_for_that_agent_only(world):
    f, c = world.register_farmer(), world.register_consumer()
    a1 = world.approved_agent("Ravi D")
    a2 = world.approved_agent("Siva K", lat=AGENT[0] + 0.01)
    world.confirmed_listing_order(f, c)
    aid = _available_ids(a1)[0]
    assert a1.post(f"/api/agent/assignments/{aid}/reject", {"reason": "too far"}).status_code == 200
    assert _available_ids(a1) == []
    assert _available_ids(a2) == [aid]
    assert a2.post(f"/api/agent/assignments/{aid}/accept").status_code == 200
    assert a1.post(f"/api/agent/assignments/{aid}/accept").status_code == 409  # already taken
    assert a1.get(f"/api/agent/assignments/{aid}").status_code == 403  # other agent's job


def test_release_after_accept_reopens(world):
    f, c = world.register_farmer(), world.register_consumer()
    a1 = world.approved_agent("Ravi D")
    a2 = world.approved_agent("Siva K")
    o = world.confirmed_listing_order(f, c)
    aid = _available_ids(a1)[0]
    a1.post(f"/api/agent/assignments/{aid}/accept")
    assert _available_ids(a2) == []
    assert c.get(f"/api/orders/{o['order_id']}").json()["status"] == "agent_assigned"
    assert a2.post(f"/api/agent/assignments/{aid}/reject", {}).status_code == 409  # not a2's job
    r = a1.post(f"/api/agent/assignments/{aid}/reject", {"reason": "bike broke down"})
    assert r.status_code == 200
    assert c.get(f"/api/orders/{o['order_id']}").json()["status"] == "confirmed"
    assert _available_ids(a1) == []  # the releasing agent no longer sees it
    assert aid in _available_ids(a2)
    assert a1.post(f"/api/agent/assignments/{aid}/location", {"lat": 11, "lng": 77}).status_code == 403


def test_cannot_release_after_pickup(world):
    f, c = world.register_farmer(), world.register_consumer()
    ag = world.approved_agent()
    o = world.confirmed_listing_order(f, c)
    aid = _available_ids(ag)[0]
    ag.post(f"/api/agent/assignments/{aid}/accept")
    token = f.get(f"/api/farmer/orders/{o['sub_id']}").json()["pickup_qr_token"]
    ag.post(f"/api/agent/assignments/{aid}/pickup", {"token": token})
    assert ag.post(f"/api/agent/assignments/{aid}/reject", {}).status_code == 409
    # consumer can no longer cancel once collected
    r = c.post(f"/api/orders/{o['order_id']}/suborders/{o['sub_id']}/cancel", {"reason": "too late"})
    assert r.status_code == 409


def test_admin_manual_assign(world):
    f, c = world.register_farmer(), world.register_consumer()
    admin = world.admin()
    offline = world.approved_agent("Offline O", online=False)
    pending = world.register_agent("Pending P")
    o = world.confirmed_listing_order(f, c)
    alerts = [n for n in admin.get("/api/notifications").json()["items"] if n["kind"] == "ops_alert"]
    assert alerts  # nobody online nearby -> admins told
    dl = admin.get("/api/admin/deliveries").json()
    assert len(dl) == 1
    cands = dl[0]["candidates"]
    assert [x["id"] for x in cands] == [offline.id] and cands[0]["is_available"] is False
    aid = dl[0]["id"]
    assert admin.post(f"/api/admin/assignments/{aid}/assign", {"agent_id": pending.id}).status_code == 404
    r = admin.post(f"/api/admin/assignments/{aid}/assign", {"agent_id": offline.id})
    assert r.status_code == 200
    mine = offline.get("/api/agent/assignments").json()
    assert mine["active"][0]["id"] == aid
    sub = admin.get(f"/api/orders/{o['order_id']}").json()["suborders"][0]
    assert sub["assignment"]["assigned_by_admin"] is True and sub["status"] == "agent_assigned"
    assert any(n["kind"] == "assignment_assigned" for n in offline.get("/api/notifications").json()["items"])
    assert admin.post(f"/api/admin/assignments/{aid}/assign", {"agent_id": offline.id}).status_code == 409


def test_unavailable_agent_sees_offline(world):
    f, c = world.register_farmer(), world.register_consumer()
    ag = world.approved_agent()
    world.confirmed_listing_order(f, c)
    assert len(_available_ids(ag)) == 1
    ag.patch("/api/me/agent", {"is_available": False})
    r = ag.get("/api/agent/assignments/available").json()
    assert r == {"online": False, "items": []}


def test_far_agent_does_not_see_assignment(world):
    f, c = world.register_farmer(), world.register_consumer()
    far = world.approved_agent("Madurai M", lat=9.93, lng=78.12)
    world.confirmed_listing_order(f, c)
    assert _available_ids(far) == []


def test_tracking_only_during_active_assignment(world):
    f, c = world.register_farmer(), world.register_consumer()
    ag = world.approved_agent()
    o = world.confirmed_listing_order(f, c)
    aid = _available_ids(ag)[0]
    assert ag.post(f"/api/agent/assignments/{aid}/location", {"lat": 11, "lng": 76.9}).status_code == 403
    ag.post(f"/api/agent/assignments/{aid}/accept")
    assert ag.post(f"/api/agent/assignments/{aid}/location", {"lat": 91, "lng": 76.9}).status_code == 422
    assert ag.post(f"/api/agent/assignments/{aid}/location", {"lat": 11, "lng": 76.9}).status_code == 200
    # OTP is rejected before pickup
    otp = c.get(f"/api/orders/{o['order_id']}").json()["suborders"][0]["delivery_otp"]
    assert ag.post(f"/api/agent/assignments/{aid}/deliver", {"otp": otp}).status_code == 409


def test_otp_lockout_after_max_attempts(world):
    f, c = world.register_farmer(), world.register_consumer()
    ag = world.approved_agent()
    o = world.confirmed_listing_order(f, c)
    aid = _available_ids(ag)[0]
    ag.post(f"/api/agent/assignments/{aid}/accept")
    token = f.get(f"/api/farmer/orders/{o['sub_id']}").json()["pickup_qr_token"]
    ag.post(f"/api/agent/assignments/{aid}/pickup", {"token": token})
    otp = c.get(f"/api/orders/{o['order_id']}").json()["suborders"][0]["delivery_otp"]
    wrong = f"{(int(otp) + 1) % 1_000_000:06d}"
    codes = [ag.post(f"/api/agent/assignments/{aid}/deliver", {"otp": wrong}).status_code for _ in range(5)]
    assert codes == [400] * 5
    assert ag.post(f"/api/agent/assignments/{aid}/deliver", {"otp": otp}).status_code == 429
    assert ag.post(f"/api/agent/assignments/{aid}/deliver", {"otp": "12ab56"}).status_code == 422


def test_agent_active_job_limit(world):
    f = world.register_farmer()
    ag = world.approved_agent()
    for i in range(4):
        c = world.register_consumer(f"Buyer {i}")
        world.confirmed_listing_order(f, c, qty=1)
    ids = _available_ids(ag)
    assert len(ids) == 4
    for aid in ids[:3]:
        assert ag.post(f"/api/agent/assignments/{aid}/accept").status_code == 200
    assert ag.post(f"/api/agent/assignments/{ids[3]}/accept").status_code == 409


def test_self_pickup_handover(world, db):
    f, c = world.register_farmer(), world.register_consumer()
    b = world.add_batch(f, fulfilment_mode="both")
    order = world.listing_order(c, b["id"], 2, fulfilment="self_pickup").json()
    sub = order["suborders"][0]["id"]
    assert f.post(f"/api/farmer/orders/{sub}/confirm", {}).status_code == 200
    assert f.get("/api/admin/deliveries").status_code == 403
    assert world.admin().get("/api/admin/deliveries").json() == []  # no agent needed
    otp = c.get(f"/api/orders/{order['id']}").json()["suborders"][0]["delivery_otp"]
    assert f.post(f"/api/farmer/orders/{sub}/handover", {"otp": "000000" if otp != "000000" else "111111"}
                  ).status_code == 400
    r = f.post(f"/api/farmer/orders/{sub}/handover", {"otp": otp})
    assert r.status_code == 200 and r.json()["status"] == "delivered"
    o = c.get(f"/api/orders/{order['id']}").json()
    assert o["status"] == "delivered" and o["payment_status"] == "paid"


def test_late_delivery_alert(world, db):
    f, c = world.register_farmer(), world.register_consumer()
    admin = world.admin()
    o = world.confirmed_listing_order(f, c)
    order = db.get(Order, o["order_id"])
    order.delivery_date = (utcnow() - timedelta(days=2)).date()
    db.commit()
    assert sweep(db)["late_alerts"] == 1
    assert sweep(db)["late_alerts"] == 0  # only once
    assert any(n["kind"] == "delivery_late" for n in c.get("/api/notifications").json()["items"])
    assert any(n["kind"] == "delivery_late" for n in admin.get("/api/notifications").json()["items"])
