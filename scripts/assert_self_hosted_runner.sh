#!/usr/bin/env bash
set -euo pipefail

need_cmd() {
  if ! command -v "$1" >/dev/null 2>&1; then
    echo "Missing required command: $1" >&2
    exit 1
  fi
}

need_cmd python3
need_cmd pip
need_cmd ffmpeg
need_cmd docker
need_cmd pkg-config

if ! pkg-config --exists cairo; then
  echo "Missing cairo development package (pkg-config cairo lookup failed)" >&2
  exit 1
fi

if ! docker info >/dev/null 2>&1; then
  echo "Docker daemon is not reachable for the self-hosted runner user" >&2
  exit 1
fi

echo "Self-hosted runner preflight OK"
