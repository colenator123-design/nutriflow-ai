async function request(url, options = {}) {
  const headers = new Headers(options.headers || {});
  const apiKey = sessionStorage.getItem("nutriflowApiKey");
  if (apiKey) headers.set("X-API-Key", apiKey);
  options.headers = headers;
  const response = await fetch(url, options);
  if (response.status === 204) return null;
  const data = await response.json();
  if (!response.ok) throw new Error(data.detail || "請求失敗");
  return data;
}

function localDateString(date = new Date()) {
  const offset = date.getTimezoneOffset() * 60000;
  return new Date(date.getTime() - offset).toISOString().slice(0, 10);
}

function appendTextElement(parent, tag, text, className = "") {
  const element = document.createElement(tag);
  element.textContent = text;
  if (className) element.className = className;
  parent.appendChild(element);
  return element;
}

let parsedMealItems = [];

document.querySelector("#api-key").value = sessionStorage.getItem("nutriflowApiKey") || "";
document.querySelector("#save-api-key").addEventListener("click", () => {
  const value = document.querySelector("#api-key").value.trim();
  if (value) sessionStorage.setItem("nutriflowApiKey", value);
  else sessionStorage.removeItem("nutriflowApiKey");
  document.querySelector("#save-api-key").textContent = "已套用";
});

document.querySelector("#upload-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const result = document.querySelector("#upload-result");
  const formData = new FormData();
  formData.append("file", document.querySelector("#pdf-file").files[0]);
  result.textContent = "正在解析 PDF…";
  try {
    const data = await request("/api/documents/upload", { method: "POST", body: formData });
    result.textContent = `完成：${data.source_name}，${data.pages} 頁，建立 ${data.chunks} 個檢索片段。`;
  } catch (error) { result.textContent = error.message; }
});

document.querySelector("#query-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const target = document.querySelector("#answer");
  target.textContent = "正在查詢…";
  try {
    const data = await request("/api/knowledge/query", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question: document.querySelector("#question").value, top_k: 4, use_llm: true }),
    });
    target.replaceChildren();
    appendTextElement(target, "strong", data.answer);
    data.citations.forEach((item) => {
      const citation = appendTextElement(target, "div", "", "citation");
      appendTextElement(citation, "strong", `${item.source_name} 第 ${item.page_number} 頁`);
      appendTextElement(citation, "div", item.excerpt);
    });
  } catch (error) { target.textContent = error.message; }
});

document.querySelector("#exchange-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const target = document.querySelector("#exchange-result");
  try {
    const data = await request("/api/exchanges/calculate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        source_food: document.querySelector("#source-food").value,
        source_amount: Number(document.querySelector("#source-amount").value),
        target_food: document.querySelector("#target-food").value,
      }),
    });
    target.textContent = `${data.explanation}${data.warning ? `\n⚠ ${data.warning}` : ""}\n來源：《食物代換表》第 ${data.source_pages.join("、")} 頁`;
  } catch (error) { target.textContent = error.message; }
});

document.querySelector("#parse-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const target = document.querySelector("#parse-result");
  try {
    const data = await request("/api/meals/parse", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: document.querySelector("#meal-text").value }),
    });
    parsedMealItems = data.items;
    target.textContent = data.items.length
      ? data.items.map((item) => `${item.food_name}：${item.amount}${item.unit} ≈ ${item.servings} 份（信心 ${item.confidence}）${item.warning ? `\n⚠ ${item.warning}` : ""}`).join("\n") + "\n\n請確認後再儲存。"
      : "目前無法辨識其中的食物，請改用食物代換表中的名稱。";
    document.querySelector("#meal-confirm").classList.toggle("hidden", !data.items.length);
  } catch (error) { target.textContent = error.message; }
});

document.querySelector("#save-meal").addEventListener("click", async () => {
  const target = document.querySelector("#parse-result");
  try {
    await request("/api/meals", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        eaten_at: document.querySelector("#summary-date").value,
        meal_name: document.querySelector("#meal-name").value,
        raw_text: document.querySelector("#meal-text").value,
        items: parsedMealItems.map((item) => ({ food_name: item.food_name, amount: item.amount })),
      }),
    });
    target.textContent = "已保存飲食紀錄。";
    parsedMealItems = [];
    document.querySelector("#meal-confirm").classList.add("hidden");
    await loadDailySummary();
  } catch (error) { target.textContent = error.message; }
});

async function loadTargets() {
  const data = await request("/api/settings/daily-targets");
  Object.entries(data.targets).forEach(([category, amount]) => {
    const input = document.querySelector(`#targets-form [name="${category}"]`);
    if (input) input.value = amount;
  });
}

document.querySelector("#targets-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const targets = {};
  new FormData(event.currentTarget).forEach((value, key) => {
    if (value !== "") targets[key] = Number(value);
  });
  await request("/api/settings/daily-targets", {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ targets }),
  });
  await loadDailySummary();
});

async function loadDailySummary() {
  const target = document.querySelector("#daily-summary");
  try {
    const date = document.querySelector("#summary-date").value;
    const data = await request(`/api/meals/daily?day=${date}`);
    target.replaceChildren();
    if (!data.items.length) appendTextElement(target, "div", "這一天還沒有飲食紀錄。", "muted");
    const meals = new Map();
    data.items.forEach((item) => {
      if (!meals.has(item.meal_entry_id)) meals.set(item.meal_entry_id, []);
      meals.get(item.meal_entry_id).push(item);
    });
    meals.forEach((items, mealId) => {
      const row = appendTextElement(target, "div", "", "summary-row");
      const description = items
        .map((item) => `${item.name} ${item.amount}${item.unit}（${item.servings}份）`)
        .join("、");
      appendTextElement(row, "span", `${items[0].meal_name}｜${description}`);
      const button = appendTextElement(row, "button", "刪除整餐", "danger");
      button.type = "button";
      button.addEventListener("click", async () => {
        await request(`/api/meals/${mealId}`, { method: "DELETE" });
        await loadDailySummary();
      });
    });
    const categories = new Set([
      ...Object.keys(data.category_servings),
      ...Object.keys(data.targets),
    ]);
    categories.forEach((category) => {
      const consumed = data.category_servings[category] || 0;
      const remaining = data.remaining_servings[category];
      appendTextElement(
        target,
        "div",
        `${category}：已記錄 ${consumed} 份${remaining === undefined ? "" : `，剩餘 ${remaining} 份`}`,
        "summary-row"
      );
    });
    appendTextElement(target, "small", data.notice);
  } catch (error) { target.textContent = error.message; }
}

document.querySelector("#summary-date").value = localDateString();
document.querySelector("#summary-date").addEventListener("change", loadDailySummary);
loadTargets().catch(() => {});
loadDailySummary();

