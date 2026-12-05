FROM node:20-bookworm-slim AS frontend-build

WORKDIR /workspace/frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.11-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    AUTH_COOKIE_SECURE=true

RUN apt-get update \
    && apt-get install -y --no-install-recommends libegl1 libgles2 libgl1 libglib2.0-0 libgomp1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY backend/requirements.txt ./backend/requirements.txt
RUN python -m pip install --no-cache-dir -r backend/requirements.txt
COPY backend/app ./backend/app
COPY backend/models ./backend/models
COPY --from=frontend-build /workspace/frontend/dist ./frontend/dist

WORKDIR /app/backend

CMD ["sh", "-c", "if [ -z \"${APP_PIN:-${APP_PASSWORD:-}}\" ]; then echo 'APP_PIN must be set before starting the private deployment.' >&2; exit 1; fi; exec uvicorn app.main:app --host 0.0.0.0 --port \"${PORT:-8000}\""]
