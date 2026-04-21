# Observability Guide

## Runtime endpoints
- `GET /metrics` exposes Prometheus metrics
- `GET /health` shows current dependency health
- `GET /ready` shows readiness plus service version

## Core metrics
- `tezemojibot_readiness_status`
- `tezemojibot_component_status{component="db|redis"}`
- `tezemojibot_updates_total{type=...}`
- `tezemojibot_tasks_total{task_type,status}`
- `tezemojibot_task_duration_seconds`
- `tezemojibot_cache_ops_total{layer,result}`
- `tezemojibot_users_total`
- `tezemojibot_release_info{version=...}`

## Alerting assets
- Prometheus alert rules: `monitoring/prometheus/alerts.yml`
- Grafana dashboard: `monitoring/grafana/tezemojibot-dashboard.json`

## Recommended alerts
- `TezEmojiBotReadinessFailing`
- `TezEmojiBotRedisDown`
- `TezEmojiBotDbDown`
- `TezEmojiBotTaskErrorsHigh`
- `TezEmojiBotNoUpdates`

## Triage flow
1. Check `systemctl status tezemojibot tezemojibot_worker`
2. Check `curl -fsS http://127.0.0.1:9091/ready`
3. Inspect `journalctl -u tezemojibot -u tezemojibot_worker -n 200`
4. Inspect latest app logs in `src/tezemoji/infrastructure/logs/`
5. If deploy-related, run `./scripts/release_readiness.sh` before next restart
