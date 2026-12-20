#!/usr/bin/env bash
set -euo pipefail

IMAGE_NAME="${NUTRIFLOW_SCAN_IMAGE:-nutriflow-ai:scan}"

.venv/bin/ruff check app scripts tests
.venv/bin/python -m pytest --cov=app --cov-fail-under=70
trivy fs \
  --scanners vuln,secret,misconfig \
  --severity HIGH,CRITICAL \
  --ignore-unfixed \
  --skip-dirs .venv \
  --skip-dirs .uv-cache \
  --skip-dirs build \
  --skip-dirs dist \
  --exit-code 1 \
  .

docker build -t "${IMAGE_NAME}" .
trivy image \
  --severity HIGH,CRITICAL \
  --ignore-unfixed \
  --exit-code 1 \
  "${IMAGE_NAME}"

