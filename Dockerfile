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
    fastapi "uvicorn[standard]" pydantic httpx sqlalchemy python-multipart python-dotenv rapidfuzz

COPY backend/app /app/backend/app
COPY --from=frontend-builder /app/frontend/dist /app/frontend/dist
RUN chown -R ripple:ripple /app

USER ripple
WORKDIR /app/backend
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"PORT\", \"8000\")}/api/health', timeout=3)" || exit 1
CMD ["sh", "-c", "python -m app.db.seed && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
