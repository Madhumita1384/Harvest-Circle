from conftest import PASSWORD, auth, next_phone


def test_register_each_role(world):
    f = world.register_farmer()
    c = world.register_consumer()
    a = world.register_agent()
    assert f.user["role"] == "farmer" and f.user["farmer"]["lat"] == 10.99
    assert f.user["farmer"]["is_small_marginal"] is True
    assert c.user["role"] == "consumer" and len(c.user["addresses"]) == 1
    assert c.user["addresses"][0]["is_default"] is True
    assert a.user["role"] == "agent" and a.user["agent"]["approval_status"] == "pending"
    assert a.user["agent"]["is_available"] is False
    for actor in (f, c, a):
        assert "password_hash" not in actor.user
        assert actor.token


def test_agent_registration_notifies_admins(world):
    admin = world.admin()
    world.register_agent()
    kinds = [n["kind"] for n in admin.get("/api/notifications").json()["items"]]
    assert "agent_pending" in kinds


def test_duplicate_phone_and_email_conflict(world, client):
    f = world.register_farmer()
    phone = f.user["phone"]
    r = client.post("/api/auth/register/consumer", json={
        "name": "Other", "phone": phone, "email": "new@test.in", "password": PASSWORD})
    assert r.status_code == 409
    # same email, different case, new phone
    r = client.post("/api/auth/register/consumer", json={
        "name": "Other", "phone": next_phone(), "email": f.user["email"].upper(), "password": PASSWORD})
    assert r.status_code == 409


def test_duplicate_vehicle_conflict(world, client):
    a1 = world.register_agent()
    r = client.post("/api/auth/register/agent", json={
        "name": "Dup", "phone": next_phone(), "email": "dup@test.in", "password": PASSWORD,
        "vehicle_type": "two_wheeler", "vehicle_reg_no": a1.user["agent"]["vehicle_reg_no"].lower(),
        "operating_area": "Coimbatore"})
    assert r.status_code == 409


def test_weak_or_invalid_input_rejected(client):
    base = {"name": "Test", "phone": next_phone(), "email": "x@test.in"}
    for pw in ("onlyletters", "12345678", "ab12"):
        r = client.post("/api/auth/register/consumer", json={**base, "password": pw})
        assert r.status_code == 422, pw
    r = client.post("/api/auth/register/consumer", json={**base, "phone": "5123456789", "password": PASSWORD})
    assert r.status_code == 422
    r = client.post("/api/auth/register/consumer", json={**base, "email": "not-an-email", "password": PASSWORD})
    assert r.status_code == 422


def test_login_by_email_and_phone(world):
    c = world.register_consumer()
    by_email = world.login(c.user["email"].upper())
    by_phone = world.login(c.user["phone"])
    assert by_email.id == by_phone.id == c.id
    me = by_phone.get("/api/auth/me")
    assert me.status_code == 200 and me.json()["id"] == c.id and me.json()["role"] == "consumer"


def test_wrong_password_and_unknown_user(world, client):
    c = world.register_consumer()
    r = client.post("/api/auth/login", json={"identifier": c.user["phone"], "password": "Wrong1234"})
    assert r.status_code == 401
    r = client.post("/api/auth/login", json={"identifier": "nobody@test.in", "password": PASSWORD})
    assert r.status_code == 401


def test_login_rate_limited(world, client):
    c = world.register_consumer()
    codes = [client.post("/api/auth/login", json={"identifier": c.user["phone"], "password": "Wrong1234"}).status_code
             for _ in range(11)]
    assert codes[:10] == [401] * 10 and codes[10] == 429


def test_deactivated_user_blocked(world, client):
    c = world.register_consumer()
    admin = world.admin()
    r = admin.post(f"/api/admin/users/{c.id}/deactivate", {"reason": "fraud test"})
    assert r.status_code == 200 and r.json()["is_active"] is False
    r = client.post("/api/auth/login", json={"identifier": c.user["phone"], "password": PASSWORD})
    assert r.status_code == 403
    assert c.get("/api/auth/me").status_code == 401  # old token is rejected
    # reactivation restores access
    assert admin.post(f"/api/admin/users/{c.id}/activate").status_code == 200
    assert c.get("/api/auth/me").status_code == 200


def test_invalid_and_foreign_tokens(client):
    assert client.get("/api/auth/me", headers=auth("garbage")).status_code == 401
    import jwt
    forged = jwt.encode({"sub": "1", "role": "admin"}, "not-the-secret", algorithm="HS256")
    assert client.get("/api/auth/me", headers=auth(forged)).status_code == 401


def test_profile_update(world):
    c = world.register_consumer()
    r = c.patch("/api/me", {"name": "Priya Updated", "preferred_language": "ta"})
    assert r.status_code == 200 and r.json()["name"] == "Priya Updated" and r.json()["preferred_language"] == "ta"
    r = c.post("/api/me/addresses", {"address_line": "Flat 4, Gandhipuram", "lat": 11.017, "lng": 76.967,
                                     "is_default": True})
    assert r.status_code == 201
    addrs = c.get("/api/me/addresses").json()
    assert len(addrs) == 2 and sum(a["is_default"] for a in addrs) == 1
