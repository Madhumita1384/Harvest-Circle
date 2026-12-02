"""Geospatial helpers.

The prototype runs on SQLite, so radius search = bounding-box pre-filter in SQL (uses the lat/lng
indexes) followed by exact Haversine distance in Python. On PostgreSQL + PostGIS the same queries can
be replaced by ST_DWithin on a geography column (see docs/ARCHITECTURE.md); the service API is unchanged.
"""
import math

EARTH_RADIUS_KM = 6371.0088
AVG_SPEED_KMPH = 22.0  # conservative urban/peri-urban two-wheeler speed used for ETA estimates


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(a))


def bounding_box(lat: float, lng: float, radius_km: float) -> tuple[float, float, float, float]:
    dlat = radius_km / 111.32
    dlng = radius_km / (111.32 * max(math.cos(math.radians(lat)), 0.01))
    return lat - dlat, lat + dlat, lng - dlng, lng + dlng


def within_box(column_lat, column_lng, lat: float, lng: float, radius_km: float):
    lo_lat, hi_lat, lo_lng, hi_lng = bounding_box(lat, lng, radius_km)
    return [column_lat.between(lo_lat, hi_lat), column_lng.between(lo_lng, hi_lng)]


def eta_minutes(distance_km: float) -> int:
    # Road distance is typically ~1.3x straight-line distance
    return max(5, round(distance_km * 1.3 / AVG_SPEED_KMPH * 60))


def valid_coords(lat: float, lng: float) -> bool:
    return -90 <= lat <= 90 and -180 <= lng <= 180
