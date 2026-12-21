from __future__ import annotations

import json
import os
import urllib.request
from datetime import date

from scripts.discord_common import format_daily_summary

base_url = os.getenv("NUTRIFLOW_API_URL", "http://nutriflow-api:8000").rstrip("/")
report_date = date.today().isoformat()
url = f"{base_url}/api/meals/daily?day={report_date}"
api_request = urllib.request.Request(url)
api_key = os.getenv("NUTRIFLOW_API_KEY", "")
if api_key:
    api_request.add_header("X-API-Key", api_key)
with urllib.request.urlopen(api_request, timeout=30) as response:
    summary = json.load(response)

message = format_daily_summary(summary)


def post_json(target_url: str, payload: dict, extra_headers: dict | None = None) -> None:
    headers = {"Content-Type": "application/json", **(extra_headers or {})}
    request = urllib.request.Request(
        target_url,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        if response.status >= 300:
            raise RuntimeError(f"notification returned HTTP {response.status}")


n8n_webhook = os.getenv("N8N_WEBHOOK_URL", "")
discord_webhook = os.getenv("DISCORD_WEBHOOK_URL", "")
discord_bot_token = os.getenv("DISCORD_BOT_TOKEN", "")
discord_channel_id = os.getenv("DISCORD_CHANNEL_ID", "")
if discord_bot_token and discord_channel_id:
    post_json(
        f"https://discord.com/api/v10/channels/{discord_channel_id}/messages",
        {"content": message, "allowed_mentions": {"parse": []}},
        {
            "Authorization": f"Bot {discord_bot_token}",
            "User-Agent": (
                "DiscordBot (https://github.com/"
                "colenator123-design/nutriflow-ai, 1.0)"
            ),
        },
    )
    print("Daily summary delivered by Discord bot")
elif n8n_webhook:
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

