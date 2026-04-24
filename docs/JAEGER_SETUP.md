# Jaeger Setup

## Ports

- `16686` — Jaeger UI
- `4317` — OTLP gRPC collector
- `14268` — collector HTTP
- `6831/udp` — Jaeger agent thrift

## Start

```bash
docker compose -f docker-compose.jaeger.yml up -d
```

## Health Checks

```bash
curl -fsS http://127.0.0.1:16686/api/services
docker compose -f docker-compose.jaeger.yml ps
```

## Application Side

TezEmojiBot processlari default holda quyidagiga trace yuboradi:

```env
OTEL_EXPORTER_OTLP_ENDPOINT=http://127.0.0.1:4317
OTEL_EXPORTER_OTLP_INSECURE=true
OTEL_BOT_SERVICE_NAME=tezemojibot-bot
OTEL_WORKER_SERVICE_NAME=tezemojibot-worker
OTEL_INTERNAL_SERVICE_NAME=tezemojibot-internal
```

## Verify Trace Flow

1. Botga Telegram update yuboring.
2. Worker task ishga tushadigan action bajaring.
3. `http://127.0.0.1:16686` ni oching.
4. Service filter’da `tezemojibot-bot` yoki `tezemojibot-worker` ni tanlang.
5. Span tree’da handler va task span’lari ko‘rinishini tasdiqlang.

## Troubleshooting

- Jaeger UI bo‘sh bo‘lsa, avval `4317` port ochilganini tekshiring.
- Worker trace chiqmasa, worker `python -m tezemoji.cli run-worker` orqali ishga tushayotganini tekshiring.
- OTLP exporter import xatosi bo‘lsa, `pip install -e ".[dev]"` bilan dependency’larni yangilang.
