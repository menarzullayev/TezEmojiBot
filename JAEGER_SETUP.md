# Jaeger Setup ✅

## Status

✅ **Jaeger running** — `http://localhost:16686`

```
Container: jaeger-tezemojibot
Status: Up
Ports:
  - 6831/udp (Agent — receives spans)
  - 16686 (UI)
  - 14268 (Collector HTTP)
```

## How to View Traces

1. **Go to:** `http://localhost:16686`
2. **First traces will appear after:**
   - Bot receives a message from user
   - Handler processes request
   - Spans are sent to Jaeger (6831/udp)

3. **To test:**
   ```bash
   # Send /start to bot (via Telegram)
   # Or test handler:
   curl "http://bot-api/handler" -X POST
   ```

4. **See trace:**
   - Service: `tezemojibot`
   - Operation: `cmd_start` (or handler name)
   - Duration: ~200-500ms
   - Tags: `user_id=123`, `event_type=message`

## Architecture

```
Bot (localhost:8081)
  ↓ processes message
TracingMiddleware → creates span
  ↓
Handler → creates child span
  ↓
Jaeger Agent (6831/udp)
  ↓
Jaeger Collector
  ↓
Jaeger UI (16686)
```

## Metrics + Traces Together

- **Prometheus** (`:9090/metrics`) — latency histograms, error counts
- **Jaeger** (`:16686`) — detailed trace waterfall, span attributes

**Example flow:**
1. See `handler_duration_seconds` spike in Prometheus
2. Go to Jaeger → find matching trace
3. Zoom into slow span → see what operation took time
4. Check logs for errors

## Commands

```bash
# View Jaeger logs
docker logs jaeger-tezemojibot

# Check health
curl http://localhost:16686/api/services

# Stop Jaeger
docker stop jaeger-tezemojibot

# Restart
docker start jaeger-tezemojibot
```

## Ready! 🎉

Bot → Jaeger integration active. Traces visible after first user message.
