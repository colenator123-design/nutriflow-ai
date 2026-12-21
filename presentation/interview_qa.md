# NutriFlow AI 面試追問題庫

回答原則：先給一句結論，再說理由與實際證據。不要先丟一串技術名詞。

## 最高機率題

### 1. 為什麼不直接用 ChatGPT / Gemini？

因為這個場景有精確數字與個人紀錄，答案需要可追溯。通用 LLM 可以解釋文字，但不保證欄位辨識與計算一定正確。NutriFlow 把可信 PDF、人工核對資料與 Python 計算放在真值層，LLM 只整理已找到的證據。

### 2. 這個專案裡 AI 真正做了什麼？

三件事：理解自然語言問題、用 Embedding 找語意相近的文件片段、把檢索證據整理成易讀答案。精確重量、份數與每日統計不是 AI 算的，而是程式算的。

### 3. RAG 怎麼避免幻覺？能完全避免嗎？

不能保證完全沒有。我的降低方式是：限制 prompt 只能使用檢索片段、答案附頁碼、找不到資料時明確說不足；精確食物問題則繞過生成模型，直接走結構化資料。未來還會加入固定測試題與答案評分。

### 4. 為什麼同時用關鍵字與 Embedding？

營養文件同時有「精確字詞」和「語意問法」。食物名稱、克數適合關鍵字；例如「一份香蕉多重」和「香蕉可食量」文字不同但語意相近，Embedding 比較有幫助。混合後比只用其中一種穩定。

### 5. 為什麼選 Qwen 與 Ollama？

這個 MVP 重視零 token 費用、資料不外送與本機可重現，所以用 Ollama。`qwen3:1.7b` 體積較小，足以整理短 context；`qwen3-embedding:0.6b` 用於語意索引。它不是因為一定最準，而是符合本機資源與成本限制。

### 6. 為什麼要用 Kubernetes？Docker 不夠嗎？

只有單一 API 時 Docker 就足夠；這個專案除了 API，還有不同生命週期的 Ollama、模型下載 Job、每日 CronJob 與兩份持久化資料。K8s 讓部署、健康檢查、資源限制、排程與網路界線集中管理。若只是展示單機功能，我會選 Docker Compose，不會硬上 K8s。

### 7. 為什麼 API 只有一個 replica？這不是沒有高可用嗎？

是，目前不是高可用。原因是 SQLite 和本機索引使用單一 PVC，多個 API Pod 同時寫入會產生一致性風險。先固定一個 replica 是誠實且安全的做法。要擴展時先換 PostgreSQL / pgvector，再增加 replica。

### 8. n8n 在這裡的價值是什麼？

n8n 負責把技術服務接到業務流程，例如條件判斷、重試、人工審核、通知通路與錯誤分支。NutriFlow API 只產生結構化摘要，工作流怎麼走交給 n8n，因此改通知規則時不用重新部署 API。

### 9. Trivy 掃什麼？你真的有跑嗎？

有。filesystem scan 檢查 Python 依賴漏洞、Secret、Dockerfile 與 Kubernetes misconfiguration；image scan 檢查容器映像中的套件漏洞。CI 將 High/Critical 設成失敗門檻。本機實測 repository 與 image 都是 0 High/Critical，且沒有 Secret。

### 10. 你怎麼測這個系統？

目前 21 個 pytest，約 82% coverage。涵蓋健康檢查、代換、脂肪差異、口語解析、模糊單位、PDF 驗證、餐點 CRUD、刪除後資料一致性、營養目標、常吃推薦、Discord 摘要、短期對話追問、重複建議過濾、Ollama 斷線降級、台灣時區、頁碼引用、API Key 與 XSS。K8s 另外實測 Pod Ready、PVC Bound、模型 Job、摘要 Job 與完整 RAG。

## 深入技術題

### 11. PDF 表格為什麼不全部自動轉成資料庫？

表格抽取容易發生跨欄錯位，而營養數字錯一欄就可能誤導使用者。MVP 先把 69 種常用食物人工核對成精確層；其餘內容仍可透過 RAG 查原文。未來會做半自動抽取，但必須經人工審核與版本紀錄才發布。

### 12. Embedding 存在哪裡？為什麼不用向量資料庫？

目前是小型 MVP，索引與 metadata 存在本機資料層，資料量不大，不需要先引入額外服務。當文件數量與查詢量增加時，會移到 PostgreSQL + pgvector，取得索引、查詢與多副本支援。

### 13. 如何處理 prompt injection？

文件內容一律視為資料，不視為系統指令；prompt 限制只能根據 context 回答。更完整的版本還需要文件來源白名單、內容掃描、輸出 schema 驗證與攻擊測試。RAG 並不會自動消除 prompt injection。

### 14. API Key 安全嗎？

它只適合單人展示或內部 MVP，不等於完整身分系統。Key 保護 `/api/*`，`/health` 保持開放給 probe；前端只存在 sessionStorage。多人正式環境會換 OAuth/OIDC、使用者隔離與 RBAC。

### 15. 前端 XSS 怎麼處理？

LLM 與 PDF 都是不可信輸入，所以顯示結果使用 `textContent` 與 DOM node，不用 `innerHTML`。測試也會確認危險字串不被直接插入 HTML。

### 16. NetworkPolicy 有什麼限制？

manifest 已限制同 namespace 的存取，但是否真的生效取決於 CNI。kind 預設環境不一定完整執行 NetworkPolicy，因此我不會聲稱已在 kind 證明網路隔離；正式環境要用支援 policy 的 CNI，再做連線測試。

### 17. readiness 與 liveness 差在哪裡？

readiness 判斷 Pod 能不能接流量；失敗時會先從 Service endpoint 移除。liveness 判斷程序是否卡死；持續失敗會重啟 container。NutriFlow 兩者目前都檢查 `/health`，正式版可以再把 readiness 加上必要依賴狀態。

### 18. CI 和 CD 有什麼差別？這個專案做到哪裡？

CI 是每次變更自動 lint、測試、掃描與 build。CD 是通過後持續交付或部署到環境。目前專案完整做到 CI 與可重現的 kind 部署腳本，但還沒有公開環境的自動 CD；我會如實說明，不把可部署說成已自動上線。

### 19. 如果 Ollama 掛掉會怎樣？

精確食物與代換仍能用結構化資料回答；一般文件問題可以降級成 retrieval-only，顯示最相關原文與頁碼。這是把生成模型視為可降級能力，而不是讓整個服務一起失效。

### 20. 你會如何監控？

第一階段看 API request count、p95 latency、error rate、RAG retrieval latency、Ollama latency、Job success rate 與 PVC 使用量。AI 品質則另外追「有來源回答率、找不到答案比例、人工修正率」，不能只看 CPU 和 HTTP 200。

## AI 賦能與情境題

### 21. 這和公司內部 AI 賦能有什麼關係？

營養只是應用場景，方法可以搬到內部文件與流程：先把可信資料接進來，讓 AI 負責理解與整理；精確規則由既有系統執行；高風險動作保留審核；最後用工作流與監控把它變成可持續使用的服務。

### 22. 如果要做韌體規格比對，你會怎麼套用？

我會先界定資料來源和可接受的錯誤。規格文件走 RAG；版本、參數與相容性規則走結構化資料；Agent 可以找文件、產生差異摘要，但不能直接修改或發布，必須經 reviewer 確認。所有引用與操作都留下紀錄。

### 23. Agent 和一般 workflow 有什麼不同？

workflow 的路徑大多事先定義；Agent 會根據目前狀態選擇下一個工具。我的做法會先用 workflow 處理可預測流程，只在分支很多、需要判斷時加入 Agent，而且限制工具權限、步數與人工審核點。

### 24. 如果再多一週，你最先做什麼？

先做一組固定的 RAG 評估資料集，包含正確答案、預期頁碼與容易混淆的欄位。這能量化每次修改對檢索與回答品質的影響，比先加新功能更重要。

### 25. 你在專案中學到最重要的事？

AI 問題不一定靠換更大的模型解決。香蕉欄位錯誤最後不是靠改 prompt，而是重新劃分責任：資料保存真值、程式處理計算、模型只做適合它的語言工作。

