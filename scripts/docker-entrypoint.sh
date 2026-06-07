#!/bin/sh
set -e

DB_PATH="${CHATBOT_DB_PATH:-database/ecommerce.db}"

if [ ! -f "$DB_PATH" ]; then
    echo "Initialising database..."
    python database/setup_db.py
else
    echo "Database already present at $DB_PATH, skipping initialisation."
fi

echo "Starting chatbot API..."
LOG_LEVEL_LOWER=$(echo "${LOG_LEVEL:-info}" | tr '[:upper:]' '[:lower:]')
exec uvicorn chatbot.api:app \
    --host 0.0.0.0 \
    --port "${APP_PORT:-8000}" \
    --log-level "$LOG_LEVEL_LOWER"
