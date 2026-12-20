from __future__ import annotations

import json
import os
import urllib.request
from datetime import date

base_url = os.getenv("NUTRIFLOW_API_URL", "http://nutriflow-api:8000").rstrip("/")
report_date = date.today().isoformat()
url = f"{base_url}/api/meals/daily?day={report_date}"
api_request = urllib.request.Request(url)
api_key = os.getenv("NUTRIFLOW_API_KEY", "")
if api_key:
    api_request.add_header("X-API-Key", api_key)
with urllib.request.urlopen(api_request, timeout=30) as response:
    summary = json.load(response)

lines = [f"NutriFlow 飲食摘要｜{report_date}"]
if not summary["items"]:
    lines.append("今天尚未建立飲食紀錄。")
for category, consumed in summary["category_servings"].items():
    remaining = summary["remaining_servings"].get(category)
    suffix = "" if remaining is None else f"，剩餘 {remaining:g} 份"
    lines.append(f"• {category}：已記錄 {consumed:g} 份{suffix}")
message = "\n".join(lines)


def post_json(target_url: str, payload: dict) -> None:
    request = urllib.request.Request(
        target_url,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        if response.status >= 300:
            raise RuntimeError(f"notification returned HTTP {response.status}")


n8n_webhook = os.getenv("N8N_WEBHOOK_URL", "")
discord_webhook = os.getenv("DISCORD_WEBHOOK_URL", "")
if n8n_webhook:
    post_json(
        n8n_webhook,
        {
            "event": "nutriflow.daily_summary.ready",
            "idempotency_key": f"daily-summary:{report_date}",
            "message": message,
            "summary": summary,
        },
    )
    print("Daily summary delivered to n8n")
elif discord_webhook:
    post_json(discord_webhook, {"content": message})
    print("Daily summary delivered to Discord")
else:
    print(message)

