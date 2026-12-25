# Multi-stage lightweight Dockerfile for RIPPLE (single-origin FastAPI + Vite static build)
FROM node:20-slim AS frontend-builder
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm install
COPY frontend/ ./
RUN npm run build

FROM python:3.11-slim AS runtime
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY backend/pyproject.toml /app/backend/
RUN pip install --no-cache-dir \
    fastapi "uvicorn[standard]" pydantic httpx sqlalchemy python-multipart python-dotenv rapidfuzz

COPY backend/app /app/backend/app
COPY --from=frontend-builder /app/frontend/dist /app/frontend/dist

WORKDIR /app/backend
EXPOSE 8000
CMD ["sh", "-c", "python -m app.db.seed && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
