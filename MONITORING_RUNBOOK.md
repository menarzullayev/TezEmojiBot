# TezEmojiBot Monitoring Runbook

This document provides operational guidance for troubleshooting and resolving alerts from the TezEmojiBot monitoring stack.

## Runtime Endpoints
- Prometheus UI: `http://127.0.0.1:9090`
- Grafana UI: `http://127.0.0.1:3000`
- Jaeger UI: `http://127.0.0.1:16686`
- Bot readiness: `http://127.0.0.1:9091/ready`
- Bot metrics: `http://172.18.0.1:9091/metrics`
- Worker metrics: `http://172.18.0.1:9093/metrics`

## Service Names
- App: `tezemojibot.service`
- Worker: `tezemojibot_worker.service`
- Beat: `tezemojibot_beat.service`
- Prometheus container: `tezbots_prometheus`
- Grafana container: `tezbots_grafana`
- Redis container: `tezbots_redis`
- PostgreSQL container: `tezbots_db`
- Jaeger container: `jaeger-tezemojibot`

## General Triage Flow
1.  **Check Alert Status**: Identify if the alert is `firing` or `resolved`.
2.  **Verify Impact**: Look at the Grafana dashboard to see the scale of the issue.
3.  **Check Logs**: Use `docker logs` or `journalctl` to inspect bot and worker output.
4.  **Validate Dependencies**: Ensure Redis and PostgreSQL are reachable.

---

## Alert Index

### TezEmojiBotReadinessFailing
- **Severity**: Critical
- **Symptoms**: Bot does not respond to `/ready` endpoint.
- **Check**:
    - `curl -fsS http://127.0.0.1:9091/ready`
    - `systemctl status tezemojibot.service`
- **Likely Cause**: Service crash, deadlocked event loop, or failed health check logic.
- **Fix**: Restart the service: `sudo systemctl restart tezemojibot.service`.
- **Verify**: `up{job="tezemojibot"} == 1`.

### TezEmojiBotRedisDown
- **Severity**: Critical
- **Symptoms**: Rate limiting errors, session loss, cache misses.
- **Check**:
    - `docker ps --filter name=tezbots_redis`
    - `docker logs tezbots_redis --tail 100`
- **Likely Cause**: Redis service stopped or network connectivity issue.
- **Fix**: Restart Redis: `docker restart tezbots_redis`.
- **Verify**: `tezemojibot_component_status{component="redis"} == 1`.

### TezEmojiBotDbDown
- **Severity**: Critical
- **Symptoms**: Database connection errors in logs, failed registrations.
- **Check**:
    - `docker ps --filter name=tezbots_db`
    - `docker logs tezbots_db --tail 100`
- **Likely Cause**: DB service stopped or pool exhausted.
- **Fix**: Restart DB: `docker restart tezbots_db`.
- **Verify**: `tezemojibot_component_status{component="db"} == 1`.

### TezEmojiBotTaskErrorsHigh
- **Severity**: Warning
- **Symptoms**: Users complaining about sticker/video conversion failures.
- **Check**:
    - `journalctl -u tezemojibot_worker.service -n 200 --no-pager`
    - Search for `ERROR` or `Traceback`.
- **Likely Cause**: Dependency issue (ffmpeg), malformed input, or disk space full.
- **Fix**: Check for common exceptions. If ffmpeg related, ensure it's installed in the worker environment.
- **Verify**: Task error rate decreases on the dashboard.

### TezEmojiBotNoUpdates
- **Severity**: Warning
- **Symptoms**: Bot is silent; no interaction possible.
- **Check**:
    - `journalctl -u tezemojibot.service -n 200 --no-pager`
    - Check Telegram API status (status.telegram.org).
- **Likely Cause**: Internet issue, invalid token, or Telegram API downtime.
- **Fix**: Check outbound connectivity. Re-validate token with BotFather if necessary.
- **Verify**: `tezemojibot_updates_total` starts increasing.

### TezEmojiBotTaskLatencyHigh
- **Severity**: Warning
- **Symptoms**: Media processing takes too long (> 1 minute).
- **Check**:
    - `top` or `htop` on the server.
    - Check disk IO wait.
- **Likely Cause**: CPU saturation, slow disk, or very large media files.
- **Fix**: Scale workers or optimize ffmpeg parameters.
- **Verify**: `tezemojibot_task_duration_seconds` p95 drops below 60s.

---

## Infrastructure Maintenance

### Disk Usage
If disk usage is high:
- Clear old logs: `journalctl --vacuum-time=1d`.
- Clean docker volumes: `docker system prune -a`.
- Check Prometheus TSDB size.

### Prometheus Retention
Retention is set to **15 days**. If historical data is needed longer, consider increasing disk space or using an external storage solution.

## Tracing (Jaeger) Issues

### Missing Traces
- **Symptoms**: Grafana dashboard shows metrics, but "View Trace" links lead to empty results in Jaeger.
- **Check**:
    - `OTEL_EXPORTER_OTLP_ENDPOINT` environment variable in bot/worker.
    - Jaeger Query/Collector container status.
- **Likely Cause**: Incorrect endpoint, UDP/gRPC port blocked, or `TracingMiddleware` disabled.
- **Fix**:
    - Ensure `OTEL_EXPORTER_OTLP_ENDPOINT` points to `http://127.0.0.1:4317`.
    - Restart Jaeger: `docker restart jaeger-tezemojibot`.
- **Verify**: Check Jaeger UI at `http://127.0.0.1:16686` for new spans.
