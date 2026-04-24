# ── Stage 1: Builder (Dependencies) ──────────────────────────────────────────
FROM python:3.12-slim AS builder

WORKDIR /build

# Build tools (rlottie-python C extension va boshqalar uchun)
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc g++ cmake make libssl-dev libffi-dev \
    && rm -rf /var/lib/apt/lists/*

# Faqat dependency'larni o'rnatish uchun kerakli fayllarni nusxalash
COPY pyproject.toml .
COPY src/ ./src/

# Paketni o'rnatish (/install papkasiga)
RUN pip install --upgrade pip && \
    pip install --prefix=/install --no-cache-dir .


# ── Stage 2: Runtime ───────────────────────────────────────────────────────────
FROM python:3.12-slim AS runtime

# Tizim paketlari (FFmpeg va runtime kutubxonalar)
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg libssl3 libffi8 \
    && rm -rf /var/lib/apt/lists/*

# Xavfsizlik uchun maxsus foydalanuvchi
RUN useradd -m -u 1001 botuser
WORKDIR /app

# Builder bosqichida tayyorlangan paketlarni nusxalash
COPY --from=builder /install /usr/local

# Loyiha kodini nusxalash
COPY --chown=botuser:botuser . .

# Zaruriy papkalarni yaratish
RUN mkdir -p downloads temp db logs && \
    chown -R botuser:botuser downloads temp db logs

USER botuser

# Monitoring porti
EXPOSE 9091

# Healthcheck (internal API orqali)
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python3 -c "import urllib.request; urllib.request.urlopen('http://localhost:9091/ready')"

# Botni ishga tushirish
CMD ["python3", "-m", "tezemoji.cli", "run-bot"]
