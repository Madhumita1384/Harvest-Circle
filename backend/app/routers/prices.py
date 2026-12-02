"""Market price history (AGMARKNET) and GRU forecasts — reference information only."""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..ml_service import forecaster
from ..models import Crop, PriceObservation
from ..services.geo import haversine_km
from ..services.markets import market_coords

router = APIRouter(prefix="/prices", tags=["price insights (deep learning)"])


@router.get("/series")
def series(db: Session = Depends(get_db)):
    rows = db.execute(select(PriceObservation.commodity, PriceObservation.market, PriceObservation.district,
                             func.count(), func.min(PriceObservation.obs_date), func.max(PriceObservation.obs_date))
                      .group_by(PriceObservation.commodity, PriceObservation.market, PriceObservation.district)).all()
    m = forecaster.model
    return [{"commodity": c, "market": mk, "district": d, "observations": n, "first_date": a.isoformat(),
             "last_date": b.isoformat(), "forecast_supported": bool(m and m.supports(c, mk)),
             "coords": market_coords(mk)} for c, mk, d, n, a, b in rows]


@router.get("/history")
def history(commodity: str, market: str, days: int = Query(180, ge=7, le=3650), db: Session = Depends(get_db)):
    df = forecaster.history(db, commodity, market, days)
    if df.empty:
        raise HTTPException(404, "No price history for this commodity/market")
    return {"commodity": commodity, "market": market, "unit": "₹/quintal", "source": "AGMARKNET via data.gov.in",
            "points": [{"date": r.date.isoformat(), "min": r.min_price, "max": r.max_price, "modal": r.modal_price}
                       for r in df.itertuples()]}


@router.get("/forecast")
def forecast(commodity: str, market: str, db: Session = Depends(get_db)):
    return forecaster.forecast(db, commodity, market)


@router.get("/reference")
def reference(crop_id: int, lat: float | None = None, lng: float | None = None, db: Session = Depends(get_db)):
    """Nearest trained market for a crop + latest price + forecast, converted to ₹/kg for convenience."""
    crop = db.get(Crop, crop_id)
    if not crop or not crop.agmarknet_name:
        return {"available": False, "reason": "No AGMARKNET market data is mapped to this crop."}
    markets = db.execute(select(PriceObservation.market, func.max(PriceObservation.obs_date))
                         .where(PriceObservation.commodity == crop.agmarknet_name)
                         .group_by(PriceObservation.market)).all()
    m = forecaster.model
    candidates = []
    for mk, last in markets:
        c = market_coords(mk)
        dist = haversine_km(lat, lng, c["lat"], c["lng"]) if (c and lat is not None and lng is not None) else None
        candidates.append((dist if dist is not None else 1e9, -last.toordinal(), mk, dist,
                           bool(m and m.supports(crop.agmarknet_name, mk))))
    if not candidates:
        return {"available": False, "reason": f"No market price history for {crop.name} yet."}
    candidates.sort(key=lambda x: (not x[4], x[0], x[1]))
    _, _, market, dist, _ = candidates[0]
    latest = db.scalar(select(PriceObservation).where(PriceObservation.commodity == crop.agmarknet_name,
                                                      PriceObservation.market == market)
                       .order_by(PriceObservation.obs_date.desc()).limit(1))
    fc = forecaster.forecast(db, crop.agmarknet_name, market)
    per_kg = lambda v: round(v / 100, 2) if v is not None else None  # noqa: E731  (1 quintal = 100 kg)
    out = {"available": True, "crop": crop.name, "commodity": crop.agmarknet_name, "market": market,
           "market_distance_km": round(dist, 1) if dist is not None else None,
           "latest": {"date": latest.obs_date.isoformat(), "modal_per_kg": per_kg(latest.modal_price),
                      "min_per_kg": per_kg(latest.min_price), "max_per_kg": per_kg(latest.max_price)},
           "forecast": None, "forecast_note": fc.get("reason") if not fc.get("available") else None,
           "disclaimer": "Wholesale mandi reference only. Retail/farm-gate prices differ. You decide your price."}
    if fc.get("available"):
        out["forecast"] = {**fc, "horizon_per_kg": [{"date": h["date"], "p10": per_kg(h["p10"]),
                                                     "p50": per_kg(h["p50"]), "p90": per_kg(h["p90"])}
                                                    for h in fc["horizon"]]}
    return out


@router.get("/model-info")
def model_info():
    if not forecaster.loaded:
        return {"loaded": False, "reason": forecaster.error}
    return {"loaded": True, **forecaster.meta}
