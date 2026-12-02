# Build from the repository root:  docker build -f deploy/backend.Dockerfile -t harvestcircle-api .
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir torch==2.15.0 --index-url https://download.pytorch.org/whl/cpu \
 && grep -v '^torch' backend/requirements.txt > /tmp/req.txt \
 && pip install --no-cache-dir -r /tmp/req.txt

# Backend code + the shared forecasting package, trained checkpoint and cleaned real price data
COPY backend/ backend/
COPY ml/hc_forecast/ ml/hc_forecast/
COPY ml/artifacts/ ml/artifacts/
COPY ml/data/processed/ ml/data/processed/
COPY ml/data/markets.json ml/data/markets.json

WORKDIR /app/backend
EXPOSE 8000
# Migrate, load demo data + real AGMARKNET prices (idempotent), then serve
CMD alembic upgrade head && python -m app.seed && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers
