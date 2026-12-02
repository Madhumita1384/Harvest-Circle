"""Bridge between the API and the trained GRU checkpoint (ml/artifacts).

Feature engineering and the network definition live in the shared `hc_forecast` package (ml/hc_forecast)
so training and serving use exactly the same code. If no checkpoint is present the API reports
`model_loaded: false` and the price endpoints say so — it never fabricates a forecast.
"""
import json
import logging
import sys
import threading
import time
from datetime import date
from pathlib import Path

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import PROJECT_DIR, settings
from .database import utcnow
from .models import PriceForecast, PriceObservation

sys.path.insert(0, str(PROJECT_DIR / "ml"))
log = logging.getLogger("harvestcircle.ml")


class ForecastService:
    def __init__(self) -> None:
        self._model = None
        self._lock = threading.Lock()
        self.meta: dict = {}
        self.error: str | None = None

    @property
    def loaded(self) -> bool:
        self._ensure()
        return self._model is not None

    def _ensure(self) -> None:
        if self._model is not None or self.error:
            return
        with self._lock:
            if self._model is not None or self.error:
                return
            try:
                from hc_forecast.predict import Forecaster
                ckpt = Path(settings.model_dir) / "gru_forecaster.pt"
                if not ckpt.exists():
                    self.error = f"No trained checkpoint at {ckpt}"
                    log.warning(self.error)
                    return
                self._model = Forecaster(ckpt)
                meta_p = Path(settings.model_dir) / "metadata.json"
                self.meta = json.loads(meta_p.read_text()) if meta_p.exists() else {}
                log.info("Loaded GRU checkpoint %s (version %s)", ckpt, self._model.version)
            except Exception as exc:  # pragma: no cover
                self.error = f"Model failed to load: {exc}"
                log.exception(self.error)

    @property
    def model(self):
        self._ensure()
        return self._model

    def history(self, db: Session, commodity: str, market: str, days: int | None = None) -> pd.DataFrame:
        stmt = select(PriceObservation).where(PriceObservation.commodity == commodity,
                                              PriceObservation.market == market).order_by(PriceObservation.obs_date)
        rows = db.scalars(stmt).all()
        df = pd.DataFrame([{"date": r.obs_date, "min_price": r.min_price, "max_price": r.max_price,
                            "modal_price": r.modal_price} for r in rows])
        if days and not df.empty:
            df = df[df["date"] >= df["date"].max() - pd.Timedelta(days=days)]
        return df

    def forecast(self, db: Session, commodity: str, market: str) -> dict:
        m = self.model
        if m is None:
            return {"available": False, "reason": self.error or "Model not loaded"}
        if not m.supports(commodity, market):
            return {"available": False, "reason": f"The model was not trained for {commodity} at {market}."}
        hist = self.history(db, commodity, market)
        if hist.empty:
            return {"available": False, "reason": "No price history loaded for this market."}
        last = hist["date"].max()
        cached = db.scalar(select(PriceForecast).where(PriceForecast.commodity == commodity,
                                                       PriceForecast.market == market,
                                                       PriceForecast.data_last_date == last,
                                                       PriceForecast.model_version == m.version))
        if cached:
            horizon, latency = cached.horizon, cached.latency_ms
        else:
            t0 = time.perf_counter()
            result = m.predict(commodity, market, hist)
            latency = round((time.perf_counter() - t0) * 1000, 2)
            if not result.get("available"):
                return result
            horizon = result["horizon"]
            db.add(PriceForecast(commodity=commodity, market=market, model_version=m.version, data_last_date=last,
                                 horizon=horizon, latency_ms=latency))
            db.commit()
        staleness = (date.today() - last).days
        return {"available": True, "commodity": commodity, "market": market, "unit": "₹/quintal",
                "model_version": m.version, "data_last_date": last.isoformat(), "data_age_days": staleness,
                "horizon": horizon, "inference_latency_ms": latency,
                "test_metrics": m.series_metrics(commodity, market),
                "stale_warning": staleness > 14,
                "disclaimer": "Indicative wholesale (mandi) modal price forecast from historical AGMARKNET data. "
                              "Not a guaranteed or retail price; farmers set their own prices."}


forecaster = ForecastService()
