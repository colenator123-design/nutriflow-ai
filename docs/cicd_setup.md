# NutriFlow CI 與版本發布

這份文件說明 GitHub Actions 如何驗證並發布 NutriFlow，以及需要更新時如何手動部署到這台 Mac 的 kind Kubernetes。

## 為什麼不使用全自動部署？

目前是單人使用與面試展示，部署環境是可能休眠的個人 Mac，而不是公開 Production。每次 push 都自動重啟 API 與 Discord Bot 的價值不高，常駐 self-hosted runner 反而增加本機被遠端執行命令的風險。

因此採用 Continuous Delivery：

1. Pull Request 與 push 自動執行 Ruff、pytest、Trivy 與 Docker build。
2. 只有 `main` 通過後才自動發布 GHCR image。
3. 使用者決定更新時機，再從本機執行部署腳本。

## 安全界線

- GitHub Actions 全部使用 GitHub-hosted runner，不保留遠端執行本機命令的入口。
- 不將 Discord Token、Kubernetes Secret 或 Registry Token 寫入 Git。
- `k8s/secret.yaml` 只保留在本機，部署只更新 image，不覆蓋 Secret。
- 實際部署前由使用者確認版本與時機。

## 前置需求

Mac 必須具備：

- Docker Desktop 正在運行。
- `docker`、`kind`、`kubectl` 可在終端機使用。
- `nutriflow` kind cluster 已建立。
- API、Discord Bot 與每日摘要 CronJob 已存在。

第一次建立叢集：

```bash
DEPLOY_DISCORD_BOT=1 ./scripts/deploy_kind.sh
```

## Pipeline 會產生什麼？

GitHub Actions 中的 `publish` job 只在 `main` 執行。它會建立 amd64 與 arm64 image，並同時發布 commit SHA 與 `main` 兩種 tag。commit SHA 不會改變，適合部署與追蹤；`main` 方便取得最新版本。

## GitHub Container Registry

Workflow 使用 GitHub 自動提供的 `GITHUB_TOKEN`：

- `publish` job 取得 `packages: write`，負責推送 image。

不需要把 Personal Access Token 寫入 repository secrets。

發布的 tag：

```text
ghcr.io/colenator123-design/nutriflow-ai:<commit-sha>
ghcr.io/colenator123-design/nutriflow-ai:main
```

實際部署使用 commit SHA，確保能知道叢集目前對應哪一次提交。

## 手動部署

先登入 GHCR；若套件已設為 Public，可以略過：

```bash
gh auth token | docker login ghcr.io -u colenator123-design --password-stdin
```

接著指定要部署的 commit SHA：

```bash
IMAGE_NAME=ghcr.io/colenator123-design/nutriflow-ai:<commit-sha> \
  ./scripts/deploy_release.sh
```

`scripts/deploy_release.sh` 依序：

1. 確認必要指令、叢集與 workload 存在。
2. 記住目前三個 workload 使用的 image。
3. 將 workload 更新成 GHCR 上的 commit SHA image，由 Kubernetes node 下載正確平台版本。
4. 更新 API、Discord Bot 與 CronJob。
5. 等待兩個 Deployment rollout 完成。
6. 從 API Pod 內呼叫 `/health`。
7. 失敗時恢復原本三個 image。

## 如何驗證？

推送修改到 `main` 後，GitHub Actions 應看到：

```text
test ─────┐
          ├─ publish
security ─┘
```

部署完成後查看 image：

```bash
kubectl -n nutriflow get deployment nutriflow-api nutriflow-discord-bot \
  -o custom-columns='NAME:.metadata.name,IMAGE:.spec.template.spec.containers[0].image'
```

正常情況下，image tag 會是觸發 workflow 的完整 commit SHA。

## 常見問題

### CI 成功但沒有 publish

Pull Request 只執行 CI；必須是 push 到 `main` 才會發布 image。

### 部署失敗

先查看本機部署腳本輸出的失敗步驟，再確認：

```bash
docker info
kind get clusters
kubectl --context kind-nutriflow -n nutriflow get pods
```

若 rollout 或 health check 失敗，腳本會嘗試恢復上一版 image。
