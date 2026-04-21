# Rollback Playbook

## Trigger
- Bot or worker fails to stay `active`
- `/ready` returns `503` after deploy
- Critical user flows (`/start`, sticker conversion, premium activation) break

## Steps
1. Stop rollout and inspect `journalctl -u tezemojibot -u tezemojibot_worker -n 200`.
2. If the issue is migration-related, restore previous code and run the appropriate Alembic downgrade.
3. Restart services with `sudo ./restart.sh`.
4. Re-check `/health`, `/ready`, and a manual Telegram smoke flow.
5. Watch `tezemojibot_readiness_status` and `tezemojibot_tasks_total{status="error"}` for 10 minutes after rollback.

## Manual smoke flow
- `/start`
- `/stats`
- Send one sticker
- Trigger one conversion
- If premium is enabled, test `/premium`
