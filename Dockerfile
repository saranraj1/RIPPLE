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
RUN python -c "import tomllib, subprocess, sys; data=tomllib.load(open('/app/backend/pyproject.toml','rb')); deps=list(data['project']['dependencies'])+list(data['project']['optional-dependencies']['postgres']); subprocess.check_call([sys.executable,'-m','pip','install','--no-cache-dir',*deps])"

COPY backend/app /app/backend/app
COPY --from=frontend-builder /app/frontend/dist /app/frontend/dist
RUN mkdir -p /app/data && chown -R ripple:ripple /app

USER ripple
WORKDIR /app/backend
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import os, urllib.request; exec(\"with urllib.request.urlopen('http://127.0.0.1:' + os.environ.get('PORT', '8000') + '/api/health', timeout=3) as r: r.read(1)\")" || exit 1
CMD ["sh", "-c", "python -m app.db.seed && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
