#!/bin/bash
# =============================================================================
# Horilla HRMS – Container entrypoint
# =============================================================================
set -e

# ── 1. Wait for PostgreSQL to accept connections ──────────────────────────────
echo "[entrypoint] Waiting for database..."
MAX_RETRIES=30
RETRY=0

until python3 - <<'EOF'
import sys, os
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "horilla.settings")
import django
django.setup()
from django.db import connection
try:
    connection.ensure_connection()
    sys.exit(0)
except Exception:
    sys.exit(1)
EOF
do
    RETRY=$((RETRY + 1))
    if [ "$RETRY" -ge "$MAX_RETRIES" ]; then
        echo "[entrypoint] ERROR: Database not available after $MAX_RETRIES attempts. Aborting."
        exit 1
    fi
    echo "[entrypoint] Database not ready (attempt $RETRY/$MAX_RETRIES) – retrying in 2 s..."
    sleep 2
done

echo "[entrypoint] Database is ready."

# ── 2. Apply pending migrations ───────────────────────────────────────────────
# NOTE: We only run 'migrate', never 'makemigrations'.
#       Migrations must be generated locally and committed to version control.
echo "[entrypoint] Running migrations..."
python3 manage.py migrate --noinput

# ── 3. Compile translation files ─────────────────────────────────────────────
echo "[entrypoint] Compiling messages..."
python3 manage.py compilemessages --ignore=".venv" || echo "[entrypoint] WARN: compilemessages failed (non-fatal)"

# ── 4. Collect static files ───────────────────────────────────────────────────
echo "[entrypoint] Collecting static files..."
python3 manage.py collectstatic --noinput --clear

# ── 5. Create default admin user (idempotent) ─────────────────────────────────
echo "[entrypoint] Ensuring admin user exists..."
python3 manage.py createhorillauser \
    --first_name admin \
    --last_name admin \
    --username admin \
    --password admin \
    --email admin@example.com \
    --phone 1234567890 \
    || echo "[entrypoint] WARN: createhorillauser failed (user may already exist)"

# ── 6. Start Gunicorn ─────────────────────────────────────────────────────────
# Workers: WEB_CONCURRENCY env var, default = 2×CPU + 1 (Gunicorn recommendation)
WORKERS="${WEB_CONCURRENCY:-$(python3 -c 'import multiprocessing; print(2 * multiprocessing.cpu_count() + 1)')}"
TIMEOUT="${GUNICORN_TIMEOUT:-120}"

echo "[entrypoint] Starting Gunicorn with $WORKERS workers (timeout ${TIMEOUT}s)..."

exec gunicorn horilla.wsgi:application \
    --bind 0.0.0.0:8000 \
    --workers "$WORKERS" \
    --worker-class sync \
    --timeout "$TIMEOUT" \
    --keep-alive 5 \
    --log-level "${GUNICORN_LOG_LEVEL:-warning}" \
    --access-logfile - \
    --error-logfile -
