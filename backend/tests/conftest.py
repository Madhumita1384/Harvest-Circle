"""Shared test setup.

Environment variables are set *before* the app is imported so the engine binds to a throw-away SQLite file.
Every test gets a freshly dropped/created schema for isolation.
"""
import itertools
import os
import sys
from datetime import date, datetime, time, timedelta
from pathlib import Path

TMP = Path(r"C:\Users\madhu\AppData\Local\Temp\opencode") / "hc_tests"
TMP.mkdir(parents=True, exist_ok=True)
DB_FILE = TMP / f"hc_test_{os.getpid()}.db"
# Set TEST_DATABASE_URL (e.g. a throw-away PostgreSQL database) to run the suite against another engine.
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL") or f"sqlite:///{DB_FILE.as_posix()}"
os.environ["BACKGROUND_SWEEP_SECONDS"] = "0"
os.environ["JWT_SECRET"] = "test"
os.environ["UPLOAD_DIR"] = str(TMP / "uploads")
os.environ["ENVIRONMENT"] = "test"

BACKEND = Path(__file__).resolve().parent.parent
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.database import Base, SessionLocal, engine, utcnow  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Crop, CropVariety, Role, User  # noqa: E402
from app.routers import auth as auth_router  # noqa: E402
from app.security import hash_password  # noqa: E402
from app.utils import today_ist  # noqa: E402

PASSWORD = "Secret123"
FARM = (10.99, 76.84)          # Thondamuthur area, Coimbatore
FARM2 = (10.972, 76.873)       # Madampatti
CONSUMER = (11.008, 76.95)     # R.S. Puram
AGENT = (11.017, 76.968)
_phones = itertools.count(1)


def next_phone() -> str:
    return f"9{next(_phones):09d}"


def auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


class Actor:
    def __init__(self, client: TestClient, data: dict):
        self.client = client
        self.token = data["access_token"]
        self.user = data["user"]
        self.id = data["user"]["id"]
        self.h = auth(self.token)

    def get(self, url, **kw):
        return self.client.get(url, headers=self.h, **kw)

    def post(self, url, json=None, **kw):
        return self.client.post(url, json=json if json is not None else {}, headers=self.h, **kw)

    def patch(self, url, json=None, **kw):
        return self.client.patch(url, json=json or {}, headers=self.h, **kw)


class World:
    """Factory for users, crops and stock used by the tests."""

    def __init__(self, client: TestClient):
        self.client = client
        self.crops: dict[str, int] = {}
        self._admin: Actor | None = None

    # ---------- catalog ----------
    def seed_crops(self) -> dict[str, int]:
        db = SessionLocal()
        try:
            for name, agm in [("Tomato", "Tomato"), ("Onion", "Onion"), ("Brinjal", "Brinjal"),
                              ("Carrot", None)]:
                c = Crop(name=name, category="vegetable", default_unit="kg", agmarknet_name=agm)
                db.add(c)
                db.flush()
                db.add(CropVariety(crop_id=c.id, name="Local"))
                self.crops[name] = c.id
            db.commit()
        finally:
            db.close()
        return self.crops

    # ---------- users ----------
    def register_farmer(self, name="Murugan K", lat=FARM[0], lng=FARM[1], land=2.0, phone=None, email=None,
                        password=PASSWORD) -> Actor:
        phone = phone or next_phone()
        r = self.client.post("/api/auth/register/farmer", json={
            "name": name, "phone": phone, "email": email or f"f{phone}@test.in", "password": password,
            "farm_name": f"{name} farm", "farm_address": "Main road", "village": "Thondamuthur",
            "district": "Coimbatore", "state": "Tamil Nadu", "pincode": "641109", "lat": lat, "lng": lng,
            "location_source": "manual", "land_size_acres": land})
        assert r.status_code == 201, r.text
        return Actor(self.client, r.json())

    def register_consumer(self, name="Priya N", lat=CONSUMER[0], lng=CONSUMER[1], phone=None, email=None,
                          password=PASSWORD) -> Actor:
        phone = phone or next_phone()
        r = self.client.post("/api/auth/register/consumer", json={
            "name": name, "phone": phone, "email": email or f"c{phone}@test.in", "password": password,
            "address": {"label": "Home", "address_line": "12 West St, R.S. Puram", "neighbourhood": "R.S. Puram",
                        "city": "Coimbatore", "pincode": "641002", "lat": lat, "lng": lng}})
        assert r.status_code == 201, r.text
        return Actor(self.client, r.json())

    def register_agent(self, name="Ravi D", lat=AGENT[0], lng=AGENT[1], phone=None) -> Actor:
        phone = phone or next_phone()
        r = self.client.post("/api/auth/register/agent", json={
            "name": name, "phone": phone, "email": f"a{phone}@test.in", "password": PASSWORD,
            "vehicle_type": "two_wheeler", "vehicle_reg_no": f"TN38 {phone[-6:]}", "operating_area": "Coimbatore",
            "base_lat": lat, "base_lng": lng})
        assert r.status_code == 201, r.text
        return Actor(self.client, r.json())

    def admin(self) -> Actor:
        if self._admin is None:
            phone = next_phone()
            db = SessionLocal()
            try:
                db.add(User(role=Role.admin, name="Admin", phone=phone, email=f"admin{phone}@test.in",
                            password_hash=hash_password(PASSWORD)))
                db.commit()
            finally:
                db.close()
            self._admin = self.login(phone)
        return self._admin

    def login(self, identifier: str, password: str = PASSWORD) -> Actor:
        r = self.client.post("/api/auth/login", json={"identifier": identifier, "password": password})
        assert r.status_code == 200, r.text
        return Actor(self.client, r.json())

    def approved_agent(self, name="Ravi D", lat=AGENT[0], lng=AGENT[1], online=True) -> Actor:
        ag = self.register_agent(name, lat, lng)
        r = self.admin().post(f"/api/admin/agents/{ag.id}/approve")
        assert r.status_code == 200, r.text
        if online:
            r = ag.patch("/api/me/agent", {"is_available": True, "base_lat": lat, "base_lng": lng})
            assert r.status_code == 200, r.text
        return ag

    # ---------- stock ----------
    def add_batch(self, farmer: Actor, crop="Tomato", qty=10.0, price=30.0, listed=True, hours=48, **extra) -> dict:
        body = {"crop_id": self.crops[crop], "unit": "kg", "quantity_total": qty, "price_per_unit": price,
                "harvest_date": today_ist().isoformat(), "is_harvested": True, "is_listed": listed,
                "valid_until": (utcnow() + timedelta(hours=hours)).isoformat(), "min_order_qty": 1}
        body.update(extra)
        r = farmer.post("/api/farmer/inventory", body)
        assert r.status_code == 201, r.text
        return r.json()

    def declare_crop(self, farmer: Actor, crop="Tomato", capacity=50.0, lead=12) -> None:
        r = farmer.post("/api/me/crops", {"crop_id": self.crops[crop], "weekly_capacity": capacity,
                                          "lead_time_hours": lead})
        assert r.status_code == 201, r.text

    # ---------- demand ----------
    def tomorrow(self) -> date:
        return today_ist() + timedelta(days=1)

    def create_request(self, consumer: Actor, crop="Tomato", qty=5.0, radius=25, day: date | None = None,
                       ws="16:00", we="18:00", **extra):
        body = {"crop_id": self.crops[crop], "quantity": qty, "unit": "kg",
                "required_date": (day or self.tomorrow()).isoformat(), "window_start": ws, "window_end": we,
                "search_radius_km": radius, "address_line": "12 West St, R.S. Puram",
                "lat": CONSUMER[0], "lng": CONSUMER[1], "neighbourhood": "R.S. Puram"}
        body.update(extra)
        return consumer.post("/api/requests", body)

    def offer_body(self, request_id: int, qty: float, price: float, batch_id=None, **extra) -> dict:
        eta = datetime.combine(self.tomorrow(), time(9, 0))  # 14:30 IST tomorrow, before the 18:00 IST deadline
        body = {"request_id": request_id, "quantity_offered": qty, "price_per_unit": price,
                "harvest_date": today_ist().isoformat(), "estimated_fulfilment_at": eta.isoformat(),
                "batch_id": batch_id}
        body.update(extra)
        return body

    def listing_order(self, consumer: Actor, batch_id: int, qty: float, **extra):
        body = {"quantity": qty, "address_line": "12 West St, R.S. Puram", "lat": CONSUMER[0], "lng": CONSUMER[1]}
        body.update(extra)
        return consumer.post(f"/api/listings/{batch_id}/order", body)

    # ---------- composite flows ----------
    def confirmed_listing_order(self, farmer: Actor, consumer: Actor, qty=4.0, price=30.0) -> dict:
        """Listing order confirmed by the farmer (stock held, delivery assignment open)."""
        batch = self.add_batch(farmer, qty=10, price=price)
        r = self.listing_order(consumer, batch["id"], qty)
        assert r.status_code == 201, r.text
        order = r.json()
        sub_id = order["suborders"][0]["id"]
        r = farmer.post(f"/api/farmer/orders/{sub_id}/confirm", {})
        assert r.status_code == 200, r.text
        return {"batch": batch, "order_id": order["id"], "sub_id": sub_id}

    def deliver(self, farmer: Actor, consumer: Actor, agent: Actor, sub_id: int, order_id: int) -> int:
        """Agent accepts, scans the pickup QR and completes OTP hand-over. Returns assignment id."""
        avail = agent.get("/api/agent/assignments/available").json()
        aid = next(a["id"] for a in avail["items"] if a["suborder_id"] == sub_id)
        assert agent.post(f"/api/agent/assignments/{aid}/accept").status_code == 200
        token = farmer.get(f"/api/farmer/orders/{sub_id}").json()["pickup_qr_token"]
        assert agent.post(f"/api/agent/assignments/{aid}/pickup", {"token": token}).status_code == 200
        otp = consumer.get(f"/api/orders/{order_id}").json()["suborders"][0]["delivery_otp"]
        r = agent.post(f"/api/agent/assignments/{aid}/deliver", {"otp": otp})
        assert r.status_code == 200, r.text
        return aid

    def delivered_listing_order(self, qty=4.0, price=30.0) -> dict:
        farmer = self.register_farmer()
        consumer = self.register_consumer()
        agent = self.approved_agent()
        o = self.confirmed_listing_order(farmer, consumer, qty, price)
        aid = self.deliver(farmer, consumer, agent, o["sub_id"], o["order_id"])
        return {**o, "farmer": farmer, "consumer": consumer, "agent": agent, "assignment_id": aid}


LATENCIES: dict[str, list[float]] = {}


def pytest_terminal_summary(terminalreporter, exitstatus, config):
    """Write tests/RESULTS.md with the real counts of this run and the measured endpoint latencies."""
    from statistics import median
    stats = terminalreporter.stats
    counts = {k: len([r for r in stats.get(k, []) if getattr(r, "when", "call") == "call"])
              for k in ("passed", "failed", "error", "skipped")}
    counts["error"] = len(stats.get("error", []))
    total = sum(counts.values())
    if total < 20:  # partial runs (e.g. a single file) don't overwrite the full report
        return
    import platform
    import time as _t
    lines = ["# HarvestCircle backend test results", "",
             f"Generated by `pytest` on {_t.strftime('%Y-%m-%d %H:%M')} (local time), "
             f"Python {platform.python_version()}, {platform.system()} {platform.release()}.", "",
             "| Outcome | Count |", "|---|---|"]
    lines += [f"| {k} | {v} |" for k, v in counts.items()]
    lines += [f"| **total** | **{total}** |", "",
              f"Overall status: **{'PASS' if counts['failed'] == 0 and counts['error'] == 0 else 'FAIL'}**", ""]
    if LATENCIES:
        lines += ["## Measured server-side latency", "",
                  "Read from the `X-Response-Time-ms` header set by the app's timing middleware, using FastAPI "
                  "`TestClient` against a temporary SQLite database (single process, no network). "
                  "Login includes bcrypt (cost 12) password verification.", "",
                  "| Endpoint | Samples | Median (ms) | Min (ms) | Max (ms) |", "|---|---|---|---|---|"]
        for name, xs in LATENCIES.items():
            lines.append(f"| `{name}` | {len(xs)} | {median(xs):.1f} | {min(xs):.1f} | {max(xs):.1f} |")
        lines.append("")
    if not os.environ.get("TEST_DATABASE_URL"):  # RESULTS.md documents the standard SQLite run
        (Path(__file__).parent / "RESULTS.md").write_text("\n".join(lines), encoding="utf-8")


def _reset_db() -> None:
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)


def pytest_configure(config):
    config.addinivalue_line("markers", "real_bcrypt: hash passwords with the production bcrypt cost (12)")
    config.addinivalue_line("filterwarnings", "ignore::DeprecationWarning")
    config.addinivalue_line("filterwarnings", "ignore:.*HMAC key.*")
    config.addinivalue_line("filterwarnings", "ignore:Using `httpx`")


@pytest.fixture(autouse=True)
def fast_password_hashing(request, monkeypatch):
    """bcrypt cost 12 takes ~0.3 s per hash; use cost 4 for registrations except where latency is measured."""
    if request.node.get_closest_marker("real_bcrypt"):
        return
    import bcrypt
    fast = lambda pw: bcrypt.hashpw(pw.encode("utf-8"), bcrypt.gensalt(rounds=4)).decode()  # noqa: E731
    monkeypatch.setattr(auth_router, "hash_password", fast)
    monkeypatch.setitem(globals(), "hash_password", fast)


@pytest.fixture
def client():
    _reset_db()
    auth_router.login_limiter.hits.clear()
    auth_router.register_limiter.hits.clear()
    with TestClient(app) as c:
        yield c


@pytest.fixture
def world(client) -> World:
    w = World(client)
    w.seed_crops()
    return w


@pytest.fixture
def db(client):
    s = SessionLocal()
    yield s
    s.close()
