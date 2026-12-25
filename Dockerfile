# Multi-stage lightweight Dockerfile for RIPPLE (single-origin FastAPI + Vite static build)
FROM node:20-slim AS frontend-builder
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.11-slim AS runtime
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN groupadd --system ripple && useradd --system --gid ripple --home-dir /app ripple

COPY backend/pyproject.toml /app/backend/
RUN pip install --no-cache-dir \
    "fastapi>=0.115.0,<1.0.0" \
    "uvicorn[standard]>=0.30.0,<1.0.0" \
    "pydantic>=2.10.0,<3.0.0" \
    "httpx>=0.28.0,<1.0.0" \
    "sqlalchemy>=2.0.35,<3.0.0" \
    "psycopg[binary]>=3.2.0,<4.0.0" \
    "python-multipart>=0.0.12,<1.0.0" \
    "python-dotenv>=1.0.1,<2.0.0" \
    "rapidfuzz>=3.9.0,<4.0.0"

COPY backend/app /app/backend/app
COPY --from=frontend-builder /app/frontend/dist /app/frontend/dist
RUN mkdir -p /app/data && chown -R ripple:ripple /app

USER ripple
WORKDIR /app/backend
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import os, urllib.request; port = os.environ.get('PORT', '8000'); urllib.request.urlopen('http://127.0.0.1:' + port + '/api/health', timeout=3)" || exit 1
CMD ["sh", "-c", "python -m app.db.seed && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
