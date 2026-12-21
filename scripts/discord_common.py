NUTRIENT_LABELS = {
    "calories": ("熱量", "kcal"),
    "protein_g": ("蛋白質", "g"),
    "carbs_g": ("碳水化合物", "g"),
    "fat_g": ("脂肪", "g"),
}


def format_daily_summary(summary: dict) -> str:
    lines = [f"NutriFlow 飲食摘要｜{summary['date']}"]
    if not summary["items"]:
        lines.append("今天尚未建立飲食紀錄。")
    for nutrient, (label, unit) in NUTRIENT_LABELS.items():
        consumed = summary["estimated_totals"].get(nutrient, 0)
        remaining = summary["remaining_nutrients"].get(nutrient)
        if remaining is None:
            suffix = "，尚未設定目標"
        elif remaining >= 0:
            suffix = f"，剩餘 {remaining:g} {unit}"
        else:
            suffix = f"，已超過 {abs(remaining):g} {unit}"
        lines.append(f"• {label}：已食用 {consumed:g} {unit}{suffix}")
    lines.append("\n數值依食物代換表估算，不取代醫師或營養師建議。")
    return "\n".join(lines)

