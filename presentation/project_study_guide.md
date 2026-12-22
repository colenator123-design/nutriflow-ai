# NutriFlow AI 專案熟悉指南

## 先記住這張心智圖

```mermaid
flowchart LR
    U[使用者] --> W[網頁]
    U --> D[Discord Bot]
    W --> A[FastAPI]
    D --> A
    A --> F[food_service<br/>精確計算]
    A --> R[document_service<br/>Hybrid RAG]
    F --> S[(SQLite)]
    R --> S
    R --> O[Ollama<br/>文字整理]
    K[K8s CronJob] --> A
    K --> N[Discord / n8n 通知]
```

```text
使用者
  ↓
FastAPI：驗證、分流、回傳
  ├─ 精確食物／代換 → food_service → 結構化資料 → Python 計算
  ├─ 文件問答       → document_service → Hybrid RAG → Ollama 整理
  ├─ 飲食紀錄       → SQLite → 營養目標、剩餘量與常吃排序
  └─ Discord        → Bot Slash Commands＋K8s CronJob 主動摘要
```

你要能用自己的話說：**為什麼要分成這四條路。**

閱讀方式：先沿著 `使用者 → FastAPI` 看請求怎麼進來，再看它為什麼分到 `food_service` 或 `document_service`。SQLite 是資料真值與狀態，Ollama 不是資料庫，也不負責精確計算。

## 讀程式的順序

### 第一輪：只看請求怎麼進出

1. `app/main.py`：找 `/api/knowledge/query`、`/api/exchanges/calculate`、`/api/meals/parse`。
2. `app/schemas.py`：看每個 API 的輸入、輸出格式。
3. `tests/test_api.py`：用測試案例理解「系統承諾什麼」。

目標：能從一個網址指出它最後呼叫哪個 service。

### 第二輪：理解兩個核心 service

1. `app/food_service.py`：69 種食物資料如何查詢、如何判斷分類、如何換算份數。
2. `app/document_service.py`：PDF 如何切段、關鍵字與 embedding 如何算分、何時呼叫 Ollama。
3. 特別追一次 `/ask`：「低脂蛋白質有哪些？」→「有沒有別的？」；觀察 `conversation_id`、短期記憶、遮蔽舊食物與輸出過濾。

目標：能解釋為什麼精確食物問題不直接走 LLM。

### 第三輪：理解部署與自動化

1. `k8s/deployment.yaml`：FastAPI、probe、resource、securityContext、PVC。
2. `k8s/ollama.yaml`：Ollama Deployment、Service、模型 PVC、下載 Job。
3. `k8s/cronjob.yaml`：誰在什麼時間觸發每日摘要。
4. `.github/workflows/ci.yml`：push 後依序跑什麼。
5. `scripts/security_scan.sh`：本機怎麼重跑安全檢查。

目標：能畫出 Slide 11 和 Slide 12，而不是只會念 YAML。

## 30 秒版本

我自己是健美選手，平常換食材時常要重翻教練給的代換表，再自己計算份量，所以我做了 NutriFlow。實作後我發現 AI 可能看錯表格數字，因此讓 AI 負責找資料和解釋，精確換算則交給核對過的資料與程式。使用者可以記錄餐點、查看剩餘營養並接收每日摘要；我也補上測試與部署流程，讓它不只是 Demo，而是真的可以運作。

## 3 分鐘版本

1. 痛點：PDF 難查；LLM 會把欄位看反；查完還要手算與追蹤。
2. 解法：文件問題走 Hybrid RAG；精確數字走結構化資料與 Python；口語餐點需確認才寫入。
3. 關鍵失敗：香蕉購買量 95 g 與可食量 70 g 被模型混淆，因此架構改為資料優先。
4. 工程化：FastAPI、Ollama、SQLite/PVC、K8s Job/CronJob、n8n/Discord。
5. 驗證：69 種食物、21 tests、82% coverage、Trivy 0 High/Critical，完整 K8s RAG 已實測。
6. 限制：SQLite 單 replica；要擴展先改 PostgreSQL/pgvector。

## Demo 順序（3–4 分鐘）

1. 開首頁，先指出四個區塊，不急著操作。
2. 問「香蕉一份多少公克？」：強調答案與來源頁碼。
3. 做「80 g 白飯換地瓜」：強調 Python 計算，不是 LLM。
4. 輸入「早餐吃 80 克白飯和 60 克雞胸肉」：停在確認畫面，說明 human-in-the-loop。
5. 顯示每日目標或摘要：說明 CronJob → n8n → Discord。
6. 若網路或模型失敗：直接切回投影片截圖，不要現場 debug 太久。

## 面試前自我檢查

- [ ] 我能在 30 秒內說清楚這個專案解決什麼問題。
- [ ] 我能不用看稿畫出整體架構。
- [ ] 我能解釋香蕉 95 g / 70 g 的失敗與修正。
- [ ] 我知道 RAG、Embedding、LLM 各做什麼，也知道它們沒做什麼。
- [ ] 我能說明為什麼目前只有一個 API replica。
- [ ] 我能分辨 Deployment、Job、CronJob、Service、PVC。
- [ ] 我能說明 Trivy 掃描的位置與 CI 失敗條件。
- [ ] 我能誠實說出三個限制與下一步。
- [ ] 我準備好模型暫時失效時的降級答案。
- [ ] 我能畫出 `/ask` 如何載入上一輪、重新檢索並避免重複。
- [ ] 我能把這套方法類比到群聯內部文件或研發流程。

