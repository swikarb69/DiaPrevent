# DiaPrevent Backend Production Container
# Build from repository root (`docker build -f backend/Dockerfile .`) or `./backend`.
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN groupadd --gid 10001 diaprevent \
    && useradd --uid 10001 --gid 10001 --shell /usr/sbin/nologin --create-home diaprevent

COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r /app/requirements.txt

COPY app /app/app
COPY alembic /app/alembic
COPY alembic.ini /app/alembic.ini
COPY scripts /app/scripts

RUN sed -i 's/\r$//' /app/scripts/start.sh \
    && chmod +x /app/scripts/start.sh \
    && mkdir -p /app/bundle \
    && chown -R diaprevent:diaprevent /app

USER diaprevent

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD ["python", "-c", "import os, urllib.request; port = os.environ.get('PORT', '8000'); urllib.request.urlopen(f'http://127.0.0.1:{port}/health/live', timeout=3)"]

CMD ["/bin/sh", "/app/scripts/start.sh"]
