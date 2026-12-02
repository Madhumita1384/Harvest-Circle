"""Seed clearly-labelled DEMO data around Coimbatore + load real AGMARKNET price history.

    python -m app.seed            # after `alembic upgrade head`
    python -m app.seed --reset    # wipe demo DB (SQLite) and recreate everything

All demo users have is_demo=True, '[DEMO]'-prefixed farm names and @demo.harvestcircle.in emails.
Password for every demo account: Demo@1234
Historical demo orders are pushed through the real service layer (same state machine and stock rules).
Market prices are REAL AGMARKNET records (ml/data/processed/prices_clean.csv), not demo data.
"""
import argparse
from datetime import date, datetime, time, timedelta

import pandas as pd
from sqlalchemy import delete, select

from .config import PROJECT_DIR
from .database import Base, SessionLocal, engine, utcnow
from .models import (AgentProfile, ApprovalStatus, ConsumerAddress, Crop, CropVariety, FarmerCrop, FarmerProfile,
                     GroupParticipant, GroupPurchase, InventoryBatch, LocationSource, PriceObservation, Review, Role,
                     User)
from .security import hash_password
from .services import delivery, orders
from .services.codes import short_code
from .utils import today_ist

PASSWORD = "Demo@1234"

CROPS = [  # name, Tamil, category, unit, AGMARKNET commodity, varieties
    ("Tomato", "தக்காளி", "vegetable", "kg", "Tomato", ["Local (Nattu)", "Hybrid", "Round"]),
    ("Onion", "வெங்காயம்", "vegetable", "kg", "Onion", ["Small onion (Sambar)", "Bellary (Big)"]),
    ("Brinjal", "கத்தரிக்காய்", "vegetable", "kg", "Brinjal", ["Green long", "Purple round", "Varikathiri"]),
    ("Lady's finger", "வெண்டைக்காய்", "vegetable", "kg", None, ["Local"]),
    ("Banana (Poovan)", "வாழைப்பழம்", "fruit", "dozen", None, ["Poovan", "Nendran"]),
    ("Coconut", "தேங்காய்", "other", "piece", None, ["Tall"]),
    ("Drumstick", "முருங்கைக்காய்", "vegetable", "kg", None, ["PKM-1"]),
    ("Green chilli", "பச்சை மிளகாய்", "vegetable", "kg", None, ["Local"]),
]

FARMERS = [  # name, village, lat, lng, acres, crops
    ("Murugan K", "Thondamuthur", 10.9905, 76.8410, 2.0, ["Tomato", "Brinjal", "Drumstick"]),
    ("Lakshmi R", "Madampatti", 10.9720, 76.8730, 1.5, ["Tomato", "Onion", "Green chilli"]),
    ("Selvaraj P", "Kinathukadavu", 10.8230, 77.0170, 6.5, ["Onion", "Tomato", "Coconut"]),
    ("Kavitha S", "Annur", 11.2320, 77.1050, 1.2, ["Brinjal", "Lady's finger"]),
    ("Rajendran M", "Sulur", 11.0280, 77.1300, 3.0, ["Tomato", "Banana (Poovan)"]),
]
CONSUMERS = [  # name, neighbourhood, lat, lng
    ("Priya N", "R.S. Puram", 11.0089, 76.9497),
    ("Arun V", "Saibaba Colony", 11.0247, 76.9412),
    ("Meena J", "R.S. Puram", 11.0101, 76.9530),
    ("Karthik S", "Peelamedu", 11.0300, 77.0020),
]


def seed_prices(db) -> int:
    path = PROJECT_DIR / "ml" / "data" / "processed" / "prices_clean.csv"
    if not path.exists():
        print("! No processed price data yet (run ml/train.py). Skipping price observations.")
        return 0
    db.execute(delete(PriceObservation))
    df = pd.read_csv(path, parse_dates=["date"])
    rows = [dict(commodity=r.commodity, state=r.state, district=r.district, market=r.market, obs_date=r.date.date(),
                 min_price=float(r.min_price), max_price=float(r.max_price), modal_price=float(r.modal_price))
            for r in df.itertuples()]
    db.bulk_insert_mappings(PriceObservation, rows)
    db.commit()
    return len(rows)


def seed(reset: bool = False) -> None:
    if reset:
        Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)  # no-op on an Alembic-migrated DB
    db = SessionLocal()
    if db.scalar(select(User).where(User.is_demo.is_(True))):
        print("Demo data already present; use --reset to recreate. Refreshing price data only.")
        print("price observations:", seed_prices(db))
        return
    today = today_ist()
    now = utcnow()

    crops = {}
    for name, ta, cat, unit, agm, vars_ in CROPS:
        c = Crop(name=name, name_ta=ta, category=cat, default_unit=unit, agmarknet_name=agm)
        db.add(c)
        db.flush()
        for v in vars_:
            db.add(CropVariety(crop_id=c.id, name=v))
        crops[name] = c
    db.flush()

    admin = User(role=Role.admin, name="HarvestCircle Admin", phone="9400000001", email="admin@demo.harvestcircle.in",
                 password_hash=hash_password(PASSWORD), is_demo=True)
    db.add(admin)

    farmers = []
    for i, (name, village, lat, lng, acres, grows) in enumerate(FARMERS, 1):
        u = User(role=Role.farmer, name=name, phone=f"91000000{i:02d}", email=f"farmer{i}@demo.harvestcircle.in",
                 password_hash=hash_password(PASSWORD), is_demo=True, preferred_language="ta" if i % 2 else "en")
        db.add(u)
        db.flush()
        db.add(FarmerProfile(user_id=u.id, farm_name=f"[DEMO] {name.split()[0]}'s farm", farm_address=f"{village}, Coimbatore",
                             village=village, district="Coimbatore", state="Tamil Nadu", lat=lat, lng=lng,
                             location_source=LocationSource.manual, land_size_acres=acres, service_radius_km=30))
        db.flush()
        for g in grows:
            db.add(FarmerCrop(farmer_id=u.id, crop_id=crops[g].id, available_from=today - timedelta(days=10),
                              available_until=today + timedelta(days=45), weekly_capacity=80, lead_time_hours=12))
        farmers.append(u)

    consumers = []
    for i, (name, hood, lat, lng) in enumerate(CONSUMERS, 1):
        u = User(role=Role.consumer, name=name, phone=f"92000000{i:02d}", email=f"consumer{i}@demo.harvestcircle.in",
                 password_hash=hash_password(PASSWORD), is_demo=True)
        db.add(u)
        db.flush()
        db.add(ConsumerAddress(user_id=u.id, label="Home", address_line=f"{10 + i}, Demo Street, {hood}, Coimbatore",
                               neighbourhood=hood, city="Coimbatore", pincode="641002", lat=lat, lng=lng,
                               location_source=LocationSource.manual, is_default=True))
        consumers.append(u)

    agents = []
    for i, (name, vt, reg, status, lat, lng) in enumerate([
            ("Ravi Kumar", "two_wheeler", "TN37AB1234", ApprovalStatus.approved, 11.0168, 76.9680),
            ("Dinesh B", "three_wheeler", "TN38CD5678", ApprovalStatus.approved, 10.9900, 76.9600),
            ("Suresh T", "two_wheeler", "TN66EF9012", ApprovalStatus.pending, 11.0300, 77.0100)], 1):
        u = User(role=Role.agent, name=name, phone=f"93000000{i:02d}", email=f"agent{i}@demo.harvestcircle.in",
                 password_hash=hash_password(PASSWORD), is_demo=True)
        db.add(u)
        db.flush()
        db.add(AgentProfile(user_id=u.id, vehicle_type=vt, vehicle_reg_no=reg, operating_area="Coimbatore city",
                            base_lat=lat, base_lng=lng, approval_status=status,
                            is_available=status == ApprovalStatus.approved,
                            approved_at=now if status == ApprovalStatus.approved else None))
        agents.append(u)
    db.flush()

    def batch(farmer, crop, qty, price, days_ago=0, unit="kg", listed=True, valid_days=3, variety=None):
        c = crops[crop]
        v = next((x for x in c.varieties if x.name == variety), None) if variety else None
        b = InventoryBatch(batch_code=short_code("B", 8), farmer_id=farmer.id, crop_id=c.id,
                           variety_id=v.id if v else None, unit=unit, quantity_total=qty, price_per_unit=price,
                           harvest_date=today - timedelta(days=days_ago), is_listed=listed,
                           valid_until=now + timedelta(days=valid_days), fulfilment_mode="both",
                           description="[DEMO] Freshly harvested, no cold storage.", is_demo=True)
        db.add(b)
        db.flush()
        return b

    m, l, s, k, r = farmers
    b_tom_m = batch(m, "Tomato", 40, 28, variety="Local (Nattu)")
    batch(m, "Brinjal", 25, 36, variety="Varikathiri")
    batch(m, "Drumstick", 10, 60)
    b_tom_l = batch(l, "Tomato", 30, 25, variety="Hybrid")
    b_onion_l = batch(l, "Onion", 50, 42, days_ago=2, variety="Small onion (Sambar)")
    batch(l, "Green chilli", 8, 55)
    batch(s, "Onion", 200, 38, days_ago=3, variety="Bellary (Big)")
    batch(s, "Coconut", 300, 22, unit="piece", days_ago=1)
    b_brinjal_k = batch(k, "Brinjal", 30, 34, variety="Green long")
    batch(k, "Lady's finger", 20, 40)
    batch(r, "Tomato", 60, 26, variety="Round")
    batch(r, "Banana (Poovan)", 40, 55, unit="dozen")
    # Tomato stock that farmers keep unlisted (used to answer requests)
    batch(m, "Tomato", 20, 27, listed=False, variety="Local (Nattu)")
    db.commit()

    # ---- historical demo transactions through the real lifecycle ----
    def complete_listing_order(consumer, b, qty, agent, rating=None, comment=None):
        addr = consumer.addresses[0]
        line = orders.Line(farmer_id=b.farmer_id, crop_id=b.crop_id, variety_id=b.variety_id, quantity=qty,
                           unit=b.unit, price_per_unit=b.price_per_unit, batch_id=b.id)
        o = orders.create_order(db, consumer, "listing", [line], addr.address_line, addr.lat, addr.lng, today, None,
                                None, reserve_now=True)
        sub = o.suborders[0]
        orders.farmer_confirm(db, sub, db.get(User, b.farmer_id))
        delivery.accept(db, sub.assignment, agent)
        delivery.confirm_pickup(db, sub.assignment, agent, sub.pickup_qr_token)
        delivery.verify_otp(db, sub.assignment, agent, sub.delivery_otp)
        if rating:
            db.add(Review(suborder_id=sub.id, reviewer_id=consumer.id, farmer_id=b.farmer_id, rating=rating,
                          comment=comment))
        db.commit()
        return o

    complete_listing_order(consumers[0], b_brinjal_k, 3, agents[0], 5, "[DEMO] Very fresh brinjal.")
    complete_listing_order(consumers[1], b_onion_l, 5, agents[1], 4, "[DEMO] Good small onions.")
    complete_listing_order(consumers[3], b_tom_m, 4, agents[0], 5, None)

    # ---- an open group purchase in R.S. Puram (collecting) ----
    g = GroupPurchase(code=short_code("G", 6), creator_id=consumers[2].id, title="[DEMO] R.S. Puram weekly tomatoes",
                      crop_id=crops["Tomato"].id, unit="kg", neighbourhood="R.S. Puram", lat=11.0095, lng=76.9510,
                      join_radius_km=3, farmer_radius_km=30, target_quantity=60, min_participants=3,
                      min_total_quantity=15, join_deadline=now + timedelta(hours=20),
                      offer_deadline=now + timedelta(hours=36), fulfilment_date=today + timedelta(days=2),
                      window_start=time(7, 0), window_end=time(11, 0), is_demo=True)
    db.add(g)
    db.flush()
    for c, q, mp in ((consumers[2], 6, 32), (consumers[0], 4, 30)):
        a = c.addresses[0]
        db.add(GroupParticipant(group_id=g.id, consumer_id=c.id, quantity=q, max_price_per_unit=mp,
                                address_line=a.address_line, lat=a.lat, lng=a.lng))
    db.commit()

    n_prices = seed_prices(db)
    print(f"Seeded demo data: {len(farmers)} farmers, {len(consumers)} consumers, {len(agents)} agents, 1 admin; "
          f"{n_prices} real AGMARKNET price observations.")
    print(f"All demo passwords: {PASSWORD}")
    db.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--reset", action="store_true")
    seed(ap.parse_args().reset)
