# Build the React SPA first. A committed package-lock enables deterministic npm ci.
FROM node:22.16-alpine AS frontend-build
WORKDIR /app/frontend
COPY frontend/ ./
RUN if [ -f package-lock.json ]; then \
      npm ci --no-audit --no-fund; \
    else \
      echo "WARNING: package-lock.json missing; using npm install"; \
      npm install --no-audit --no-fund; \
    fi
RUN npm audit --audit-level=high
RUN npm run build

FROM python:3.13-slim AS app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1
WORKDIR /app
RUN apt-get update \
    && apt-get install -y --no-install-recommends fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --system edutrack \
    && useradd --system --gid edutrack --home-dir /nonexistent --shell /usr/sbin/nologin edutrack \
    && mkdir -p /app/media /app/staticfiles /app/backups \
    && chmod 700 /app/backups \
    && chown -R edutrack:edutrack /app
COPY . ./
RUN if [ -f requirements-hashed.lock.txt ]; then \
      python -m pip install --require-hashes -r requirements-hashed.lock.txt; \
    else \
      echo "WARNING: requirements-hashed.lock.txt missing; using exact-version lock"; \
      python -m pip install -r requirements.lock.txt; \
    fi
COPY --from=frontend-build --chown=edutrack:edutrack /app/static/react-build /app/static/react-build
USER edutrack
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
  CMD python -c "import urllib.request; req=urllib.request.Request('http://127.0.0.1:8000/api/v1/health/', headers={'X-Forwarded-Proto':'https'}); urllib.request.urlopen(req, timeout=3)" || exit 1
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "3", "--timeout", "60", "--access-logfile", "-", "--error-logfile", "-", "--capture-output"]
