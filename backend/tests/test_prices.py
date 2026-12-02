from datetime import date, timedelta

from app.models import PriceObservation


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok" and isinstance(body["model_loaded"], bool)
    assert float(r.headers["X-Response-Time-ms"]) >= 0


def test_model_info_shape(client):
    r = client.get("/api/prices/model-info")
    assert r.status_code == 200
    body = r.json()
    assert isinstance(body["loaded"], bool)
    if not body["loaded"]:
        assert body["reason"]


def test_forecast_unknown_series_explains(client):
    r = client.get("/api/prices/forecast", params={"commodity": "Unobtainium", "market": "Nowhere"})
    assert r.status_code == 200
    body = r.json()
    assert body["available"] is False and body["reason"]


def test_reference_without_data(world, client):
    carrot = client.get("/api/prices/reference", params={"crop_id": world.crops["Carrot"]}).json()
    assert carrot == {"available": False, "reason": "No AGMARKNET market data is mapped to this crop."}
    tomato = client.get("/api/prices/reference", params={"crop_id": world.crops["Tomato"]}).json()
    assert tomato["available"] is False and tomato["reason"]


def test_history_and_reference_with_observations(world, db, client):
    start = date(2025, 1, 1)
    for i in range(30):
        db.add(PriceObservation(commodity="Tomato", state="Tamil Nadu", district="Coimbatore", market="Coimbatore",
                                obs_date=start + timedelta(days=i), min_price=1000 + i, max_price=2000 + i,
                                modal_price=1500 + i))
    db.commit()
    assert client.get("/api/prices/history", params={"commodity": "Tomato", "market": "Nope"}).status_code == 404
    h = client.get("/api/prices/history", params={"commodity": "Tomato", "market": "Coimbatore", "days": 7}).json()
    assert len(h["points"]) == 8 and h["points"][-1]["modal"] == 1529
    series = client.get("/api/prices/series").json()
    assert series[0]["observations"] == 30 and isinstance(series[0]["forecast_supported"], bool)
    ref = client.get("/api/prices/reference", params={"crop_id": world.crops["Tomato"], "lat": 11.0,
                                                      "lng": 76.96}).json()
    assert ref["available"] is True and ref["market"] == "Coimbatore"
    assert ref["latest"]["modal_per_kg"] == 15.29
    if ref["forecast"] is None:
        assert ref["forecast_note"]
    else:
        assert ref["forecast"]["horizon_per_kg"]
