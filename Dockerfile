# Multi-stage Dockerfile for single-URL cloud deployment (Render / Railway / Fly.io)
# Builds the React dashboard, generates modeling splits & trains the ML artifact, and serves both via FastAPI.

FROM node:22-alpine AS frontend-builder
WORKDIR /frontend
COPY frontend/package*.json ./
RUN npm install
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends gcc libpq-dev git && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
COPY --from=frontend-builder /frontend/dist /app/frontend/dist

# Generate reproducible modeling splits and train serialized model into the image
RUN python data/generate_data.py --records 60000 --festival-records 5000 --modeling-rows 60000 \
    && python backend/ml/train.py \
    && rm -f data/raw/deliveries_synthetic.csv

ARG GIT_COMMIT_SHA=unknown
ENV GIT_COMMIT_SHA=${GIT_COMMIT_SHA}
ENV PYTHONUNBUFFERED=1

EXPOSE 8000

CMD ["sh", "-c", "uvicorn backend.app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
