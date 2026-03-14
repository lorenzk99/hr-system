# =============================================================================
# Horilla HRMS – Production Dockerfile
# =============================================================================
# Multi-layer cache strategy:
#   1. System dependencies  (changes rarely)
#   2. Python dependencies  (changes on requirements.txt update)
#   3. Application code     (changes on every commit)

FROM python:3.10-slim-bullseye

# Prevent Python from writing .pyc files and enable unbuffered stdout/stderr
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# ── System dependencies ───────────────────────────────────────────────────────
RUN apt-get update && apt-get install -y --no-install-recommends \
    # Cairo (SVG / PDF rendering via xhtml2pdf, svglib)
    libcairo2-dev \
    # Build tools for C-extension packages
    gcc \
    g++ \
    # XML / XSLT (lxml)
    libxml2-dev \
    libxslt1-dev \
    # Font rendering (reportlab, xhtml2pdf)
    libfreetype6-dev \
    libffi-dev \
    # Django i18n: compilemessages needs gettext
    gettext \
    # wkhtmltopdf: used by pdfkit for HTML→PDF conversion
    wkhtmltopdf \
    # Clean up apt caches to keep image lean
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# ── Python dependencies (cached layer) ────────────────────────────────────────
# Copy only requirements first so this layer is only rebuilt when deps change.
COPY requirements.txt .
RUN pip install -r requirements.txt

# ── Application code ──────────────────────────────────────────────────────────
COPY . .

RUN chmod +x /app/entrypoint.sh

# ── Non-root user (security best practice) ────────────────────────────────────
RUN addgroup --system horilla && adduser --system --ingroup horilla horilla \
    && chown -R horilla:horilla /app

USER horilla

EXPOSE 8000

# Default CMD – overridden by docker-compose via the `command` key
CMD ["sh", "/app/entrypoint.sh"]
