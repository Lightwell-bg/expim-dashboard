#!/usr/bin/env bash
# Run the dashboard on Linux.
# Usage: bash scripts/run.sh [--fresh-demo] [--db PATH] [--build]
set -euo pipefail

FRESH_DEMO=0
BUILD=0
DB=""
while [ $# -gt 0 ]; do
    case "$1" in
        --fresh-demo) FRESH_DEMO=1 ;;
        --build) BUILD=1 ;;
        --db)
            [ $# -ge 2 ] || { echo "--db requires a path" >&2; exit 2; }
            DB="$2"
            shift
            ;;
        *) echo "Unknown argument: $1" >&2; exit 2 ;;
    esac
    shift
done

cd "$(dirname "$0")/.."

if [ ! -x .venv/bin/python ]; then
    echo "Creating virtual environment .venv ..."
    python3 -m venv .venv
    .venv/bin/python -m pip install -r backend/requirements.txt
fi

if [ "$BUILD" = 1 ] || [ ! -f frontend/dist/index.html ]; then
    echo "Building frontend ..."
    (cd frontend && npm install && npm run build)
fi

if [ "$FRESH_DEMO" = 1 ]; then
    # A new file name; no existing database is touched or deleted.
    export APP_DB_PATH="data/demo-$(date +%Y%m%d-%H%M%S).db"
elif [ -n "$DB" ]; then
    export APP_DB_PATH="$DB"
fi

echo "Database: ${APP_DB_PATH:-data/app.db (from config.ini)}"
echo "URL: http://127.0.0.1:8000  (stop with Ctrl+C)"

exec .venv/bin/python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
