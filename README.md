# NutriFlow AI

NutriFlow AI 是一個以可信營養文件為依據的飲食助理。它把「文件檢索」、「食物代換計算」與「飲食紀錄」分開處理，避免讓 LLM 猜測精確的營養數字。

目前 MVP 能夠：

- 上傳並解析中文 PDF，保留文件名稱和頁碼。
- 對文件進行本機檢索，回答時附上原文與來源頁碼。
- 結合關鍵字與 `qwen3-embedding:0.6b` 的混合檢索。
- 選擇性呼叫本機 Ollama，把檢索結果整理成自然語言。
- 依 69 種人工核對的結構化食物資料進行等份代換。
- 將簡單的自然語言飲食敘述解析成待確認的紀錄。
- 從網頁確認、保存及刪除飲食紀錄。
- 自行設定每日熱量、蛋白質、碳水與脂肪目標，查看已食用與剩餘量。
- 收藏常吃食物，並依收藏與實際記錄次數優先推薦。
- 由 Kubernetes CronJob 將每日摘要送到 n8n 或 Discord。
- 提供完整 Discord Bot：Slash Commands、餐點確認按鈕、營養摘要與個人化推薦。
- Discord 文件問答保留每位使用者上一輪內容，可理解「有沒有別的」等 30 分鐘內的接續追問。
- 使用 Docker、Kubernetes、GitHub Actions 和 Trivy 建立部署與安全掃描流程。

> 本專案用於飲食紀錄與軟體工程展示，不提供疾病診斷、治療或個人醫療營養處方。

## 為什麼不讓 LLM 直接算

```text
使用者問題
    │
    ├─ 文件型問題 ─→ 關鍵字＋Embedding 檢索 ─→ Ollama 整理 ─→ 附頁碼回答
    │
    └─ 代換型問題 ─→ 結構化食物表 ─→ Python 計算 ─→ 可核對結果
```

LLM 擅長理解問題與整理文字，但不適合成為營養數字的唯一來源。NutriFlow 的食物重量、份數和換算由 Python 執行；LLM 只能引用已檢索到的內容。

## 快速開始

需求：Python 3.10 以上與 [uv](https://docs.astral.sh/uv/)。

```bash
git clone https://github.com/colenator123-design/nutriflow-ai.git
cd nutriflow-ai
uv sync --dev
./scripts/run_local.sh
```

瀏覽器開啟 <http://127.0.0.1:8000>，API 文件位於 <http://127.0.0.1:8000/docs>。

### 匯入食物代換表

可以從網頁上傳，或使用命令列：

```bash
uv run python -m scripts.import_pdf /Users/caita/Downloads/食物代換表.pdf
```

上傳的 PDF 與本機資料庫都已加入 `.gitignore`，不會被意外提交到公開 repository。

### 啟用免費的本機 LLM

本機啟動腳本預設使用已安裝的 `qwen3:1.7b` 生成回答，並用 `qwen3-embedding:0.6b` 建立語意索引。未啟用模型時，已整理的食物會使用 `structured-rag` 直接回答，其餘問題使用 `retrieval-only` 顯示最相關的原文與來源。要改用其他 Ollama 模型：

```bash
OLLAMA_MODEL=你的模型名稱 uv run uvicorn app.main:app --reload
```

系統只把檢索到的片段送給本機 Ollama，不需要付費 API token。

### 選擇性啟用 API Key

本機預設不要求 API Key。公開或多人環境應設定：

```bash
NUTRIFLOW_API_KEY='使用足夠長的隨機字串' ./scripts/run_local.sh
```

API client 需傳送 `X-API-Key` header；網頁上方也能輸入 Key，且只保存在瀏覽器的 `sessionStorage`，關閉 session 後即消失。

## 使用範例

### 食物代換

```bash
curl -X POST http://127.0.0.1:8000/api/exchanges/calculate \
  -H 'Content-Type: application/json' \
  -d '{"source_food":"白飯","source_amount":80,"target_food":"地瓜"}'
```

結果：80 公克白飯約為 2 份全榖雜糧，可代換成約 110 公克地瓜。

### RAG 查詢

```bash
curl -X POST http://127.0.0.1:8000/api/knowledge/query \
  -H 'Content-Type: application/json' \
  -d '{"question":"香蕉一份多少公克？","top_k":4,"use_llm":false}'
```

### 解析飲食敘述

```bash
curl -X POST http://127.0.0.1:8000/api/meals/parse \
  -H 'Content-Type: application/json' \
  -d '{"text":"早餐吃80克白飯和60克雞胸肉"}'
```

解析結果永遠標記 `requires_confirmation: true`，避免低信心結果直接寫入正式紀錄。對「片、根、顆」等模糊單位，只有文件提供明確換算時才會自動轉換，否則介面會要求人工確認。

## API

| Method | Path | 用途 |
|---|---|---|
| GET | `/health` | 存活檢查 |
| POST | `/api/documents/upload` | 上傳並索引 PDF |
| POST | `/api/knowledge/query` | RAG 查詢與頁碼引用 |
| GET | `/api/foods` | 查詢結構化食物資料 |
| GET | `/api/foods/recommendations` | 依收藏與使用次數取得食物推薦 |
| GET | `/api/foods/smart-recommendations` | 依當日剩餘營養與使用習慣排序推薦 |
| PUT | `/api/foods/{id}/favorite` | 加入或移除常吃食物 |
| POST | `/api/exchanges/calculate` | 同類食物等份代換 |
| POST | `/api/meals/parse` | 自然語言解析預覽 |
| POST | `/api/meals` | 確認後建立飲食紀錄 |
| DELETE | `/api/meals/{id}` | 刪除整筆飲食紀錄 |
| GET | `/api/meals/daily` | 每日飲食彙整 |
| GET/PUT | `/api/settings/nutrient-targets` | 讀取或更新每日營養素目標 |

## 測試

```bash
uv run ruff check app scripts tests
uv run pytest --cov=app --cov-fail-under=70
```

目前有 21 個測試，涵蓋健康檢查、食物代換、不同脂肪分類提示、自然語言解析、模糊單位、PDF 檔頭與可擷取文字驗證、飲食 CRUD、刪除後偏好一致性、營養目標、常吃食物推薦、Discord 摘要與通知、短期對話追問、重複建議過濾、Ollama 斷線降級、台灣時區、RAG 頁碼引用、API Key 與前端 XSS 防護。

## Docker

```bash
docker compose up --build
```

容器使用非 root 帳號執行，資料保存於 named volume。若要讓容器呼叫 macOS 上的 Ollama：

```bash
OLLAMA_MODEL=你的模型名稱 docker compose up --build
```

## Kubernetes

先把 `k8s/deployment.yaml` 和 `k8s/cronjob.yaml` 中的 image 改成自己的映像名稱，再執行：

```bash
kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/configmap.yaml
kubectl apply -f k8s/storage.yaml
kubectl apply -f k8s/ollama.yaml
kubectl apply -f k8s/deployment.yaml
kubectl apply -f k8s/cronjob.yaml
kubectl apply -f k8s/network-policy.yaml
```

Kubernetes 設計重點：

- `Deployment` 執行 FastAPI。
- readiness/liveness probes 判斷服務狀態。
- `PersistentVolumeClaim` 保存 SQLite 與文件索引。
- 獨立的 Ollama Deployment、Service、模型下載 Job 與 6Gi 模型 PVC。
- `CronJob` 觸發每日摘要工作。
- 非 root、停用 Service Account token、移除 Linux capabilities。
- Resource requests/limits 避免單一容器耗盡節點資源。
- NetworkPolicy 只允許同一個 `nutriflow` namespace 存取 API 與 Ollama；實際效果取決於叢集 CNI 是否支援 NetworkPolicy。

通知憑證不應提交到 Git。複製範例後填入 n8n 或 Discord Webhook：

```bash
cp k8s/secret.example.yaml k8s/secret.yaml
kubectl apply -f k8s/secret.yaml
```

CronJob 的通知順序為 Discord Bot、n8n、Discord Webhook。使用 n8n 時會傳送 `idempotency_key`、完整摘要與可直接發送的訊息；同一次排程只會走一條通知路徑，避免重複推播。

## 完整 Discord Bot

Discord Webhook 只能推送訊息；`scripts/discord_bot.py` 則是一個真正的互動 Bot，不需要讀取一般聊天內容，所有操作都透過 Slash Commands：

| 指令 | 功能 |
|---|---|
| `/today` | 查看今日熱量、蛋白質、碳水、脂肪與剩餘量 |
| `/goal` | 查看或設定每日營養目標 |
| `/log` | 解析自然語言餐點，使用按鈕確認後才保存 |
| `/recommend` | 依剩餘營養、收藏與實際使用次數推薦食物 |
| `/favorite` | 加入或移除常吃食物 |
| `/ask` | 查詢 RAG，回答附文件頁碼 |
| `/nutriflow_help` | 顯示可用指令 |

`/ask` 會依 Discord User ID 保存上一輪問題與回答 30 分鐘，因此可以接著詢問「有沒有別的？」；只保留一輪，避免上下文無限增長。Bot 或 API 呼叫不會把其他使用者的問答混入目前對話。

建立方式：

1. 在 [Discord Developer Portal](https://discord.com/developers/applications) 建立 Application 與 Bot。
2. Installation 使用 `applications.commands` 與 `bot` scopes；Bot 只需要 `Send Messages` 和 `Embed Links` 權限。
3. 開啟 Discord Developer Mode，取得測試伺服器的 Guild ID 與通知頻道的 Channel ID。
4. 複製 `k8s/secret.example.yaml` 為已被 `.gitignore` 排除的 `k8s/secret.yaml`，填入 `discord-bot-token`、`discord-guild-id`、`discord-channel-id` 和 API Key。
5. 套用 Secret 並部署 Bot：

```bash
kubectl apply -f k8s/secret.yaml
DEPLOY_DISCORD_BOT=1 ./scripts/deploy_kind.sh
kubectl -n nutriflow logs deployment/nutriflow-discord-bot
```

設定 Guild ID 時，指令會同步到指定的測試伺服器，適合開發階段立即驗證。未設定時會註冊為 Global Commands，Discord 端可能需要較長時間才顯示。

每天 21:00 的主動摘要仍由 Kubernetes CronJob 負責。若 Secret 同時提供 Bot Token 和 Channel ID，CronJob 會使用 Bot 身分發送；否則才依序降級到 n8n 或 Discord Webhook。Bot token 不可提交到 GitHub，若曾公開必須立即在 Developer Portal 重設。

MVP 使用 SQLite，因此 API 維持一個 replica。需要水平擴展時，下一步會改為 PostgreSQL/pgvector，並把 PDF 索引工作拆成 Kubernetes Job。

### 一鍵建立本機 kind 環境

```bash
./scripts/deploy_kind.sh
kubectl -n nutriflow port-forward service/nutriflow-api 8000:8000
```

腳本會建立 `nutriflow` kind cluster、建置唯一 tag 的 image、載入 node、套用 K8s manifests 並等待 API Ready。預設會一併部署 Ollama；若只想驗證 API：

```bash
DEPLOY_OLLAMA=0 ./scripts/deploy_kind.sh
```

本機已實際驗證：API 與 Ollama Deployment 均為 `1/1 Ready`、兩個 PVC 為 `Bound`、模型下載 Job 與手動摘要 Job 均成功完成，API Pod 能透過 Ollama Service 產生附頁碼的 RAG 回答。

## CI、Continuous Delivery 與 Trivy

`.github/workflows/ci.yml` 提供 CI 與 Continuous Delivery。

Pull Request 與所有 push 都會先執行 CI：

1. 使用鎖定版本安裝依賴。
2. 執行 Ruff 與 pytest，coverage 不得低於 70%。
3. 使用 Trivy 掃描 Python 依賴、Secret 和 Kubernetes／Docker misconfiguration。
4. 建立 Docker image 並掃描 High／Critical 漏洞。

只有 push 到 `main` 且 CI 全部通過，才會繼續執行 Delivery：

1. 建立 `linux/amd64` 與 `linux/arm64` image。
2. 將 commit SHA 與 `main` tag 推送到 GitHub Container Registry。
3. 產生一個已測試、已掃描且隨時可以部署的版本。

真正更新本機 kind 由使用者決定時機，再執行 `scripts/deploy_release.sh`。腳本會更新 API、Discord Bot 與 CronJob、等待 rollout、呼叫 `/health`，失敗時恢復上一版 image。

```mermaid
flowchart LR
    Change[Push / Pull Request] --> Test[Ruff + pytest]
    Change --> Scan[Trivy + Docker build]
    Test --> Gate{全部通過？}
    Scan --> Gate
    Gate -- 否 --> Stop[停止 pipeline]
    Gate -- PR --> Done[允許審查與合併]
    Gate -- main push --> GHCR[發布多架構 image 到 GHCR]
    GHCR --> Ready[可部署版本準備完成]
    Ready -.人工確認.-> Kind[更新本機 kind Kubernetes]
    Kind --> Health[Rollout + health check]
    Health -- 失敗 --> Rollback[恢復上一版 image]
```

之所以保留人工部署，是因為 kind 位於個人 Mac、不是公開 Production；電腦可能休眠，而且每次 push 都重啟 Bot 沒有實際價值。設定與操作方式請看 [CI 與版本發布說明](docs/cicd_setup.md)。

發現 High/Critical 問題時 pipeline 會失敗，必須修正或留下有依據的例外說明。

本機已使用 Trivy 0.77.0 實際驗證：repository scan 為 0 個 High/Critical 漏洞、0 misconfiguration、0 Secret；最新兩階段 runtime image scan 也是 0 個 High/Critical 漏洞與 0 Secret。

完整的本機品質與安全檢查可重複執行：

```bash
./scripts/security_scan.sh
```

## 面試簡報與專案導讀

`presentation/` 保留了這個專案的完整設計說明：

- `NutriFlow_AI_群聯二面.pptx`：可直接編輯的專案簡報與架構圖。
- `complete_project_notes.md`：從程式結構、資料流、RAG 到部署的完整新手教學版，包含系統與追問流程架構圖。
- `speaker_notes.md`：逐頁口頭講稿。
- `interview_qa.md`：常見技術追問與回答方向。
- `project_study_guide.md`：程式閱讀順序、Demo 流程與自我檢查表。
- `technical_issues_and_roadmap.md`：實際遇過的技術問題、解法、學習重點與分級擴充方向。

簡報可由 `presentation/build_deck.py` 重新產生；該腳本需要 `python-pptx`。

## 資料與安全界線

- PDF、SQLite、`.env` 不提交到 Git。
- 可選的 API Key 會保護所有 `/api/*` 路徑；`/health` 保持開放供 probes 使用。
- 檔名使用 `Path.name` 清理，避免路徑穿越。
- 目前只接受具有正確 PDF 檔頭、10MB 以下、100 頁以下的文件；解析失敗會刪除不完整檔案。
- 上傳檔案使用隨機內部名稱，避免同名覆蓋與路徑穿越。
- 前端不使用 `innerHTML` 顯示 LLM 或 PDF 內容，避免儲存型 XSS。
- LLM prompt 明確限制只能使用檢索內容。
- 不把低信心的自然語言解析直接寫入資料庫。
- 不提供疾病診斷或個人治療建議。

## 下一階段

- 繼續把剩餘食物表格整理成可驗證資料；目前已人工核對 69 種常用食物。
- PostgreSQL + pgvector 語意搜尋與全文搜尋混合檢索。
- n8n/Discord 每週趨勢摘要與人工確認工作流。
- 食物資料管理後台、修訂紀錄與來源版本管理。
- 以 Kubernetes Job 執行文件匯入，並加入 idempotency 和失敗重試。

