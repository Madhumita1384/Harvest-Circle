"""Address search and reverse geocoding (OpenStreetMap Nominatim), proxied through the API.

Proxying lets us send a proper User-Agent, restrict results to India, cache answers and respect
Nominatim's usage policy (max ~1 request/second). Users can always place the pin manually instead.
"""
import json
import threading
import time
import urllib.parse
import urllib.request
from functools import lru_cache

from fastapi import APIRouter, HTTPException, Query

router = APIRouter(prefix="/geo", tags=["location"])
NOMINATIM = "https://nominatim.openstreetmap.org"
_lock = threading.Lock()
_last_call = [0.0]


def _fetch(path: str, params: dict) -> object:
    with _lock:  # global 1 req/s throttle
        wait = 1.0 - (time.monotonic() - _last_call[0])
        if wait > 0:
            time.sleep(wait)
        _last_call[0] = time.monotonic()
    url = f"{NOMINATIM}/{path}?{urllib.parse.urlencode({**params, 'format': 'jsonv2'})}"
    req = urllib.request.Request(url, headers={"User-Agent": "HarvestCircle-prototype/1.0 (academic project)",
                                               "Accept-Language": "en"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception:
        raise HTTPException(503, "Address lookup is unavailable right now. Please tap your location on the map.")


def _parts(addr: dict) -> dict:
    village = (addr.get("village") or addr.get("hamlet") or addr.get("suburb") or addr.get("town")
               or addr.get("neighbourhood") or addr.get("city_district") or addr.get("city"))
    district = addr.get("state_district") or addr.get("county") or addr.get("city")
    if district:
        district = district.replace(" District", "").replace(" district", "")
    return {"village": village, "district": district, "state": addr.get("state"),
            "pincode": addr.get("postcode"), "city": addr.get("city") or addr.get("town")}


@lru_cache(maxsize=512)
def _search(q: str) -> list:
    rows = _fetch("search", {"q": q, "countrycodes": "in", "addressdetails": 1, "limit": 6})
    return [{"label": r.get("display_name"), "lat": float(r["lat"]), "lng": float(r["lon"]),
             **_parts(r.get("address", {}))} for r in rows]


@lru_cache(maxsize=1024)
def _reverse(lat: float, lng: float) -> dict:
    r = _fetch("reverse", {"lat": lat, "lon": lng, "addressdetails": 1, "zoom": 16})
    if not isinstance(r, dict) or "error" in r:
        return {"label": None}
    return {"label": r.get("display_name"), **_parts(r.get("address", {}))}


@router.get("/search")
def search(q: str = Query(min_length=3, max_length=120)):
    """Find a village / area / town / PIN code in India."""
    return _search(q.strip().lower())


@router.get("/reverse")
def reverse(lat: float = Query(ge=6, le=38), lng: float = Query(ge=68, le=98)):
    """Turn map coordinates into village, district, state and PIN (within India's bounding box)."""
    return _reverse(round(lat, 5), round(lng, 5))
