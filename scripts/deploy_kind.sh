#!/usr/bin/env bash
set -euo pipefail

CLUSTER_NAME="${NUTRIFLOW_CLUSTER_NAME:-nutriflow}"
IMAGE_TAG="${NUTRIFLOW_IMAGE_TAG:-dev-$(date +%Y%m%d%H%M%S)}"
IMAGE_NAME="nutriflow-ai:${IMAGE_TAG}"
DEPLOY_OLLAMA="${DEPLOY_OLLAMA:-1}"
DEPLOY_DISCORD_BOT="${DEPLOY_DISCORD_BOT:-0}"

if ! kind get clusters | grep -qx "${CLUSTER_NAME}"; then
  kind create cluster --name "${CLUSTER_NAME}" --wait 120s
fi

docker build -t "${IMAGE_NAME}" .
kind load docker-image "${IMAGE_NAME}" --name "${CLUSTER_NAME}"

kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/configmap.yaml
kubectl apply -f k8s/storage.yaml

if [[ "${DEPLOY_OLLAMA}" == "1" ]]; then
  kubectl apply -f k8s/ollama.yaml
else
  kubectl -n nutriflow patch configmap nutriflow-config --type merge \
    -p '{"data":{"OLLAMA_MODEL":"","OLLAMA_EMBED_MODEL":""}}'
fi

kubectl apply -f k8s/deployment.yaml
kubectl apply -f k8s/cronjob.yaml
kubectl apply -f k8s/network-policy.yaml
kubectl -n nutriflow set image deployment/nutriflow-api api="${IMAGE_NAME}"
kubectl -n nutriflow set image cronjob/nutriflow-daily-summary summary="${IMAGE_NAME}"
if [[ "${DEPLOY_DISCORD_BOT}" == "1" ]]; then
  kubectl apply -f k8s/discord-bot.yaml
  kubectl -n nutriflow set image deployment/nutriflow-discord-bot bot="${IMAGE_NAME}"
  kubectl -n nutriflow rollout status deployment/nutriflow-discord-bot --timeout=180s
fi
kubectl -n nutriflow rollout status deployment/nutriflow-api --timeout=180s

echo "NutriFlow deployed with image ${IMAGE_NAME}"
echo "Open locally: kubectl -n nutriflow port-forward service/nutriflow-api 8000:8000"

