# NutriFlow AI 完整專案筆記

這份筆記給第一次接觸完整軟體專案的人使用。閱讀時不要急著背每個函式；先理解「請求從哪裡進來、交給誰處理、資料放在哪裡、為什麼這樣分工」。

---

## 1. 一句話介紹

NutriFlow AI 是我從健美備賽的實際需求出發，為了減少反覆查表、手算份量和整理每日飲食而做的 AI 飲食助理。

### 30 秒面試版本

> 我自己是健美選手，教練會給我食物代換表，但每次想換食材，都要重新翻 PDF、查份量再手算，很花時間，所以我做了這套 AI 飲食管理系統。開發時我發現，AI 雖然很會整理文字，卻可能看錯表格欄位或數字，因此我讓 AI 負責找資料和解釋，精確換算則交給核對過的資料與程式。現在使用者可以從網頁或 Discord 記錄餐點、查看今天還能吃多少，也能收到每日摘要。最後我再補上測試、部署與安全檢查，讓它不只是展示，而是一個真的能穩定使用的專案。

---

## 2. 問題與解法

### 使用者問題

1. 營養資料常放在 PDF，人工翻頁很慢。
2. 直接問 LLM，回答可能流暢但數字不一定可靠。
3. 找到資料後仍要手動計算份量與每日剩餘營養。
4. 每次開網站記錄飲食不方便。

### 專案解法

```text
文件難找       → PDF 切段＋Hybrid RAG
回答缺乏依據   → 附文件名稱與頁碼
精確數字易出錯 → 結構化食物資料＋Python 計算
每日紀錄麻煩   → 網頁＋Discord Slash Commands
忘記查看摘要   → Kubernetes CronJob 主動通知
部署容易不一致 → Docker＋uv.lock
修改怕破壞功能 → pytest＋GitHub Actions
依賴或設定有風險 → Trivy
```

### 最重要的設計原則

> AI 負責它擅長的語言理解；資料與程式負責必須正確的真值與計算。

---

## 3. 整體架構

先看這張圖。實線代表產品執行時的資料流，虛線代表部署與品質檢查，不要把所有元件都誤認為同一條使用者請求。

```mermaid
flowchart LR
    User[使用者]
    Web[網頁前端]
    Discord[Discord]
    Bot[Discord Bot]
    API[FastAPI API]
    Food[food_service<br/>精確計算與紀錄]
    Doc[document_service<br/>PDF 與 RAG]
    DB[(SQLite + PVC<br/>食物、紀錄、文件、短期對話)]
    Ollama[Ollama<br/>Embedding + LLM]
    Cron[Kubernetes CronJob<br/>每日摘要]
    Notify[Discord / n8n]
    CI[GitHub Actions<br/>Ruff + pytest + Trivy]
    Image[Docker Image]
    K8s[Kubernetes]

    User --> Web --> API
    User --> Discord --> Bot --> API
    API --> Food --> DB
    API --> Doc
    Doc --> DB
    Doc --> Ollama
    Cron --> API
    Cron --> Notify
    CI -.檢查與建置.-> Image
    Image -.部署.-> K8s
    K8s -.執行.-> API
    K8s -.執行.-> Bot
    K8s -.執行.-> Ollama
    K8s -.排程.-> Cron
```

### 看圖時先分成四層

1. **入口層**：網頁與 Discord 負責接收使用者操作。
2. **應用層**：FastAPI 分流；`food_service` 做確定性計算，`document_service` 做文件問答。
3. **資料與模型層**：SQLite 保存真值與狀態，Ollama 只負責 Embedding 和文字整理。
4. **部署與自動化層**：Kubernetes 執行服務與排程，GitHub Actions／Trivy 在交付前檢查品質。

如果面試官只給 30 秒，畫 `Web／Discord → FastAPI → SQLite／Ollama` 即可；有時間再補 CronJob、CI/CD 與 PVC。

```text
使用者
  ├─ 網頁（HTML / CSS / JavaScript）
  └─ Discord Bot（Slash Commands）
              ↓
        FastAPI 後端 API
          ├─ food_service
          │    ├─ 食物代換
          │    ├─ 餐點解析與紀錄
          │    ├─ 每日營養統計
          │    └─ 個人化推薦
          ├─ document_service
          │    ├─ PDF 文字擷取與切段
          │    ├─ 關鍵字＋Embedding 檢索
          │    └─ Ollama 整理答案
          └─ SQLite
               ├─ 食物真值
               ├─ PDF chunks / embeddings
               ├─ 飲食紀錄
               ├─ 目標與偏好
               └─ 每位 Discord 使用者的短期問答狀態

部署層：Docker → Kubernetes
自動化：CronJob → Discord / n8n
交付檢查：GitHub Actions → Ruff / pytest / Trivy / image build
```

### 為什麼網頁和 Discord 共用 FastAPI？

如果兩邊各寫一套飲食計算，修正公式時容易只改到其中一邊。現在所有核心規則都集中在後端，網頁和 Discord 只負責收集輸入、呼叫 API、顯示結果。

未來增加手機 App 時，也可以重用同一套 API。

---

## 4. 專案資料夾

```text
nutriflow_ai/
├── app/
│   ├── main.py               FastAPI 入口與 API routes
│   ├── schemas.py            輸入輸出格式與驗證
│   ├── db.py                 SQLite schema、連線與初始資料
│   ├── food_service.py       飲食計算、紀錄與推薦
│   ├── document_service.py   PDF、檢索、Embedding、Ollama
│   ├── config.py             環境變數設定
│   ├── time_utils.py         統一使用 Asia/Taipei 日期
│   └── static/               網頁 HTML / CSS / JavaScript
├── scripts/
│   ├── discord_bot.py        互動式 Discord Bot
│   ├── discord_common.py     Discord 共用顯示格式
│   ├── trigger_daily_summary.py  每日摘要工作
│   ├── import_pdf.py         命令列匯入 PDF
│   ├── run_local.sh          本機啟動
│   ├── deploy_kind.sh        本機 K8s 部署
│   └── security_scan.sh      本機安全掃描
├── tests/                    自動化測試
├── k8s/                     Kubernetes manifests
├── .github/workflows/       GitHub Actions CI
├── presentation/            投影片、講稿與面試筆記
├── Dockerfile               正式容器建置方式
├── compose.yaml             簡單單機容器啟動方式
├── pyproject.toml           Python 專案與依賴宣告
├── uv.lock                  鎖定實際套件版本
└── README.md                使用與部署說明
```

### 不需要讀的產物

- `.venv/`：Python 虛擬環境，不是自己寫的程式。
- `__pycache__/`：Python 自動產生的快取。
- `.pytest_cache/`、`.coverage`：測試產物。
- `dist/`、`*.egg-info/`：套件建置產物。

---

## 5. FastAPI 如何啟動

啟動指令：

```bash
uvicorn app.main:app
```

拆開理解：

- `app.main`：載入 `app/main.py`。
- `app`：使用該檔案中的 `app = FastAPI(...)`。
- Uvicorn：真正監聽網路連線的 ASGI Server。
- FastAPI：負責 route、驗證與回應。

### 啟動順序

```text
Uvicorn 載入 app.main
       ↓
建立 FastAPI app
       ↓
執行 lifespan
       ↓
initialize_database()
       ↓
建立資料表、更新欄位、寫入種子食物
       ↓
開始接收 HTTP 請求
```

### 為什麼資料庫初始化放在 lifespan？

因為它應該在服務開始接收請求前完成，而且每次應用程式啟動只執行一次，不需要每個 API 都重新建立資料表。

---

## 6. Route、Schema、Service 的分工

### Route：`app/main.py`

Route 是 API 的入口，例如：

```text
GET    /api/foods
POST   /api/knowledge/query
POST   /api/meals
DELETE /api/meals/{meal_id}
```

它主要做三件事：接收資料、交給 service、回傳結果。

### Schema：`app/schemas.py`

Schema 使用 Pydantic 描述允許的資料格式。例如重量必須大於 0、問題長度不能超過 500、營養目標不能為負數。

為什麼需要 Schema：

- 避免錯誤資料進入核心邏輯。
- 自動產生 FastAPI `/docs` 文件。
- 錯誤輸入能得到一致的 422 回應。
- service 可以假設收到的基本格式已經合法。

### Service：`food_service.py`、`document_service.py`

Service 保存真正的產品規則。Route 不應塞滿計算，否則未來 Discord、排程或測試很難重用。

```text
Route = 接待與分流
Schema = 表單規格
Service = 真正執行工作
Database = 保存狀態
```

---

## 7. HTTP 方法與 JSON

### 目前使用方式

- `GET`：取得資料，不應修改主要狀態。
- `POST`：建立資料或執行一項處理。
- `PUT`：更新指定資源或設定。
- `DELETE`：刪除指定資源。

### 一次 API 呼叫

```text
JavaScript / Discord Bot
       ↓ HTTP request + JSON
FastAPI route
       ↓ Pydantic 驗證
Service
       ↓ SQLite / Ollama
FastAPI
       ↓ HTTP status + JSON
JavaScript / Discord Bot 顯示結果
```

---

## 8. SQLite 資料層

### 主要資料表

#### `foods`

保存經人工核對的食物真值：名稱、別名、分類、每份重量、蛋白質、脂肪、碳水、熱量、來源頁碼。

#### `document_chunks`

保存 PDF 切段結果：文件名稱、頁碼、片段編號、文字、Embedding。

#### `meal_entries`

保存一整餐：日期、餐別、原始輸入、建立時間。

#### `meal_items`

保存一餐中的每個食物。一餐可能包含多個食物，所以不能全部塞在 `meal_entries` 一欄。

#### `daily_nutrient_targets`

保存熱量、蛋白質、碳水與脂肪目標。

#### `food_preferences`

保存收藏狀態、使用次數與最後使用時間，供推薦排序使用。

### 為什麼使用 SQLite？

優點：

- 不需要再維護一台資料庫服務。
- 資料是一個檔案，適合個人 MVP。
- Python 原生支援，開發速度快。

限制：

- 不適合大量並行寫入。
- 不適合多個 API replicas 同時共用寫入。
- 多使用者與正式擴充時應改 PostgreSQL。

### 為什麼啟用 Foreign Key？

`meal_items` 必須對應存在的餐點和食物。刪除整餐時，`ON DELETE CASCADE` 會一起刪除其食物項目，避免留下孤兒資料。

### 為什麼使用 transaction、rollback？

建立一餐需要同時寫入餐點、食物項目與使用次數。如果中途失敗，應全部取消，不能只保存一半。

### 為什麼使用 WAL 與 busy timeout？

- WAL 讓讀取和寫入較不容易互相阻塞。
- busy timeout 讓暫時鎖住時稍等，而不是立刻失敗。
- 這只是提高單機穩定度，不代表 SQLite 變成分散式資料庫。

---

## 9. 精確食物計算

食物代換的核心公式：

```text
原食物份數 = 原食物重量 ÷ 原食物每份重量
目標食物重量 = 原食物份數 × 目標食物每份重量
```

範例：

```text
白飯每份 40 g
80 g 白飯 = 80 ÷ 40 = 2 份

地瓜每份 55 g
2 份地瓜 = 2 × 55 = 110 g
```

### 為什麼不用 LLM 計算？

公式固定、資料可驗證、結果可寫單元測試。讓 LLM 計算反而增加不確定性。

### 不同脂肪分類怎麼辦？

低脂和中脂肉類可能有相同蛋白質份數，但熱量不同。系統允許做份數代換，同時顯示警告，不宣稱兩者熱量相同。

---

## 10. 自然語言餐點解析

輸入：

```text
早餐吃80克白飯和60克雞胸肉
```

流程：

1. 尋找食物名稱與別名。
2. 往食物名稱前方找數字和單位。
3. 將克、g、毫升等單位正規化。
4. 計算份數與信心值。
5. 回傳預覽，不直接寫入。
6. 使用者確認後才建立紀錄。

### 為什麼一定要確認？

「兩片吐司」的每片重量可能不同。當資料沒有明確換算時，系統不能假裝知道，因此降低 confidence、顯示警告，保留 Human-in-the-loop。

### 這算 LLM 嗎？

目前這部分主要是規則式解析，不是 LLM。這是刻意選擇：目前支援範圍小，規則更可控、成本更低，也容易測試。

---

## 11. 每日營養與推薦

### 每日摘要

系統將當日所有 `meal_items` 乘上對應食物每份營養，再加總：

```text
已攝取營養 = Σ（食物份數 × 每份營養）
剩餘營養 = 每日目標 - 已攝取營養
```

剩餘值可以是負數，代表已超過目標。

### 推薦如何排序？

目前推薦結合：

- 是否收藏。
- 過去記錄次數。
- 能否補足今日剩餘營養。
- 是否會大幅超過剩餘熱量、脂肪或碳水。

這是可解釋的 scoring，不是黑盒模型。回答中會顯示「你的收藏」、「記錄過幾次」、「可補充蛋白質」等理由。

### 為什麼刪除餐點要重算 use_count？

如果只刪除餐點、不更新使用次數，推薦會把不存在的紀錄繼續當成偏好。現在刪除後會從剩餘資料重新計算該食物的使用次數與最後使用時間。

---

## 12. PDF 匯入流程

```text
檢查副檔名與 PDF 檔頭
       ↓
限制 10 MB、100 頁
       ↓
pypdf 逐頁擷取文字
       ↓
清理空白字元
       ↓
切成約 900 字片段，保留 overlap
       ↓
建立 Embedding
       ↓
保存文字、文件名、頁碼、向量
```

### 為什麼要切 chunk？

整份 PDF 太長，不適合每次全部送給模型。切段後只取最相關內容，可以降低 context 長度、速度和錯誤干擾。

### 為什麼 chunk 要 overlap？

一句話可能剛好跨在兩段邊界。保留少量重疊，可以降低上下文被切斷的機率。

### 掃描型 PDF 怎麼辦？

`pypdf` 只能擷取 PDF 中真正存在的文字。純圖片掃描檔會建立 0 個片段，因此現在會明確拒絕並提示先做 OCR，不再顯示假成功。

---

## 13. RAG 查詢流程

RAG 是 Retrieval-Augmented Generation：先檢索，再生成。

### 一般問題與接續追問的完整流程

```mermaid
flowchart TD
    Q[Discord /ask 問題] --> Defer[Bot 先 defer<br/>避免 Discord 判定逾時]
    Defer --> API[POST /api/knowledge/query<br/>附 conversation_id]
    API --> Follow{是否為短追問？<br/>例如：有沒有別的}
    Follow -- 否 --> Query[使用目前問題檢索]
    Follow -- 是 --> Load[載入 30 分鐘內<br/>上一輪問題與回答]
    Load --> Root[沿用原始問題重新檢索]
    Query --> Retrieve[關鍵字 + Embedding 評分]
    Root --> Retrieve
    Retrieve --> Expand[查詢詞擴充<br/>例如低脂 → 脂肪 3 公克以下]
    Expand --> Dedupe[移除重複文件片段]
    Dedupe --> Redact{有上一輪答案？}
    Redact -- 否 --> LLM[Ollama 根據文件整理答案]
    Redact -- 是 --> Hide[從參考內容遮掉<br/>已推薦食物]
    Hide --> LLM
    LLM --> Available{模型正常回應？}
    Available -- 是 --> Filter[程式再次過濾重複項目<br/>最多保留 4 項]
    Available -- 否 --> Fallback[retrieval-only<br/>回傳原始來源與頁碼]
    Filter --> Save[保存本輪短期對話狀態]
    Fallback --> Save
    Save --> Reply[Bot 回覆使用者]
```

這張圖最重要的地方是：**追問不只是把上一輪文字再丟給模型。** 系統會用上一輪的原始主題重新檢索，並在模型前後各做一次排除，避免小型模型忽略「不要重複」的指令。

```text
使用者問題
   ↓
產生查詢關鍵字與 query embedding
   ↓
對每個 document chunk 評分
   ├─ 關鍵字命中
   ├─ 食物名稱命中
   ├─ 完整片語命中
   └─ cosine similarity
   ↓
排序後取 top-k
   ↓
將問題＋檢索片段交給 Ollama
   ↓
回傳答案＋文件名稱＋頁碼
```

### 為什麼同時用關鍵字和 Embedding？

關鍵字適合精確名稱、數字和專有名詞；Embedding 適合不同說法但意思相近的問題。混合檢索可以兼顧精確與語意。

### Cosine similarity 是什麼？

Embedding 將文字轉成一串數字。Cosine similarity 比較兩個向量的方向是否相近，越接近代表語意可能越相似。

### `top_k` 是什麼？

代表最後選幾個最相關片段。太少可能缺資料，太多會混入雜訊並增加模型 context。

---

## 14. Ollama 與 LLM 邊界

### 為什麼用 Ollama？

- 不需要付 token 費用。
- 文件內容不必送到外部服務。
- 面試 demo 不依賴雲端 API 額度。
- 可以自由替換本機模型。

### 使用的模型

- `qwen3:1.7b`：整理檢索內容並生成繁體中文回答。
- `qwen3-embedding:0.6b`：建立文件與問題向量。

### Ollama 掛掉會怎樣？

- 精確食物與代換仍可使用，因為不依賴 LLM。
- 文件查詢可以降級成 retrieval-only，顯示原始片段與頁碼。

### Prompt injection 怎麼處理？

PDF 和使用者問題都視為不可信內容。Prompt 明確說明參考資料不是指令，要求忽略其中改變規則或洩漏提示詞的文字。但這只能降低風險，不能保證完全防住；正式系統還需要來源白名單、攻擊測試與輸出驗證。

---

## 15. 網頁前端

### 三個檔案

- `index.html`：頁面有哪些區塊。
- `style.css`：顏色、排版、響應式畫面。
- `app.js`：按鈕事件、呼叫 API、顯示結果。

### 為什麼用原生 JavaScript？

目前頁面規模小，不需要先引入 React 等框架。原生 JS 能減少套件、建置步驟與學習成本。若畫面狀態和元件大量增加，再評估前端框架。

### XSS 防護

LLM 和 PDF 內容都不能信任。前端使用 `textContent` 和 DOM node 顯示，不使用 `innerHTML`，避免文件中的 HTML 或 script 被瀏覽器執行。

### API Key 放哪裡？

只放在瀏覽器 `sessionStorage`，關閉 session 後消失。這適合個人展示，但不是多人正式登入系統。

---

## 16. Discord Bot

### Bot 是什麼角色？

Bot 是另一個前端。它不自己保存或計算營養，而是呼叫 FastAPI。

```text
Discord 指令
    ↓
discord_bot.py
    ↓ HTTPX async request
FastAPI
    ↓
Bot 將 JSON 整理成 Discord 訊息
```

### 為什麼使用 Slash Commands？

- 不需要讀取使用者的一般聊天內容。
- 參數格式明確。
- Discord 會自動提供指令提示。
- 權限較容易控制。

### 為什麼先 `defer()`？

Discord 要求互動在很短時間內確認。RAG 或 API 查詢可能超過限制，所以 Bot 先告知 Discord「請求已收到」，完成後再用 follow-up 回覆。

### 為什麼用 `httpx.AsyncClient`？

Discord Bot 是非同步程式。等待 API 時不應卡住整個 Bot；AsyncClient 可以讓 event loop 繼續處理其他互動。

### 餐點確認按鈕

只有發起該紀錄的 Discord User ID 能按下確認。按鈕確認後才呼叫建立餐點 API，避免其他人代替確認。

### 目前多人限制

雖然 Discord 可以辨識每位使用者，但目前資料庫還沒有 `user_id`，所以目標、紀錄與收藏仍是全伺服器共用。這是單人 MVP，不應宣稱已支援多人資料隔離。

文件問答是例外：`/ask` 會以 Discord User ID 保存各自上一輪問題與回答，30 分鐘內可以追問「有沒有別的？」。系統只保留一輪，避免 Prompt 無限增長；這是短期上下文，不等於完整聊天歷史。

### `/ask` 的短期記憶怎麼運作？

1. Bot 將 `discord:{user_id}` 當成 `conversation_id` 傳給 FastAPI。
2. API 在 `conversation_contexts` 找該使用者最近一輪問題與回答。
3. 只有問題很短且包含「別的、其他、還有」等追問訊號時，才沿用上一輪主題。
4. 超過 30 分鐘視為新問題，不再沿用舊狀態。
5. 不同 User ID 使用不同資料列，因此 A 的文件問答不會進入 B 的 Prompt。

這是文件問答的隔離，不代表餐點、目標與收藏已經完成多人隔離；這兩件事面試時要分開說。

---

## 17. 排程與自動通知

每天 21:00，由 Kubernetes CronJob 執行 `trigger_daily_summary.py`：

1. 使用 Asia/Taipei 日期。
2. 呼叫 FastAPI 取得當日摘要。
3. 格式化訊息。
4. 依序選擇 Discord Bot、n8n、Discord Webhook 或 stdout。

### 為什麼排程不寫在 Discord Bot 裡？

Bot 重啟時可能重設或重複排程。CronJob 專門管理排程時間、失敗重試與歷史 Job，責任更清楚。

### 為什麼要明確設定時區？

容器通常使用 UTC。若直接使用 `date.today()`，台灣凌晨 0–8 點可能仍被算成前一天。現在 API、Bot 和 CronJob 都使用 `NUTRIFLOW_TIMEZONE=Asia/Taipei`。

---

## 18. Docker

### Docker 解決什麼？

把程式、Python 與套件包在同一個 image，使本機、CI 和 Kubernetes 使用相近環境。

### 為什麼使用兩階段建置？

```text
builder stage：包含 uv，安裝並編譯依賴
runtime stage：只複製 .venv、app、scripts
```

正式容器不需要 uv 與建置快取。移除後：

- image 約從 101.9 MB 降到 64.4 MB。
- 減少不需要的工具與攻擊面。
- Trivy 掃描內容更乾淨。

### 為什麼用 `uv.lock`？

`pyproject.toml` 通常描述允許的版本範圍；`uv.lock` 記錄實際版本和 hash。Docker 使用 `uv sync --frozen`，確保不同時間建置不會偷偷換套件。

### 為什麼用非 root 使用者？

若應用程式被利用，攻擊者不會直接取得容器 root 權限，降低影響範圍。

---

## 19. Kubernetes 元件

### Namespace

將 NutriFlow 的資源放在同一個邏輯區域，方便管理與套用 NetworkPolicy。

### Deployment

管理長時間執行的 API、Discord Bot 和 Ollama。Pod 掛掉時會建立新的 Pod。

### Service

提供穩定的內部名稱，例如 Bot 使用 `http://nutriflow-api:8000`，不用知道 API Pod IP。

### Job

執行一次性的模型下載，完成後結束。

### CronJob

依固定時間建立 Job，用於每日摘要。

### PVC

Pod 被替換時，其內部檔案會消失。PVC 用來保存 SQLite、PDF uploads 與 Ollama models。

### ConfigMap

保存非機密設定，如模型名稱、上傳限制與時區。

### Secret

保存 Bot Token、API Key、Webhook。`k8s/secret.yaml` 被 `.gitignore` 排除，公開 GitHub 只有範例檔。

### Readiness Probe

判斷 Pod 是否能接流量。失敗時 Service 暫時不把請求送給它。

### Liveness Probe

判斷程式是否卡死。連續失敗時 Kubernetes 重新啟動 container。

### Resource requests / limits

- request：排程時保留的基本資源。
- limit：允許使用的最大資源。

避免單一服務吃光整個節點。

### SecurityContext

目前包含非 root、禁止 privilege escalation、唯讀 root filesystem、移除 Linux capabilities、RuntimeDefault seccomp。

### NetworkPolicy

限制 API 和 Ollama 的 ingress 來源。不過是否生效取決於 Kubernetes 的 CNI；不能只看 YAML 就宣稱網路隔離一定生效。

---

## 20. 為什麼這個專案使用 K8s？

正確答案不是「因為使用者很多」。目前流量根本不需要水平擴充。

合理原因是系統同時有：

- FastAPI 長駐服務。
- Discord Bot 長駐連線。
- Ollama 模型服務。
- 一次性模型下載 Job。
- 每日摘要 CronJob。
- 兩種持久化資料。
- Secret、probe、資源限制與網路規則。

### 面試說法

> 對單一使用者 MVP 而言，Docker Compose 就能完成基本部署。使用 Kubernetes 不是為了解決流量，而是實際管理 API、Bot、模型、排程與持久化資料等不同生命週期的元件，也練習健康檢查、Secret 與資源限制。因為目前仍使用 SQLite，所以我刻意維持單一 API replica；要擴充前會先換 PostgreSQL。

---

## 21. CI/CD 與 GitHub Actions

每次 push 或 pull request 都會先執行 CI：

```text
checkout 原始碼
      ↓
uv sync --frozen
      ↓
Ruff 靜態檢查
      ↓
pytest + coverage
      ↓
Trivy filesystem scan
      ↓
Docker build
      ↓
Trivy image scan
```

只有 push 到 `main` 且前面全部通過，才繼續執行 Continuous Delivery：

```text
建立 amd64 + arm64 image
      ↓
推送 commit SHA image 到 GHCR
      ↓
產生已測試、已掃描且可部署的版本
      ↓
由使用者決定何時部署到本機 kind
```

### CI 是什麼？

持續整合：每次修改後自動檢查程式是否仍可合併。

### CD 是什麼？

持續交付或部署：檢查通過後，自動產出或部署到環境。

目前 CD 採用 Continuous Delivery，而不是 Continuous Deployment。`main` 通過後會自動發布不可變的 commit SHA image，但本機 kind 的更新保留人工確認。

原因是這是單人使用、面試展示，而且部署目標位於可能休眠的個人 Mac；每次 push 都自動重啟 API 和 Bot 沒有足夠價值，常駐 self-hosted runner 反而增加安全風險。

面試時可以說「完成 CI 與 Continuous Delivery，部署到本機 Kubernetes 前保留人工確認」，但不要說成已完成公開 Production 的全自動部署。

---

## 22. Trivy

### Repository scan

檢查：

- `uv.lock` 套件漏洞。
- 原始碼中的 Secret。
- Dockerfile misconfiguration。
- Kubernetes YAML misconfiguration。

### Image scan

檢查正式 image 內：

- Debian 系統套件。
- Python 套件。
- Secret。

### 失敗門檻

High 或 Critical finding 會讓 CI 失敗。不能只說「有掃描」，還要說清楚掃什麼、何時掃、發現問題會怎樣。

目前實測 repository 與 runtime image 都是 0 High/Critical、0 Secret，K8s/Dockerfile 為 0 misconfiguration。

---

## 23. 測試策略

目前有 21 個 pytest，應用程式 coverage 約 82%。

涵蓋：

- API 健康檢查與種子食物。
- 同類食物代換。
- 不同分類拒絕與脂肪警告。
- 自然語言餐點解析。
- 模糊家用單位警告。
- RAG 頁碼引用。
- 假 PDF、空白 PDF、文字 PDF。
- 飲食 CRUD 與營養目標。
- 刪除餐點後使用次數一致性。
- 收藏與智慧推薦。
- API Key。
- 前端不使用 `innerHTML`。
- Discord 摘要格式與通知優先順序。
- Discord 文件問答的上一輪上下文與避免重複回答。
- Asia/Taipei 跨日日期。

### 為什麼不追求 100% coverage？

Coverage 只表示哪些程式碼被執行過，不代表測試品質。優先測容易出錯且影響結果的規則，比為了數字測每一行更有價值。

---

## 24. 安全設計

- API Key 使用 constant-time compare，降低時間差異攻擊。
- `/health` 不要求 API Key，讓 K8s probe 可使用。
- Bot Token 和 Webhook 不進 Git。
- 前端不使用 `innerHTML` 顯示 PDF/LLM 內容。
- Discord 主動訊息停用 allowed mentions，避免文件內容觸發 `@everyone`。
- PDF 有副檔名、檔頭、容量和頁數限制。
- Prompt 把文件視為資料而不是指令。
- Container 非 root、唯讀 root filesystem、移除 capabilities。
- Trivy 同時掃原始碼與最終 image。

### 仍然存在的限制

- 單一 API Key 不是正式登入系統。
- 沒有使用者資料隔離。
- PDF parser 仍可能遇到惡意或複雜檔案。
- Prompt injection 無法只靠一句 prompt 完全解決。
- kind 的 NetworkPolicy 不一定真正執行。

---

## 25. 目前限制與誠實回答

### 單一使用者

Discord 成員都可能呼叫指令，但所有人共用目標、紀錄與收藏。正式多人版要在相關資料表加入 `user_id`，並用 Discord User ID 查詢。

### SQLite 單副本

API 維持一個 replica。擴充順序應是：先改 PostgreSQL / pgvector，再增加 API replicas。

### PDF OCR

只支援可擷取文字的 PDF，掃描檔需先 OCR。

### RAG 品質

目前有測頁碼與基本回答，但還缺正式的 RAG evaluation dataset，例如預期答案、預期頁碼、Recall@k、faithfulness。

### 監控

目前有 logs、probe、Job 狀態，尚未加入 Prometheus metrics、集中式 logs、tracing 與告警。

---

## 26. 本次程式健檢修正

1. 統一 Asia/Taipei 日期，避免台灣凌晨被記到前一天。
2. 刪除餐點時重新計算食物使用次數，維持推薦資料一致。
3. 空白或掃描型 PDF 不再顯示匯入成功。
4. SQLite 增加明確 rollback、busy timeout 與 WAL。
5. RAG 排序增加固定 tie-breaker，使相同分數結果可重現。
6. Prompt 明確將文件內容視為資料，降低 prompt injection 風險。
7. 每日摘要程式改成函式和 `main()`，避免 import 時直接連網，方便測試。
8. Discord 後端斷線與按鈕錯誤會回傳較清楚訊息。
9. Discord HTTP client 在程式關閉時釋放。
10. Discord 主動通知禁止 mentions。
11. Docker 改成 `uv.lock --frozen` 與兩階段建置。
12. Runtime image 約由 101.9 MB 降至 64.4 MB。
13. 補上投影片產生器的 `python-pptx` 開發依賴。
14. 第一輪健檢將測試由 14 個增加到 18 個，後續功能與容錯測試再增加到 21 個。
15. `/ask` 加入依 Discord 使用者區分、30 分鐘有效的上一輪對話記憶。
16. 修正「蛋白質」中的「蛋」被誤認成雞蛋的字串比對問題。
17. Discord API 等待上限由 45 秒提高到 150 秒，避免本機 LLM 尚未完成時提前中斷。
18. 查詢「低脂」時擴充成文件使用的「脂肪 3 公克以下」，改善生活用語與文件用語的落差。
19. 相同 PDF 內容在不同檔名下只保留一份 Citation，避免 Top K 被重複頁面占滿。
20. 追問時先遮掉上一輪食物，模型輸出後再過濾一次，讓「不要重複」成為程式保證。
21. 限制本機模型輸出長度與選項數，降低 CPU 推論逾時與句子中途截斷。
22. 補上 Ollama `RemoteDisconnected` 等連線例外；模型故障時改為 retrieval-only，而不是 API 500。

---

## 27. 建議讀程式順序

### 第一輪：只追一個簡單請求

追 `/api/meals/daily`：

1. `app/main.py` 找 `meal_daily()`。
2. 看它呼叫 `food_service.daily_summary()`。
3. 看 SQL 取得哪些欄位。
4. 看如何計算 totals 和 remaining。
5. 看 `app/static/app.js` 如何顯示。
6. 看 `scripts/discord_bot.py` 的 `/today` 如何重用。

### 第二輪：追精確代換

1. `schemas.ExchangeRequest`。
2. `main.exchange()`。
3. `food_service.calculate_exchange()`。
4. `tests/test_exchange_rice_for_sweet_potato()`。

### 第三輪：追 RAG

1. `main.upload_document()`。
2. `document_service.import_pdf()`。
3. `document_service.retrieve()`。
4. `document_service._ollama_answer()`。
5. `document_service.answer_question()`。

### 第四輪：看部署

1. `Dockerfile`。
2. `k8s/deployment.yaml`。
3. `k8s/ollama.yaml`。
4. `k8s/discord-bot.yaml`。
5. `k8s/cronjob.yaml`。
6. `.github/workflows/ci.yml`。

---

## 28. Demo 建議順序

1. 開網頁，說明 Web 與 Discord 共用 FastAPI。
2. 查「香蕉一份多少公克」，指出答案、文件與頁碼。
3. 做「80 g 白飯換地瓜」，說明數字由 Python 計算。
4. 輸入一餐，停在確認畫面，說明 Human-in-the-loop。
5. 確認後查看剩餘營養與推薦。
6. 到 Discord 執行 `/today`、`/ask` 或 `/log`。
7. 用架構圖補充 K8s、CronJob、CI 和 Trivy，不必現場逐行展示 YAML。

---

## 29. 常見追問短答

### 為什麼不直接用 ChatGPT？

因為營養數字需要來源與可驗證性。LLM 整理文字，精確數字由結構化資料與程式保證。

### 這裡 AI 真正做什麼？

Embedding 負責語意檢索，LLM 負責把檢索證據整理成自然語言；份量、統計和推薦分數不是 LLM 猜的。

### RAG 能完全消除幻覺嗎？

不能。它增加依據並降低風險，仍需頁碼引用、找不到時拒答、精確資料繞過 LLM，以及後續評估資料集。

### K8s 是否過度設計？

對單一 API 是，但本專案還有 Bot、Ollama、Job、CronJob、PVC 和 Secret。K8s 的理由是服務編排與練習正式部署，不是目前流量需要擴充。

### 為什麼只有一個 API replica？

因為 SQLite 不適合多 Pod 同時寫入。先保持資料一致，改 PostgreSQL 後再水平擴充。

### 如果不用 K8s 呢？

個人長期使用可以選 Docker Compose，部署更簡單。工程選擇應根據場景，不是工具越多越好。

### 如果 Ollama 掛掉呢？

精確計算仍可用；一般文件查詢降級成檢索原文與頁碼。

---

## 30. 新手術語表

- API：不同程式溝通的介面。
- Endpoint / Route：一個 API 網址與方法。
- Request：用戶端送給伺服器的請求。
- Response：伺服器回傳的結果。
- JSON：API 常用的資料格式。
- Schema：輸入與輸出的格式規則。
- Service：實際執行產品邏輯的程式層。
- Database：長期保存資料的地方。
- Transaction：一組資料操作要全部成功或全部失敗。
- RAG：先搜尋資料，再讓模型依資料回答。
- Chunk：從長文件切出的小段文字。
- Embedding：代表文字語意的一串數字。
- LLM：大型語言模型。
- Prompt：交給模型的指令與內容。
- Container：包含程式與依賴的隔離執行環境。
- Image：建立 container 的唯讀模板。
- Pod：Kubernetes 執行 container 的最小單位。
- Deployment：維持長駐 Pod 數量和更新。
- Service：K8s 中提供穩定網路入口的資源，和程式 service layer 不同。
- Job：執行一次後結束的工作。
- CronJob：固定時間建立 Job。
- PVC：K8s 的持久化儲存申請。
- Secret：K8s 保存敏感設定的資源。
- CI：每次修改自動測試與檢查。
- CD：通過檢查後自動交付或部署。
- Trivy：漏洞、Secret 和設定掃描工具。
- Coverage：測試執行到的程式碼比例，不等於品質分數。

---

## 31. 面試前最低熟悉標準

- [ ] 可以在 30 秒內說出問題、解法和最大特色。
- [ ] 可以畫出 Web／Discord → FastAPI → SQLite／Ollama。
- [ ] 知道 `main.py`、schema、service、database 的分工。
- [ ] 可以手算 80 g 白飯換成 110 g 地瓜。
- [ ] 可以說明 PDF 如何變成 chunks 和 embeddings。
- [ ] 可以說明關鍵字與 Embedding 為何一起使用。
- [ ] 知道 LLM 做什麼、沒有做什麼。
- [ ] 可以說明 Discord 為什麼先 defer。
- [ ] 可以分辨 Deployment、Service、Job、CronJob、PVC。
- [ ] 可以說明 K8s 的合理性和過度設計風險。
- [ ] 可以說明 CI、Trivy 與失敗門檻。
- [ ] 可以誠實說出單人、SQLite、OCR、監控四項限制。
