# ── Stage 1: Builder (Dependencies) ──────────────────────────────────────────
FROM python:3.14-slim AS builder

WORKDIR /build

# Build tools (rlottie-python C extension va boshqalar uchun)
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc g++ cmake make libssl-dev libffi-dev \
    && rm -rf /var/lib/apt/lists/*

# Faqat dependency'larni o'rnatish uchun kerakli fayllarni nusxalash
COPY --from=ghcr.io/astral-sh/uv:0.13.13 /uv /usr/local/bin/uv
ENV UV_PROJECT_ENVIRONMENT=/opt/venv UV_PYTHON_DOWNLOADS=never UV_COMPILE_BYTECODE=1
COPY pyproject.toml uv.lock ./
COPY src/ ./src/

# Paketni uv.lock bo'yicha /opt/venv ga o'rnatish
RUN uv sync --frozen --no-dev --no-editable --no-cache


# ── Stage 2: Runtime ───────────────────────────────────────────────────────────
FROM python:3.14-slim AS runtime

# Tizim paketlari (FFmpeg va runtime kutubxonalar)
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg libssl3 libffi8 \
    && rm -rf /var/lib/apt/lists/*

# Xavfsizlik uchun maxsus foydalanuvchi
RUN useradd -m -u 1001 botuser
WORKDIR /app

# Builder bosqichida tayyorlangan paketlarni nusxalash
COPY --from=builder /opt/venv /opt/venv
ENV PATH=/opt/venv/bin:$PATH

# Loyiha kodini nusxalash
COPY --chown=botuser:botuser . .

# Zaruriy papkalarni yaratish
RUN mkdir -p downloads temp db logs && \
    chown -R botuser:botuser downloads temp db logs

USER botuser

# Monitoring porti
EXPOSE 9091

# Healthcheck (internal API). /health = database and Redis; a Telegram outage must not mark the
# container unhealthy. /ready also includes Telegram and is for alerts and load balancers.
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python3 -c "import urllib.request; urllib.request.urlopen('http://localhost:9091/health')"

# Botni ishga tushirish
CMD ["python3", "-m", "tezemoji.cli", "run-bot"]
