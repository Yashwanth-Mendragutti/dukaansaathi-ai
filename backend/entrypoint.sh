#!/bin/sh
set -e

mkdir -p /app/data /app/hf_cache

echo "Running Alembic migrations..."
alembic upgrade head

echo "Seeding demo data (idempotent)..."
python scripts/seed_demo.py

echo "Starting Uvicorn..."
exec uvicorn app.main:app --host 0.0.0.0 --port 8000
