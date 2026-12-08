# Observability Runbook

TezEmojiBot observability stack production-first tarzda ishlaydi:

- `uv run python -m tezemoji.cli run-bot` internal metrics endpointi: `127.0.0.1:9091`
- `uv run python -m tezemoji.cli run-worker` Prometheus metrics endpointi: `127.0.0.1:9093`
- `uv run python -m tezemoji.cli run-api` health/readiness/metrics serveri: `127.0.0.1:9091`
- Jaeger OTLP ingest: `127.0.0.1:4317`
- Jaeger UI: `http://127.0.0.1:16686`

## Runtime Contracts

### Prometheus endpoints

- `GET /metrics` — Prometheus metrics
- `GET /health` — DB va Redis holati
- `GET /ready` — readiness + release version

### Core metrics

- `tezemojibot_readiness_status`
- `tezemojibot_component_status{component="db|redis"}`
- `tezemojibot_updates_total{type=...}`
- `tezemojibot_tasks_total{task_type,status}`
- `tezemojibot_task_duration_seconds`
- `tezemojibot_handler_duration_seconds{handler,status}`
- `tezemojibot_handler_errors_total{handler,error_type}`
- `tezemojibot_cache_ops_total{layer,result}`
- `tezemojibot_users_total`
- `tezemojibot_release_info{version=...}`

## Monitoring Assets

- Prometheus scrape config: `monitoring/prometheus/prometheus.yml`
- Prometheus alert rules: `monitoring/prometheus/alerts.yml`
- Grafana dashboard: `monitoring/grafana/tezemojibot-dashboard.json`
- Grafana datasource provisioning: `monitoring/grafana/provisioning/datasources/prometheus.yml`
- Grafana dashboard provisioning: `monitoring/grafana/provisioning/dashboards/dashboards.yml`
- Jaeger compose: `docker-compose.jaeger.yml`

## Startup

### 1. Jaeger

```bash
docker compose -f docker-compose.jaeger.yml up -d
```

### 2. Application processes

```bash
uv run python -m tezemoji.cli run-bot
uv run python -m tezemoji.cli run-worker
uv run python -m tezemoji.cli run-api
```

### 3. Prometheus

Prometheus’ni `monitoring/prometheus/prometheus.yml` bilan ishga tushiring va `alerts.yml` ni `/etc/prometheus/alerts.yml` sifatida mount qiling.

### 4. Grafana

Grafana provisioning uchun:

- datasource URL: `PROMETHEUS_URL=http://127.0.0.1:9090`
- dashboards path: `/etc/grafana/provisioning/tezemojibot-dashboards`

Dashboard JSON faylini shu papkaga mount qilish kifoya.

## Verification

```bash
curl -fsS http://127.0.0.1:9091/ready
curl -fsS http://127.0.0.1:9091/metrics | head
curl -fsS http://127.0.0.1:9093/metrics | head
curl -fsS http://127.0.0.1:16686/api/services
```

Prometheus targetlarida quyidagilar `UP` bo‘lishi kerak:

- `tezemojibot-bot`
- `tezemojibot-worker`

## Operational Note

Worker runtime `Event loop is closed` regressiyasini oldini olish uchun Celery tasklar task-local Redis va DB lifecycle bilan ishga tushadi. Deploy yoki restartdan keyin kamida 2 ta ketma-ket worker task bajarib, `journalctl -u tezemojibot_worker -n 200` ichida `Event loop is closed`, `WORKER_RUNTIME_EXCEPTION`, `WORKER_CLEANUP_FAILURE` yoki `mark_done failed` chiqmaganini tasdiqlang.

Healthy holatda Jaeger service list ichida `tezemojibot-bot` va `tezemojibot-worker` ko‘rinishi, `GET /ready` esa `{"ready": true, ...}` qaytarishi kerak. Agar worker tracing init bo‘lgan bo‘lsa, journald’da `OTLP exporter initialized for tezemojibot-worker` va `Worker tracing initialized for tezemojibot-worker` yozuvlari chiqadi.

## Triage Flow

1. `systemctl status tezemojibot tezemojibot_worker tezemojibot_internal`
2. `curl -fsS http://127.0.0.1:9091/ready`
3. `curl -fsS http://127.0.0.1:9093/metrics`
4. `journalctl -u tezemojibot -u tezemojibot_worker -u tezemojibot_internal -n 200`
5. Jaeger UI’da `tezemojibot-bot` va `tezemojibot-worker` service’larini tekshirish

## Trace Environment Variables

- `OTEL_EXPORTER_OTLP_ENDPOINT` default: `http://127.0.0.1:4317`
- `OTEL_EXPORTER_OTLP_INSECURE` default: `true`
- `OTEL_BOT_SERVICE_NAME` default: `tezemojibot-bot`
- `OTEL_WORKER_SERVICE_NAME` default: `tezemojibot-worker`
- `OTEL_INTERNAL_SERVICE_NAME` default: `tezemojibot-internal`
- `OTEL_RESOURCE_ATTRIBUTES` example: `region=eu-west-1,team=platform`
- `OTEL_TRACES_SAMPLER` default: `always_on`
- `OTEL_TRACES_SAMPLER_ARG` default: `1.0`
