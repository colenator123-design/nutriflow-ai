from __future__ import annotations

from scripts import trigger_daily_summary


def test_discord_bot_is_preferred_and_mentions_are_disabled(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setenv("DISCORD_BOT_TOKEN", "test-token")
    monkeypatch.setenv("DISCORD_CHANNEL_ID", "123")
    monkeypatch.setenv("N8N_WEBHOOK_URL", "https://n8n.example/hook")
    calls = []
    monkeypatch.setattr(
        trigger_daily_summary,
        "post_json",
        lambda url, payload, headers=None: calls.append((url, payload, headers)),
    )
    summary = {
        "date": "2026-12-21",
        "items": [],
        "estimated_totals": {},
        "remaining_nutrients": {},
    }

    destination = trigger_daily_summary.deliver_summary(summary, "2026-12-21")

    assert destination == "Discord bot"
    assert len(calls) == 1
    assert calls[0][0].endswith("/channels/123/messages")
    assert calls[0][1]["allowed_mentions"] == {"parse": []}
