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
let allFoods = [];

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
    await loadFoodSuggestions(data.category, data.source_food);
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
    await loadFoodCatalog();
    await loadFoodSuggestions();
  } catch (error) { target.textContent = error.message; }
});

async function loadNutrientTargets() {
  const data = await request("/api/settings/nutrient-targets");
  Object.entries(data.targets).forEach(([nutrient, amount]) => {
    const input = document.querySelector(`#nutrient-targets-form [name="${nutrient}"]`);
    if (input) input.value = amount;
  });
}

document.querySelector("#nutrient-targets-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const targets = {};
  new FormData(event.currentTarget).forEach((value, key) => {
    if (value !== "") targets[key] = Number(value);
  });
  const status = document.querySelector("#nutrient-target-status");
  try {
    await request("/api/settings/nutrient-targets", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ targets }),
    });
    status.textContent = "每日營養目標已保存，摘要會從已食用量自動扣除。";
    await loadDailySummary();
  } catch (error) { status.textContent = error.message; }
});

async function loadFoodCatalog() {
  allFoods = await request("/api/foods");
  const options = document.querySelector("#food-options");
  options.replaceChildren();
  allFoods.forEach((food) => {
    const option = document.createElement("option");
    option.value = food.name;
    option.label = `${food.category}${food.is_favorite ? "｜★ 常吃" : ""}`;
    options.appendChild(option);
  });
}

function findFoodByInput(value) {
  const normalized = value.trim().toLowerCase();
  return allFoods.find((food) =>
    food.name.toLowerCase() === normalized ||
    food.aliases.some((alias) => alias.toLowerCase() === normalized)
  );
}

async function updateFavorite(food, isFavorite) {
  await request(`/api/foods/${food.id}/favorite`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ is_favorite: isFavorite }),
  });
  await loadFoodCatalog();
  await loadFoodSuggestions();
}

async function loadFoodSuggestions(category = "", exclude = "") {
  const target = document.querySelector("#food-suggestions");
  const params = new URLSearchParams({ limit: "10" });
  if (category) params.set("category", category);
  if (exclude) params.set("exclude", exclude);
  const foods = await request(`/api/foods/recommendations?${params.toString()}`);
  target.replaceChildren();
  if (!foods.length) {
    appendTextElement(target, "div", "目前沒有符合條件的食物。", "muted");
    return;
  }
  foods.forEach((food) => {
    const row = appendTextElement(target, "div", "", "suggestion-row");
    const choose = appendTextElement(
      row,
      "button",
      `${food.name}｜${food.serving_amount}${food.serving_unit}／份`,
      "food-choice"
    );
    choose.type = "button";
    choose.addEventListener("click", () => {
      document.querySelector("#target-food").value = food.name;
    });
    appendTextElement(
      row,
      "span",
      food.use_count ? `記錄過 ${food.use_count} 次` : food.category,
      "usage-count"
    );
    const star = appendTextElement(
      row,
      "button",
      food.is_favorite ? "★ 已收藏" : "☆ 收藏",
      food.is_favorite ? "favorite active" : "favorite"
    );
    star.type = "button";
    star.addEventListener("click", () => updateFavorite(food, !food.is_favorite));
  });
}

document.querySelector("#favorite-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const input = document.querySelector("#favorite-food");
  const food = findFoodByInput(input.value);
  if (!food) {
    document.querySelector("#food-suggestions").textContent = "找不到這個食物，請從清單選擇。";
    return;
  }
  await updateFavorite(food, true);
  input.value = "";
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
    const nutrientLabels = {
      calories: ["熱量", "kcal"],
      protein_g: ["蛋白質", "g"],
      carbs_g: ["碳水化合物", "g"],
      fat_g: ["脂肪", "g"],
    };
    const nutrientGrid = appendTextElement(target, "div", "", "nutrient-summary-grid");
    Object.entries(nutrientLabels).forEach(([nutrient, [label, unit]]) => {
      const consumed = data.estimated_totals[nutrient] || 0;
      const goal = data.nutrient_targets[nutrient];
      const remaining = data.remaining_nutrients[nutrient];
      const card = appendTextElement(nutrientGrid, "div", "", "nutrient-card");
      appendTextElement(card, "strong", label);
      appendTextElement(card, "div", `已食用 ${consumed} ${unit}`, "nutrient-consumed");
      if (goal === undefined) {
        appendTextElement(card, "small", "尚未設定目標", "muted");
      } else {
        const remainingText = remaining >= 0
          ? `剩餘 ${remaining} ${unit}`
          : `已超過 ${Math.abs(remaining)} ${unit}`;
        appendTextElement(card, "div", `目標 ${goal} ${unit}｜${remainingText}`, remaining < 0 ? "over-target" : "remaining");
        const progress = document.createElement("progress");
        progress.max = goal || 1;
        progress.value = Math.min(consumed, progress.max);
        card.appendChild(progress);
      }
    });
    appendTextElement(target, "small", data.notice);
  } catch (error) { target.textContent = error.message; }
}

document.querySelector("#summary-date").value = localDateString();
document.querySelector("#summary-date").addEventListener("change", loadDailySummary);
loadNutrientTargets().catch(() => {});
loadFoodCatalog().then(() => loadFoodSuggestions()).catch(() => {});
loadDailySummary();

