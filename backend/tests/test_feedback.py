"""Reviews & complaints (including the dispute/refund path)."""


def _complaint(actor, order_id, sub_id=None, category="quality"):
    return actor.post("/api/complaints", {"order_id": order_id, "suborder_id": sub_id, "category": category,
                                          "description": "Half the tomatoes were rotten on arrival."})


def test_review_only_after_delivery_and_once(world):
    f, c = world.register_farmer(), world.register_consumer()
    o = world.confirmed_listing_order(f, c)
    assert c.post("/api/reviews", {"suborder_id": o["sub_id"], "rating": 5}).status_code == 409
    ag = world.approved_agent()
    world.deliver(f, c, ag, o["sub_id"], o["order_id"])
    other = world.register_consumer("Arun V")
    assert other.post("/api/reviews", {"suborder_id": o["sub_id"], "rating": 1}).status_code == 404
    assert c.post("/api/reviews", {"suborder_id": o["sub_id"], "rating": 6}).status_code == 422
    r = c.post("/api/reviews", {"suborder_id": o["sub_id"], "rating": 4, "comment": "Fresh"})
    assert r.status_code == 201
    assert c.post("/api/reviews", {"suborder_id": o["sub_id"], "rating": 5}).status_code == 409
    reviews = world.client.get(f"/api/farmers/{f.id}/reviews").json()
    assert reviews == [{"rating": 4, "comment": "Fresh", "at": reviews[0]["at"], "reviewer": "Priya"}]
    assert c.get("/api/reviews/mine").json() == [o["sub_id"]]
    rel = world.client.get(f"/api/farmers/{f.id}").json()["reliability"]
    assert rel["rating_avg"] == 4 and rel["rating_count"] == 1 and rel["completed_orders"] == 1


def test_quality_complaint_dispute_and_partial_refund(world):
    d = world.delivered_listing_order(qty=4, price=30)
    c, f, admin = d["consumer"], d["farmer"], world.admin()
    order = c.get(f"/api/orders/{d['order_id']}").json()
    assert order["payment_status"] == "paid"
    total = order["total"]

    r = _complaint(c, d["order_id"], d["sub_id"])
    assert r.status_code == 201
    cid = r.json()["id"]
    o = c.get(f"/api/orders/{d['order_id']}").json()
    assert o["status"] == "disputed" and o["suborders"][0]["status"] == "disputed"
    listed = admin.get("/api/admin/complaints").json()
    assert listed[0]["id"] == cid and listed[0]["against"]["id"] == f.id
    assert any(n["kind"] == "complaint" for n in admin.get("/api/notifications").json()["items"])

    assert admin.post(f"/api/admin/complaints/{cid}/resolve",
                      {"status": "resolved", "resolution": "too much", "refund_amount": total + 1}).status_code == 422
    r = admin.post(f"/api/admin/complaints/{cid}/resolve",
                   {"status": "resolved", "resolution": "Refunded half of goods", "refund_amount": 60})
    assert r.status_code == 200
    o = c.get(f"/api/orders/{d['order_id']}").json()
    assert o["suborders"][0]["status"] == "delivered" and o["status"] == "delivered"
    assert o["refund_amount"] == 60 and o["payment_status"] == "partially_refunded"
    mine = c.get("/api/complaints/mine").json()
    assert mine[0]["status"] == "resolved" and mine[0]["refund_amount"] == 60
    assert c.get("/api/consumer/dashboard").json()["total_spent"] == round(total - 60, 2)


def test_full_refund_marks_refunded(world):
    d = world.delivered_listing_order()
    c, admin = d["consumer"], world.admin()
    total = c.get(f"/api/orders/{d['order_id']}").json()["total"]
    cid = _complaint(c, d["order_id"], d["sub_id"], category="quantity").json()["id"]
    admin.post(f"/api/admin/complaints/{cid}/resolve",
               {"status": "resolved", "resolution": "Full refund", "refund_amount": total})
    o = c.get(f"/api/orders/{d['order_id']}").json()
    assert o["payment_status"] == "refunded" and o["refund_amount"] == total


def test_late_complaint_targets_agent_and_does_not_dispute(world):
    d = world.delivered_listing_order()
    c = d["consumer"]
    cid = _complaint(c, d["order_id"], d["sub_id"], category="late").json()["id"]
    assert c.get(f"/api/orders/{d['order_id']}").json()["status"] == "delivered"
    row = next(x for x in world.admin().get("/api/admin/complaints").json() if x["id"] == cid)
    assert row["against"]["id"] == d["agent"].id


def test_complaint_access_and_rejection(world):
    d = world.delivered_listing_order()
    stranger = world.register_consumer("Stranger S")
    assert _complaint(stranger, d["order_id"]).status_code == 404
    cid = _complaint(d["farmer"], d["order_id"], d["sub_id"], category="behaviour").json()["id"]
    admin = world.admin()
    r = admin.post(f"/api/admin/complaints/{cid}/resolve",
                   {"status": "rejected", "resolution": "No evidence", "deactivate_user_id": None})
    assert r.status_code == 200
    assert admin.get("/api/admin/complaints", params={"status": "rejected"}).json()[0]["id"] == cid
