# HarvestCircle — single-service image: React frontend + FastAPI backend + trained GRU model.
#   docker build -t harvestcircle .   then   docker run -p 8000:8000 -e DATABASE_URL=... -e JWT_SECRET=... harvestcircle

# ---- 1. build the React app ----
FROM node:22-alpine AS web
WORKDIR /web
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
# empty VITE_API_URL = same origin as the API
RUN npm run build

# ---- 2. backend + model ----
FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 STATIC_DIR=/app/frontend_dist ENVIRONMENT=production
WORKDIR /app

COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir torch==2.15.0 --index-url https://download.pytorch.org/whl/cpu \
 && grep -v '^torch' backend/requirements.txt > /tmp/req.txt \
 && pip install --no-cache-dir -r /tmp/req.txt

COPY backend/ backend/
COPY ml/hc_forecast/ ml/hc_forecast/
COPY ml/artifacts/ ml/artifacts/
COPY ml/data/processed/ ml/data/processed/
COPY ml/data/markets.json ml/data/markets.json
COPY --from=web /web/dist /app/frontend_dist

WORKDIR /app/backend
EXPOSE 8000
# migrate → load demo data + real AGMARKNET prices (idempotent) → serve website + API on $PORT
CMD alembic upgrade head && python -m app.seed && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips="*"
