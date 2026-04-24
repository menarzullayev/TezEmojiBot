#!/bin/bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

run_promtool() {
    if command -v promtool >/dev/null 2>&1; then
        promtool "$@"
        return
    fi

    if ! command -v docker >/dev/null 2>&1; then
        echo "promtool and docker are both unavailable" >&2
        exit 1
    fi

    echo "promtool not found, using Docker fallback..."
    docker run --rm \
        --entrypoint promtool \
        -v "${PROJECT_ROOT}/monitoring/prometheus:/etc/prometheus:ro" \
        prom/prometheus:latest \
        "$@"
}

echo "Validating Prometheus configuration..."
run_promtool check config /etc/prometheus/prometheus.yml

echo "Validating Prometheus alert rules..."
run_promtool check rules /etc/prometheus/alerts.yml

echo "Validation successful!"
