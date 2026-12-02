def test_metrics_consistent_with_flows(world):
    d = world.delivered_listing_order(qty=4, price=30)
    f, c = d["farmer"], d["consumer"]
    admin = world.admin()
    # a second order that the farmer declines
    b = world.add_batch(f, qty=5)
    declined = world.listing_order(c, b["id"], 2).json()
    f.post(f"/api/farmer/orders/{declined['suborders'][0]['id']}/decline", {"reason": "Out of stock today"})
    # an open request with one offer, and a request with no offers
    world.declare_crop(f)
    rid = world.create_request(c, qty=3).json()["request"]["id"]
    f.post("/api/offers", world.offer_body(rid, 3, 30))
    world.create_request(c, crop="Carrot", qty=2)

    m = admin.get("/api/admin/metrics")
    assert m.status_code == 200
    m = m.json()
    assert m["successful_orders"] == 1
    assert m["suborders_total"] == 2
    assert m["cancelled_or_declined"] == 1
    assert m["farmer_decline_pct"] == 50.0
    assert m["gmv_delivered"] == 120
    assert m["quantity_sold"] == {"Tomato (kg)": 4}
    assert m["requests_total"] == 2 and m["requests_with_offers"] == 1
    assert m["median_first_offer_minutes"] is not None and m["median_first_offer_minutes"] >= 0
    assert m["delivery_completion_pct"] == 100.0
    assert m["on_time_pct"] == 100.0
    assert m["requests_matched_pct"] == 0.0
    ov = admin.get("/api/admin/overview").json()
    assert ov["users"]["farmer"] == 1 and ov["users"]["consumer"] == 1 and ov["users"]["agent"] == 1
    assert ov["orders_by_status"] == {"delivered": 1, "cancelled": 1}
    assert ov["metrics"]["successful_orders"] == 1
    no_demo = admin.get("/api/admin/metrics", params={"include_demo": False}).json()
    assert no_demo["successful_orders"] == 1


def test_metrics_empty_db(world):
    m = world.admin().get("/api/admin/metrics").json()
    assert m["successful_orders"] == 0 and m["requests_matched_pct"] is None and m["on_time_pct"] is None


def test_demand_insights(world):
    f = world.register_farmer()
    c = world.register_consumer()
    world.create_request(c, qty=5, budget_per_unit=30)
    world.create_request(c, crop="Onion", qty=2)
    ins = f.get("/api/farmer/demand-insights").json()
    crops = {x["crop"]: x for x in ins["crops"]}
    assert crops["Tomato"]["requested_qty"] == 5 and crops["Tomato"]["median_budget"] == 30
    assert crops["Tomato"]["upcoming"][0]["quantity"] == 5
    assert crops["Onion"]["unfulfilled_qty"] == 2
