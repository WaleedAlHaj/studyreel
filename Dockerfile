# One container for the public website: builds the React site, then serves it and the API from FastAPI.

# 1. Build the website
FROM node:22-slim AS frontend
WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# 2. Run the API (and serve the built website)
FROM python:3.13-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 \
    FRONTEND_DIR=/app/site \
    STUDYREEL_DATA_DIR=/app/data
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/app ./app
COPY --from=frontend /frontend/dist ./site
# Render sets PORT; 8000 when run anywhere else.
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
