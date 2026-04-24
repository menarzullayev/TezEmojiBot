#!/bin/bash
set -euo pipefail

GRAFANA_URL="${GRAFANA_URL:-http://localhost:3000}"
GRAFANA_USER="${GRAFANA_USER:-admin}"
GRAFANA_PASSWORD="${GRAFANA_PASSWORD:-admin}"
APP_DASHBOARD_UID="89d639ac-cd6c-4ca6-801f-4720c8fe9dd7"
INFRA_DASHBOARD_UID="infra-health"
DATASOURCE_UID="tezemojibot-prometheus"

api_get() {
    curl -sf -u "${GRAFANA_USER}:${GRAFANA_PASSWORD}" "$@"
}

echo "Checking Grafana health..."
curl -sf "${GRAFANA_URL}/api/health" >/dev/null

echo "Verifying datasource ${DATASOURCE_UID}..."
api_get "${GRAFANA_URL}/api/datasources/uid/${DATASOURCE_UID}" >/dev/null

echo "Verifying application dashboard ${APP_DASHBOARD_UID}..."
APP_DASHBOARD="$(api_get "${GRAFANA_URL}/api/dashboards/uid/${APP_DASHBOARD_UID}")"
echo "${APP_DASHBOARD}" | grep -q '"title":"TezEmojiBot"'

echo "Verifying infrastructure dashboard ${INFRA_DASHBOARD_UID}..."
INFRA_DASHBOARD="$(api_get "${GRAFANA_URL}/api/dashboards/uid/${INFRA_DASHBOARD_UID}")"
echo "${INFRA_DASHBOARD}" | grep -q '"title":"Infrastructure Health"'

echo "Grafana smoke check passed!"
