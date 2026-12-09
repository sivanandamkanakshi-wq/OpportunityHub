# ---- Stage 1: build the React frontend ----
FROM node:20-alpine AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# ---- Stage 2: Flask serves the API and the built frontend ----
FROM python:3.12-slim
WORKDIR /app
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY backend/ backend/
COPY --from=web /web/dist frontend/dist

ENV OPPORTUNITYHUB_DB_PATH=/data/opportunityhub.db \
    OPPORTUNITYHUB_COOKIE_SECURE=1
RUN mkdir -p /data
EXPOSE 8000
# One worker because the database is SQLite; threads handle concurrency.
CMD ["sh", "-c", "gunicorn --chdir backend --bind 0.0.0.0:${PORT:-8000} --workers 1 --threads 4 app:app"]
