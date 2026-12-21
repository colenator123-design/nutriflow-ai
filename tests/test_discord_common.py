from scripts.discord_common import format_daily_summary


def test_format_daily_summary_for_discord() -> None:
    summary = {
        "date": "2026-12-21",
        "items": [{"name": "白飯"}],
        "estimated_totals": {
            "calories": 1650,
            "protein_g": 92,
            "carbs_g": 210,
            "fat_g": 68,
        },
        "remaining_nutrients": {
            "calories": 350,
            "protein_g": 28,
            "carbs_g": 40,
            "fat_g": -8,
        },
    }
    message = format_daily_summary(summary)
    assert "剩餘 350 kcal" in message
    assert "已超過 8 g" in message
    assert "不取代醫師或營養師建議" in message
