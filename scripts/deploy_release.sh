#!/usr/bin/env bash
set -euo pipefail

IMAGE_NAME="${IMAGE_NAME:?IMAGE_NAME is required}"
CLUSTER_NAME="${CLUSTER_NAME:-nutriflow}"
NAMESPACE="${NAMESPACE:-nutriflow}"
KUBE_CONTEXT="kind-${CLUSTER_NAME}"

kube() {
  kubectl --context "${KUBE_CONTEXT}" "$@"
}

for command_name in docker kind kubectl; do
  if ! command -v "${command_name}" >/dev/null 2>&1; then
    echo "Required command not found: ${command_name}" >&2
    exit 1
  fi
done

if ! kind get clusters | grep -qx "${CLUSTER_NAME}"; then
  echo "kind cluster '${CLUSTER_NAME}' does not exist." >&2
  echo "Run ./scripts/deploy_kind.sh once to bootstrap the cluster." >&2
  exit 1
fi

if ! kube get namespace "${NAMESPACE}" >/dev/null 2>&1; then
  echo "Kubernetes namespace '${NAMESPACE}' does not exist." >&2
  echo "Run ./scripts/deploy_kind.sh once to bootstrap the cluster." >&2
  exit 1
fi

for workload in deployment/nutriflow-api deployment/nutriflow-discord-bot cronjob/nutriflow-daily-summary; do
  if ! kube -n "${NAMESPACE}" get "${workload}" >/dev/null 2>&1; then
    echo "Required workload not found: ${workload}" >&2
    echo "Run ./scripts/deploy_kind.sh once with DEPLOY_DISCORD_BOT=1." >&2
    exit 1
  fi
done

previous_api_image="$(kube -n "${NAMESPACE}" get deployment nutriflow-api -o jsonpath='{.spec.template.spec.containers[?(@.name=="api")].image}')"
previous_bot_image="$(kube -n "${NAMESPACE}" get deployment nutriflow-discord-bot -o jsonpath='{.spec.template.spec.containers[?(@.name=="bot")].image}')"
previous_summary_image="$(kube -n "${NAMESPACE}" get cronjob nutriflow-daily-summary -o jsonpath='{.spec.jobTemplate.spec.template.spec.containers[?(@.name=="summary")].image}')"

rollback() {
  echo "Deployment failed; restoring previous images." >&2
  kube -n "${NAMESPACE}" set image deployment/nutriflow-api api="${previous_api_image}" || true
  kube -n "${NAMESPACE}" set image deployment/nutriflow-discord-bot bot="${previous_bot_image}" || true
  kube -n "${NAMESPACE}" set image cronjob/nutriflow-daily-summary summary="${previous_summary_image}" || true
  kube -n "${NAMESPACE}" rollout status deployment/nutriflow-api --timeout=180s || true
  kube -n "${NAMESPACE}" rollout status deployment/nutriflow-discord-bot --timeout=180s || true
}

trap rollback ERR

echo "Preparing ${IMAGE_NAME}"
if [[ "${SKIP_IMAGE_PULL:-0}" != "1" ]]; then
  docker pull "${IMAGE_NAME}"
fi
kind load docker-image "${IMAGE_NAME}" --name "${CLUSTER_NAME}"

kube -n "${NAMESPACE}" set image deployment/nutriflow-api api="${IMAGE_NAME}"
kube -n "${NAMESPACE}" set image deployment/nutriflow-discord-bot bot="${IMAGE_NAME}"
kube -n "${NAMESPACE}" set image cronjob/nutriflow-daily-summary summary="${IMAGE_NAME}"

kube -n "${NAMESPACE}" rollout status deployment/nutriflow-api --timeout=180s
kube -n "${NAMESPACE}" rollout status deployment/nutriflow-discord-bot --timeout=180s

kube -n "${NAMESPACE}" exec deployment/nutriflow-api -- python -c \
  'import json, urllib.request; data=json.load(urllib.request.urlopen("http://127.0.0.1:8000/health", timeout=10)); assert data["status"] == "ok"'

trap - ERR
echo "Successfully deployed ${IMAGE_NAME}"
