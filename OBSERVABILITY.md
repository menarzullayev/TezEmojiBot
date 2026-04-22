# Observability — Metrics + Distributed Tracing

TezEmojiBot now has enterprise-grade observability:
- **Prometheus metrics** — latency, error rates, task success
- **OpenTelemetry** — distributed tracing
- **Jaeger** — trace visualization

## 🚀 Quick Start

### 1. Jaeger UI (already running)

```bash
# View traces
open http://localhost:16686
```

Port mapping:
- **16686** — Jaeger UI (traces)
- **6831/udp** — Agent (receives spans from bot/worker)
- **14268** — Collector HTTP

### 2. Prometheus Metrics

```bash
curl http://localhost:9090
```

Available metrics:
- `tezemojibot_handler_duration_seconds` — handler latency (histogram)
- `tezemojibot_task_duration_seconds` — Celery task duration
- `tezemojibot_db_query_duration_seconds` — SQL query latency
- `tezemojibot_handler_errors_total` — error count by type
- `tezemojibot_bot_updates_total` — message/callback count

### 3. Trace a Request

1. Send message to bot (`/start`, upload emoji, etc.)
2. Go to `http://localhost:16686`
3. Select service: `tezemojibot`
4. Click "Find Traces"
5. Click trace to see:
   - Span tree (handler → DB → Celery)
   - Duration per span
   - User ID, event type, operation

### Example Trace Flow

```
Message received (TracingMiddleware span)
├── handler_name: "cmd_start" (duration: 234ms)
└── process_sticker_task (Celery task span)
    ├── format_conversion (duration: 1.2s)
    ├── db_save_file (duration: 45ms)
    └── redis_cache_set (duration: 12ms)
```

## 📊 Metrics Queries (Prometheus)

```promql
# Average handler latency
rate(tezemojibot_handler_duration_seconds_sum[5m]) / rate(tezemojibot_handler_duration_seconds_count[5m])

# Task error rate
rate(tezemojibot_tasks_total{status="error"}[5m]) / rate(tezemojibot_tasks_total[5m])

# P95 handler latency
histogram_quantile(0.95, rate(tezemojibot_handler_duration_seconds_bucket[5m]))
```

## 🛠 Implementation Details

### Tracing Instrumentation

| Component | Span Name | Attributes |
|-----------|-----------|------------|
| Bot handler | handler name (e.g., `cmd_start`) | `user_id`, `event_type` |
| Celery task | `process_sticker` | `chat_id`, `sticker_id`, `formats_count`, `quality` |
| HTTP requests | auto-instrumented | method, URL, status |

### Metrics

- **Latency histograms** — buckets: 0.1s, 0.5s, 1s, 2s, 5s, 10s
- **Error counters** — by handler + error type
- **Task duration** — buckets: 5s, 15s, 30s, 60s, 120s+

### Graceful Fallback

If Jaeger not running:
- ✅ Spans still collected (in-memory)
- ✅ Metrics still recorded (Prometheus)
- ❌ Traces not exported to Jaeger (but visible in logs)

## 🐳 Jaeger Management

```bash
# Start
docker run -d --name jaeger-tezemojibot \
  -p 6831:6831/udp \
  -p 16686:16686 \
  jaegertracing/all-in-one:latest

# Stop
docker stop jaeger-tezemojibot

# Remove
docker rm jaeger-tezemojibot

# Logs
docker logs jaeger-tezemojibot
```

## 📝 Logs + Traces

- **Logs** (Loguru) — what happened
- **Traces** (Jaeger) — how long it took + distributed view
- **Metrics** (Prometheus) — aggregated stats

Use together:
1. See metric spike in Prometheus
2. Find matching trace in Jaeger
3. Check logs for errors

## 🎯 Next Steps

- **Add custom spans** in domain services (e.g., user registration flow)
- **Alert on latency** — Prometheus alerts when P95 > 2s
- **Correlation IDs** — trace across services by request ID
