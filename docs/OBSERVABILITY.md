# Observability Guide

## Runtime endpoints
- `GET /metrics` on `127.0.0.1:9091` for bot/internal metrics
- `GET /metrics` on `127.0.0.1:9093` for worker metrics
- `GET /health` on `127.0.0.1:9091`
- `GET /ready` on `127.0.0.1:9091`

## Stack assets
- Prometheus scrape config: `monitoring/prometheus/prometheus.yml`
- Prometheus alert rules: `monitoring/prometheus/alerts.yml`
- Grafana dashboard: `monitoring/grafana/tezemojibot-dashboard.json`
- Grafana provisioning: `monitoring/grafana/provisioning/`
- Jaeger compose: `docker-compose.jaeger.yml`

## Core alerts
- `TezEmojiBotReadinessFailing`
- `TezEmojiBotRedisDown`
- `TezEmojiBotDbDown`
- `TezEmojiBotTaskErrorsHigh`
- `TezEmojiBotTaskLatencyHigh`
- `TezEmojiBotNoUpdates`

## Verification flow
1. Check `curl -fsS http://127.0.0.1:9091/ready`
2. Check `curl -fsS http://127.0.0.1:9091/metrics`
3. Check `curl -fsS http://127.0.0.1:9093/metrics`
4. Confirm Prometheus targets are `UP`
5. Confirm traces arrive in Jaeger UI on `http://127.0.0.1:16686`
