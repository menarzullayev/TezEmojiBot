# ── Stage 1: Dependencies ──────────────────────────────────────────────────────
FROM python:3.12-slim AS builder

WORKDIR /build

# Build tools (rlottie-python C extension uchun)
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc g++ cmake make \
    libssl-dev libffi-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --upgrade pip && \
    pip install --prefix=/install --no-cache-dir -r requirements.txt


# ── Stage 2: Runtime ───────────────────────────────────────────────────────────
FROM python:3.12-slim AS runtime

# FFmpeg va runtime library'lar
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    libssl3 \
    libffi8 \
    && rm -rf /var/lib/apt/lists/*

# Non-root user
RUN useradd -m -u 1001 botuser

WORKDIR /app

# Compiled packages from builder
COPY --from=builder /install /usr/local

# Application code
COPY --chown=botuser:botuser . .

# Runtime directories
RUN mkdir -p downloads temp db logs && chown -R botuser:botuser downloads temp db logs

USER botuser

EXPOSE 9091

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python3 -c "import urllib.request; urllib.request.urlopen('http://localhost:9091/ready')"

CMD ["python3", "main_bot.py"]
