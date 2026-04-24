# TezEmojiBot Metric Inventory

This document defines the metrics contract for TezEmojiBot.

## Application Metrics (job="tezemojibot")

| Metric Name | Type | Labels | Description |
| :--- | :--- | :--- | :--- |
| `tezemojibot_updates_total` | Counter | `type` | Total Telegram updates processed (message, callback_query). |
| `tezemojibot_handler_duration_seconds` | Histogram | `handler`, `status` | Latency of bot handlers. |
| `tezemojibot_handler_errors_total` | Counter | `handler`, `error_type` | Total exceptions caught by tracing middleware. |
| `tezemojibot_cache_ops_total` | Counter | `layer`, `result` | Cache hits/misses for Redis and DB. |
| `tezemojibot_uptime_seconds` | Gauge | - | Bot process uptime. |
| `tezemojibot_users_total` | Gauge | - | Total user count in the database. |
| `tezemojibot_component_status` | Gauge | `component` | Health status (1=OK, 0=Fail) for DB, Redis, Vault. |
| `tezemojibot_readiness_status` | Gauge | - | Combined readiness signal (1=Ready). |
| `tezemojibot_release_info` | Gauge | `version` | Metadata about the running version. |

## Worker Metrics (job="tezemojibot_worker")

| Metric Name | Type | Labels | Description |
| :--- | :--- | :--- | :--- |
| `tezemojibot_tasks_total` | Counter | `task_type`, `status` | Total Celery tasks (sticker, video, broadcast). Status: success, error, timeout. |
| `tezemojibot_task_duration_seconds` | Histogram | `task_type` | Time taken to complete a media processing task. |

## Dashboard References
- **App Dashboard UID**: `89d639ac-cd6c-4ca6-801f-4720c8fe9dd7`
- **Infra Dashboard UID**: `infra-health`
- **Default local Grafana URL**: `http://127.0.0.1:3000`

## Runtime Contract
- App scrape job: `tezemojibot`
- Worker scrape job: `tezemojibot_worker`
- App metrics endpoint: `172.18.0.1:9091/metrics`
- Worker metrics endpoint: `172.18.0.1:9093/metrics`

## Alerting
Alerts are defined in `monitoring/prometheus/alerts.yml` and use these metrics for firing conditions.
- `TezEmojiBotReadinessFailing` -> `tezemojibot_readiness_status == 0`
- `TezEmojiBotTaskErrorsHigh` -> `tezemojibot_tasks_total{status="error"}` ratio > 5%
