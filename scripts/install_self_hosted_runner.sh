#!/usr/bin/env bash
set -euo pipefail

RUNNER_VERSION="${RUNNER_VERSION:-2.325.0}"
RUNNER_ARCH="${RUNNER_ARCH:-x64}"
RUNNER_HOME="${RUNNER_HOME:-$HOME/actions-runner/tezemojibot}"
RUNNER_NAME="${RUNNER_NAME:-$(hostname)-tezemojibot}"
RUNNER_LABELS="${RUNNER_LABELS:-tezemojibot}"
RUNNER_WORKDIR="${RUNNER_WORKDIR:-_work}"

: "${RUNNER_URL:?Set RUNNER_URL, e.g. https://github.com/menarzullayev/TezEmojiBot}"
: "${RUNNER_TOKEN:?Set RUNNER_TOKEN from GitHub -> Settings -> Actions -> Runners -> New self-hosted runner}"

mkdir -p "$RUNNER_HOME"
cd "$RUNNER_HOME"

ARCHIVE="actions-runner-linux-${RUNNER_ARCH}-${RUNNER_VERSION}.tar.gz"
DOWNLOAD_URL="https://github.com/actions/runner/releases/download/v${RUNNER_VERSION}/${ARCHIVE}"

if [ ! -f "$ARCHIVE" ]; then
  curl -fsSL -o "$ARCHIVE" "$DOWNLOAD_URL"
fi

tar xzf "$ARCHIVE"

./config.sh \
  --url "$RUNNER_URL" \
  --token "$RUNNER_TOKEN" \
  --name "$RUNNER_NAME" \
  --labels "$RUNNER_LABELS" \
  --work "$RUNNER_WORKDIR" \
  --unattended \
  --replace

echo "Runner configured in $RUNNER_HOME"
echo "To install as a service:"
echo "  cd $RUNNER_HOME"
echo "  sudo ./svc.sh install $(whoami)"
echo "  sudo ./svc.sh start"
