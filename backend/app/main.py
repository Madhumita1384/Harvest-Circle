import asyncio
import logging
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import IntegrityError

from .config import settings
from .routers import (admin, auth, dashboards, delivery, feedback, geo, groups, listings, notifications, orders,
                      prices, profile, requests)
from .services.realtime import hub
from .services.sweeper import sweeper_loop

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("harvestcircle")


@asynccontextmanager
async def lifespan(app: FastAPI):
    hub.loop = asyncio.get_running_loop()
    task = asyncio.create_task(sweeper_loop()) if settings.background_sweep_seconds > 0 else None
    yield
    if task:
        task.cancel()


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="Demand-driven marketplace connecting Indian farmers and consumers, with a GRU price-forecasting "
                "model trained on AGMARKNET data. All business endpoints live under /api.",
    lifespan=lifespan,
)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_list, allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])


@app.middleware("http")
async def timing(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    ms = (time.perf_counter() - start) * 1000
    response.headers["X-Response-Time-ms"] = f"{ms:.1f}"
    if request.url.path.startswith("/api"):
        log.info("%s %s -> %s (%.1f ms)", request.method, request.url.path, response.status_code, ms)
    return response


FRIENDLY_FIELD = {"pincode": "PIN code must be exactly 6 digits", "otp": "OTP must be 6 digits",
                  "email": "Enter a valid email address, e.g. name@gmail.com",
                  "password": "Password must be at least 8 characters"}


@app.exception_handler(RequestValidationError)
async def validation_handler(request: Request, exc: RequestValidationError):
    """Same structure as FastAPI's default 422, but with plain-language messages."""
    out = []
    for e in exc.errors():
        field = str(e.get("loc", [""])[-1])
        msg = str(e.get("msg", "Invalid value")).removeprefix("Value error, ")
        if e.get("type") == "string_pattern_mismatch" or (field == "email" and "email" in msg.lower()) \
                or (field == "password" and e.get("type") == "string_too_short"):
            msg = FRIENDLY_FIELD.get(field, f"{field.replace('_', ' ').capitalize()} has an invalid format")
        out.append({"loc": e.get("loc"), "msg": msg, "type": e.get("type")})
    return JSONResponse(status_code=422, content={"detail": out})


@app.exception_handler(IntegrityError)
async def integrity_handler(request: Request, exc: IntegrityError):
    log.warning("integrity error on %s: %s", request.url.path, exc.orig)
    return JSONResponse(status_code=409, content={"detail": "This action conflicts with existing data "
                                                            "(duplicate or stock no longer available)."})


@app.exception_handler(Exception)
async def unhandled(request: Request, exc: Exception):
    log.exception("unhandled error on %s", request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Something went wrong. Please try again."})


for r in (auth, profile, listings, requests, groups, orders, delivery, admin, feedback, notifications, dashboards,
          prices, geo):
    app.include_router(r.router, prefix="/api")

Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=settings.upload_dir), name="uploads")


@app.get("/api/health", tags=["meta"])
def health():
    from .ml_service import forecaster
    return {"status": "ok", "model_loaded": forecaster.loaded, "environment": settings.environment}


# Single-service deployment: serve the built React app (frontend/dist) from the same origin as the API.
_static = Path(settings.static_dir) if settings.static_dir else None
if _static and (_static / "index.html").exists():
    from fastapi.responses import FileResponse

    app.mount("/assets", StaticFiles(directory=_static / "assets"), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa(full_path: str):
        if full_path.startswith(("api/", "uploads/")):
            return JSONResponse(status_code=404, content={"detail": "Not found"})
        candidate = (_static / full_path).resolve()
        if full_path and candidate.is_file() and _static.resolve() in candidate.parents:
            return FileResponse(candidate)  # favicon.svg etc.
        return FileResponse(_static / "index.html")  # client-side routes like /consumer/orders/5
