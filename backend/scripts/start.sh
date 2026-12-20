#!/bin/sh
set -eu

if [ -n "${MODEL_BUNDLE_DIR:-}" ]; then
    if ! python /app/scripts/ensure_model_bundle.py; then
        echo "WARNING: Model bundle unavailable or unverified; FastAPI will fail closed on /health/ready." >&2
    fi
fi

if [ -n "${DATABASE_URL:-}" ]; then
    alembic upgrade head
fi

exec uvicorn app.main:app \
    --host 0.0.0.0 \
    --port "${PORT:-8000}" \
    --workers "${UVICORN_WORKERS:-1}"
