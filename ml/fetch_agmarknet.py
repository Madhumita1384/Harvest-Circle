"""Download historical AGMARKNET mandi prices from the Open Government Data (OGD) platform.

Resource: "Variety-wise Daily Market Prices Data of Commodity"
          https://www.data.gov.in/resource/variety-wise-daily-market-prices-data-commodity
          (resource id 35985678-0d79-46b4-9ed6-6f13308a1d24)

The data.gov.in public sample key returns only 10 records per call and is rate-limited (HTTP 429), so
this script pages sequentially with pacing, backs off on 429/5xx, and checkpoints progress so it can be
resumed. Set DATA_GOV_API_KEY to a personal (free) key to use 1000-record pages.

Raw records are written unchanged to ml/data/raw/<commodity>_<district>.csv.

Usage:
    python ml/fetch_agmarknet.py                      # default scope
    python ml/fetch_agmarknet.py --commodity Tomato --district Coimbatore
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

RESOURCE_ID = "35985678-0d79-46b4-9ed6-6f13308a1d24"
PUBLIC_SAMPLE_KEY = "579b464db66ec23bdd000001cdd3946e44ce4aad7209ff7b23ac571b"
BASE = f"https://api.data.gov.in/resource/{RESOURCE_ID}"
RAW_DIR = Path(__file__).parent / "data" / "raw"

DEFAULT_SCOPE = [(c, d, "Tamil Nadu") for c in ("Tomato", "Onion", "Brinjal")
                 for d in ("Coimbatore", "Madurai", "Salem", "Dindigul")]


def _load_env() -> None:
    env = Path(__file__).parent / ".env"
    if env.exists():
        for line in env.read_text().splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())
FIELDS = ["State", "District", "Market", "Commodity", "Variety", "Grade",
          "Arrival_Date", "Min_Price", "Max_Price", "Modal_Price", "Commodity_Code"]


def _get(params: dict, pace: float) -> dict:
    # The OGD gateway returns 502 when filter brackets are percent-encoded, so keep "[]" literal.
    url = BASE + "?" + urllib.parse.urlencode(params, safe="[]", quote_via=urllib.parse.quote)
    wait = max(pace, 1.0)
    for attempt in range(12):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "HarvestCircle-research/1.0"})
            with urllib.request.urlopen(req, timeout=120) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            if exc.code not in (429, 500, 502, 503, 504):
                raise
            err = f"HTTP {exc.code}"
        except Exception as exc:
            err = str(exc)
        wait = min(wait * 2, 300)
        print(f"  {err}; backing off {wait:.0f}s (attempt {attempt + 1})", flush=True)
        time.sleep(wait)
    raise RuntimeError(f"Gave up: {url}")


def fetch(commodity: str, district: str, state: str, key: str, pace: float) -> Path:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    stem = f"{commodity.lower()}_{district.lower()}"
    out, partial = RAW_DIR / f"{stem}.csv", RAW_DIR / f"{stem}.partial.jsonl"
    page = 10 if key == PUBLIC_SAMPLE_KEY else 1000
    params = {"api-key": key, "format": "json", "limit": page, "filters[Commodity]": commodity,
              "filters[District]": district, "filters[State]": state}
    # NB: server-side sort[Arrival_Date]=asc consistently returns HTTP 502, so pages are fetched in the
    # API's default order; duplicates/ordering are handled in preprocessing.

    done_offsets: set[int] = set()
    if partial.exists():
        for line in partial.read_text(encoding="utf-8").splitlines():
            done_offsets.add(json.loads(line)["offset"])

    first = _get({**params, "offset": 0}, pace)
    total, step = int(first.get("total", 0)), int(first.get("limit", page)) or page
    print(f"{commodity}/{district}: {total} records, page {step}, resuming with {len(done_offsets)} pages done",
          flush=True)
    with partial.open("a", encoding="utf-8") as fh:
        if 0 not in done_offsets:
            fh.write(json.dumps({"offset": 0, "records": first.get("records", [])}) + "\n")
        for i, off in enumerate(range(step, total, step)):
            if off in done_offsets:
                continue
            time.sleep(pace)
            recs = _get({**params, "offset": off}, pace).get("records", [])
            fh.write(json.dumps({"offset": off, "records": recs}) + "\n")
            fh.flush()
            if i % 50 == 0:
                print(f"  offset {off}/{total}", flush=True)

    rows = []
    for line in partial.read_text(encoding="utf-8").splitlines():
        rows.extend(json.loads(line)["records"])
    with out.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    partial.unlink()
    print(f"  saved {len(rows)} rows -> {out}", flush=True)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--commodity")
    ap.add_argument("--district")
    ap.add_argument("--state", default="Tamil Nadu")
    ap.add_argument("--pace", type=float, default=2.0, help="seconds between calls")
    args = ap.parse_args()
    _load_env()
    key = os.environ.get("DATA_GOV_API_KEY", PUBLIC_SAMPLE_KEY)
    scope = [(args.commodity, args.district, args.state)] if args.commodity else DEFAULT_SCOPE
    for c, d, s in scope:
        if (RAW_DIR / f"{c.lower()}_{d.lower()}.csv").exists():
            print(f"skip existing {c}/{d}")
            continue
        fetch(c, d, s, key, args.pace)
    meta = {"source": "data.gov.in / AGMARKNET", "resource_id": RESOURCE_ID,
            "downloaded_at": time.strftime("%Y-%m-%dT%H:%M:%S"), "scope": scope}
    (RAW_DIR / "_download_meta.json").write_text(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
