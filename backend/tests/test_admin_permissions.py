import pytest


def test_unauthenticated_gets_401(client):
    for method, url in [("get", "/api/auth/me"), ("get", "/api/orders"), ("get", "/api/farmer/inventory"),
                        ("get", "/api/admin/metrics"), ("get", "/api/agent/assignments/available"),
                        ("post", "/api/requests"), ("get", "/api/notifications")]:
        r = getattr(client, method)(url) if method == "get" else client.post(url, json={})
        assert r.status_code == 401, (url, r.status_code)


def test_consumer_cannot_use_farmer_endpoints(world):
    c = world.register_consumer()
    assert c.get("/api/farmer/inventory").status_code == 403
    assert c.get("/api/farmer/orders").status_code == 403
    assert c.get("/api/farmer/dashboard").status_code == 403
    r = c.post("/api/farmer/inventory", {"crop_id": world.crops["Tomato"], "quantity_total": 5,
                                         "price_per_unit": 20, "harvest_date": "2026-01-01",
                                         "valid_until": "2030-01-01T00:00:00"})
    assert r.status_code == 403
    assert c.post("/api/offers", {"request_id": 1, "quantity_offered": 1, "price_per_unit": 1,
                                  "harvest_date": "2026-01-01",
                                  "estimated_fulfilment_at": "2030-01-01T00:00:00"}).status_code == 403


@pytest.mark.parametrize("url", ["/api/admin/metrics", "/api/admin/overview", "/api/admin/users",
                                 "/api/admin/transactions", "/api/admin/complaints", "/api/admin/deliveries"])
def test_farmer_cannot_call_admin(world, url):
    f = world.register_farmer()
    assert f.get(url).status_code == 403


def test_farmer_cannot_approve_agents(world):
    f = world.register_farmer()
    a = world.register_agent()
    assert f.post(f"/api/admin/agents/{a.id}/approve").status_code == 403


def test_pending_agent_forbidden_until_approved(world):
    a = world.register_agent()
    assert a.get("/api/agent/assignments/available").status_code == 403
    # cannot go online either
    assert a.patch("/api/me/agent", {"is_available": True}).status_code == 403
    admin = world.admin()
    assert admin.post(f"/api/admin/agents/{a.id}/approve").status_code == 200
    r = a.get("/api/agent/assignments/available")
    assert r.status_code == 200 and r.json() == {"online": False, "items": []}


def test_rejected_agent_stays_forbidden(world):
    a = world.register_agent()
    admin = world.admin()
    assert admin.post(f"/api/admin/agents/{a.id}/reject", {"reason": "documents invalid"}).status_code == 200
    assert a.get("/api/agent/assignments/available").status_code == 403


def test_consumer_cannot_view_other_consumers_order(world):
    f = world.register_farmer()
    c1 = world.register_consumer("Priya N")
    c2 = world.register_consumer("Arun V")
    b = world.add_batch(f)
    order = world.listing_order(c1, b["id"], 2).json()
    assert c1.get(f"/api/orders/{order['id']}").status_code == 200
    assert c2.get(f"/api/orders/{order['id']}").status_code == 404
    assert c2.get(f"/api/orders/{order['id']}/tracking/{order['suborders'][0]['id']}").status_code == 404
    other_farmer = world.register_farmer("Lakshmi R")
    assert other_farmer.get(f"/api/farmer/orders/{order['suborders'][0]['id']}").status_code == 404
    assert other_farmer.get(f"/api/orders/{order['id']}").status_code == 404


def test_consumer_cannot_view_other_consumers_request(world):
    c1 = world.register_consumer()
    c2 = world.register_consumer("Arun V")
    rid = world.create_request(c1).json()["request"]["id"]
    assert c2.get(f"/api/requests/{rid}").status_code == 403
    assert c2.get(f"/api/requests/{rid}/offers").status_code == 403


def test_farmer_sees_only_approximate_consumer_location(world):
    f = world.register_farmer()
    world.declare_crop(f)
    c = world.register_consumer()
    rid = world.create_request(c).json()["request"]["id"]
    d = f.get(f"/api/requests/{rid}").json()
    for k in ("address_line", "lat", "lng", "notify_when_available"):
        assert k not in d
    assert d["approx_lat"] == round(11.008, 2) and "distance_km" in d
    listed = f.get("/api/farmer/requests").json()
    assert listed and all("address_line" not in x and "lat" not in x for x in listed)
    # the owner does see the exact address
    own = c.get(f"/api/requests/{rid}").json()
    assert own["address_line"] and own["lat"] == 11.008


def test_farmer_outside_radius_cannot_see_request(world):
    far = world.register_farmer("Far Farmer", lat=9.93, lng=78.12)  # Madurai
    world.declare_crop(far)
    c = world.register_consumer()
    rid = world.create_request(c).json()["request"]["id"]
    assert far.get(f"/api/requests/{rid}").status_code == 403
    assert far.get("/api/farmer/requests").json() == []


def test_farmer_order_view_hides_consumer_contact(world):
    f = world.register_farmer()
    c = world.register_consumer()
    o = world.confirmed_listing_order(f, c)
    d = f.get(f"/api/farmer/orders/{o['sub_id']}").json()
    assert "dropoff" not in d and "delivery_otp" not in d
    assert "phone" not in d["consumer"]
    full = f.get(f"/api/orders/{o['order_id']}").json()
    assert "delivery_address" not in full and "delivery_lat" not in full
    tr = f.get(f"/api/orders/{o['order_id']}/tracking/{o['sub_id']}").json()
    assert tr["dropoff"] is None


def test_agent_cannot_access_requests(world):
    c = world.register_consumer()
    rid = world.create_request(c).json()["request"]["id"]
    ag = world.approved_agent()
    assert ag.get(f"/api/requests/{rid}").status_code == 403


def test_admin_user_management_logged(world):
    admin = world.admin()
    f = world.register_farmer()
    b = world.add_batch(f)
    assert admin.post(f"/api/admin/users/{f.id}/flag", {"reason": "suspicious prices"}).status_code == 200
    flagged = admin.get("/api/admin/users", params={"flagged": True}).json()
    assert flagged["total"] == 1 and flagged["items"][0]["flag_reason"] == "suspicious prices"
    assert admin.post(f"/api/admin/users/{f.id}/deactivate", {"reason": "fraud"}).status_code == 200
    # deactivated farmer's listings disappear from browse
    assert world.client.get("/api/listings").json()["total"] == 0
    batches = admin.get("/api/admin/listings").json()["items"]
    assert batches[0]["id"] == b["id"] and batches[0]["status"] == "paused"
    actions = [a["action"] for a in admin.get("/api/admin/actions").json()]
    assert "flag" in actions and "deactivate" in actions
    # admins cannot deactivate admins
    assert admin.post(f"/api/admin/users/{admin.id}/deactivate", {"reason": "nope"}).status_code == 403


def test_admin_suspend_listing(world):
    admin = world.admin()
    f = world.register_farmer()
    b = world.add_batch(f)
    assert admin.post(f"/api/admin/listings/{b['id']}/suspend", {"reason": "bad photo"}).status_code == 200
    assert world.client.get(f"/api/listings/{b['id']}").status_code == 404
