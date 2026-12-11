# syntax=docker/dockerfile:1
FROM node:22-bookworm-slim AS assets
WORKDIR /build
COPY package.json package-lock.json ./
RUN npm ci
COPY frontend/ ./frontend/
RUN npm run build:css

FROM python:3.12-slim-bookworm AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    BALLYKEEL_DATA_DIR=/data \
    PORT=8000
WORKDIR /opt/ballykeel
COPY pyproject.toml ./
COPY backend/ ./backend/
# Editable installation keeps package resources beside the application source.
RUN pip install --no-cache-dir -e '.[serve]' \
    && groupadd --gid 10001 ballykeel \
    && useradd --uid 10001 --gid ballykeel --create-home ballykeel \
    && mkdir /data \
    && chown ballykeel:ballykeel /data
COPY --from=assets /build/frontend/templates/ ./frontend/templates/
COPY --from=assets /build/frontend/static/ ./frontend/static/
COPY gunicorn.conf.py ./
USER 10001:10001
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:' + os.environ.get('PORT', '8000') + '/login', timeout=3)"
CMD ["gunicorn", "--config", "gunicorn.conf.py", "app.runtime:create_runtime_app()"]

FROM runtime AS tests
USER root
RUN pip install --no-cache-dir pytest
COPY tests/ ./tests/
COPY scripts/ ./scripts/
USER 10001:10001
CMD ["python", "-m", "pytest", "-q", "-p", "no:cacheprovider", "tests/domain", "tests/integration", "tests/web"]

FROM runtime AS app
