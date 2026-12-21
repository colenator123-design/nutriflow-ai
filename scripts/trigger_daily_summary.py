from __future__ import annotations

import json
import os
import urllib.request

from app.time_utils import local_today
from scripts.discord_common import format_daily_summary

REQUEST_TIMEOUT_SECONDS = 30


def fetch_summary(base_url: str, report_date: str, api_key: str = "") -> dict:
    url = f"{base_url.rstrip('/')}/api/meals/daily?day={report_date}"
    request = urllib.request.Request(url)
    if api_key:
        request.add_header("X-API-Key", api_key)
    with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
        return json.load(response)


def post_json(target_url: str, payload: dict, extra_headers: dict | None = None) -> None:
    headers = {"Content-Type": "application/json", **(extra_headers or {})}
    request = urllib.request.Request(
        target_url,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
        if response.status >= 300:
            raise RuntimeError(f"notification returned HTTP {response.status}")


def deliver_summary(summary: dict, report_date: str) -> str:
    message = format_daily_summary(summary)
    discord_bot_token = os.getenv("DISCORD_BOT_TOKEN", "")
    discord_channel_id = os.getenv("DISCORD_CHANNEL_ID", "")
    n8n_webhook = os.getenv("N8N_WEBHOOK_URL", "")
    discord_webhook = os.getenv("DISCORD_WEBHOOK_URL", "")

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
        return "Discord bot"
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
        return "n8n"
    if discord_webhook:
        post_json(
            discord_webhook,
            {"content": message, "allowed_mentions": {"parse": []}},
        )
        return "Discord webhook"

    print(message)
    return "stdout"


def main() -> None:
    report_date = local_today().isoformat()
    summary = fetch_summary(
        os.getenv("NUTRIFLOW_API_URL", "http://nutriflow-api:8000"),
        report_date,
        os.getenv("NUTRIFLOW_API_KEY", ""),
    )
    destination = deliver_summary(summary, report_date)
    print(f"Daily summary delivered to {destination}")


if __name__ == "__main__":
    main()

