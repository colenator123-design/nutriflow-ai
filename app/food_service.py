from __future__ import annotations

import json
import math
import re
from collections import defaultdict
from datetime import date

from fastapi import HTTPException

from app.db import connect
from app.schemas import (
    ExchangeRequest,
    ExchangeResult,
    MealCreate,
    MealParseResult,
    ParsedMealItem,
)


def _serialize_food(row: object) -> dict:
    food = dict(row)  # type: ignore[arg-type]
    food["aliases"] = json.loads(food["aliases"])
    if "is_favorite" in food:
        food["is_favorite"] = bool(food["is_favorite"])
    return food


def list_foods(query: str = "") -> list[dict]:
    with connect() as connection:
        rows = connection.execute(
            """
            SELECT f.*, COALESCE(fp.is_favorite, 0) AS is_favorite,
                   COALESCE(fp.use_count, 0) AS use_count,
                   fp.last_used_at
            FROM foods f
            LEFT JOIN food_preferences fp ON fp.food_id = f.id
            ORDER BY is_favorite DESC, use_count DESC, f.category, f.name
            """
        ).fetchall()
    foods = [_serialize_food(row) for row in rows]
    normalized = query.strip().lower()
    if not normalized:
        return foods
    return [
        food
        for food in foods
        if normalized in food["name"].lower()
        or any(normalized in alias.lower() for alias in food["aliases"])
        or normalized in food["category"].lower()
    ]


def set_food_favorite(food_id: int, is_favorite: bool) -> dict:
    with connect() as connection:
        food = connection.execute("SELECT id FROM foods WHERE id = ?", (food_id,)).fetchone()
        if food is None:
            raise HTTPException(status_code=404, detail="找不到這個食物")
        connection.execute(
            """
            INSERT INTO food_preferences (food_id, is_favorite)
            VALUES (?, ?)
            ON CONFLICT(food_id) DO UPDATE SET is_favorite=excluded.is_favorite
            """,
            (food_id, int(is_favorite)),
        )
    return next(food for food in list_foods() if food["id"] == food_id)


def recommend_foods(
    category: str = "", exclude: str = "", limit: int = 8
) -> list[dict]:
    foods = list_foods()
    if category:
        base = _base_category(category)
        foods = [food for food in foods if _base_category(food["category"]) == base]
    if exclude:
        excluded = exclude.strip().lower()
        foods = [food for food in foods if food["name"].lower() != excluded]
    return foods[:limit]


def smart_recommendations(day: date, limit: int = 5) -> list[dict]:
    summary = daily_summary(day)
    remaining = summary["remaining_nutrients"]
    foods = list_foods()
    weights = {"protein_g": 2.0, "carbs_g": 1.0, "fat_g": 0.8, "calories": 0.5}
    labels = {
        "protein_g": "蛋白質",
        "carbs_g": "碳水",
        "fat_g": "脂肪",
        "calories": "熱量",
    }
    ranked = []
    for food in foods:
        preference_score = (1.5 if food["is_favorite"] else 0.0) + min(
            math.log1p(food["use_count"]) * 0.35, 1.2
        )
        nutrition_score = 0.0
        contributions: list[tuple[float, str]] = []
        for nutrient, weight in weights.items():
            deficit = remaining.get(nutrient)
            amount = float(food[nutrient])
            if deficit is None or deficit <= 0 or amount <= 0:
                continue
            fit = min(amount / deficit, 1.0)
            contribution = fit * weight
            nutrition_score += contribution
            contributions.append((contribution, labels[nutrient]))

        # Avoid recommending one serving that substantially exceeds a remaining
        # target, while still allowing favorite/history signals to matter.
        penalty = 0.0
        for nutrient in ("calories", "fat_g", "carbs_g"):
            deficit = remaining.get(nutrient)
            if deficit is not None and deficit >= 0 and food[nutrient] > deficit:
                penalty += min((food[nutrient] - deficit) / max(deficit, 1), 2.0) * 0.35

        score = preference_score + nutrition_score - penalty
        reason_parts = []
        if food["is_favorite"]:
            reason_parts.append("你的收藏")
        if food["use_count"]:
            reason_parts.append(f"記錄過 {food['use_count']} 次")
        if contributions:
            contributions.sort(reverse=True)
            reason_parts.append(f"可補充{contributions[0][1]}")
        if not reason_parts:
            reason_parts.append("同份量資料完整，可直接記錄")
        ranked.append(
            {
                **food,
                "recommendation_score": round(score, 3),
                "reason": "、".join(reason_parts),
            }
        )
    ranked.sort(
        key=lambda food: (
            -food["recommendation_score"],
            -int(food["is_favorite"]),
            -food["use_count"],
            food["name"],
        )
    )
    return ranked[:limit]


def resolve_food(name: str) -> dict:
    normalized = name.strip().lower()
    for food in list_foods():
        names = [food["name"], *food["aliases"]]
        if any(normalized == candidate.lower() for candidate in names):
            return food
    matches = list_foods(name)
    if len(matches) == 1:
        return matches[0]
    raise HTTPException(status_code=404, detail=f"找不到食物：{name}")


def calculate_exchange(request: ExchangeRequest) -> ExchangeResult:
    source = resolve_food(request.source_food)
    target = resolve_food(request.target_food)
    if _base_category(source["category"]) != _base_category(target["category"]):
        raise HTTPException(
            status_code=400,
            detail=(
                f"兩種食物不屬於同一代換類別：{source['category']}、"
                f"{target['category']}"
            ),
        )

    servings = request.source_amount / source["serving_amount"]
    target_amount = servings * target["serving_amount"]
    rounded_servings = round(servings, 2)
    rounded_target = round(target_amount, 1)
    return ExchangeResult(
        source_food=source["name"],
        source_amount=request.source_amount,
        source_unit=source["serving_unit"],
        servings=rounded_servings,
        target_food=target["name"],
        target_amount=rounded_target,
        target_unit=target["serving_unit"],
        category=source["category"],
        source_pages=sorted({source["source_page"], target["source_page"]}),
        explanation=(
            f"{request.source_amount:g}{source['serving_unit']}{source['name']}約為"
            f"{rounded_servings:g}份，可代換成約{rounded_target:g}"
            f"{target['serving_unit']}{target['name']}。"
        ),
        warning=(
            f"兩者脂肪分類不同：{source['category']}為每份約"
            f"{source['calories']:g}大卡，{target['category']}為每份約"
            f"{target['calories']:g}大卡；這是蛋白質份數代換，不代表熱量相同。"
            if source["category"] != target["category"]
            else ""
        ),
    )


NUMBER_WORDS = {
    "半": 0.5,
    "一": 1,
    "二": 2,
    "兩": 2,
    "三": 3,
    "四": 4,
    "五": 5,
}


def find_food_mention(text: str, candidate: str) -> int:
    """Find a food name while avoiding known lexical false positives."""

    start = 0
    while True:
        position = text.find(candidate, start)
        if position < 0:
            return -1
        # 「蛋」是雞蛋的別名，但「蛋白質」描述的是營養素，不是雞蛋。
        if candidate == "蛋" and text.startswith("蛋白質", position):
            start = position + len(candidate)
            continue
        return position


def _amount_before(text: str, start: int, food: dict) -> tuple[float, str, float]:
    prefix = text[max(0, start - 18) : start]
    numeric = re.search(
        r"(\d+(?:\.\d+)?)\s*(公克|克|g|毫升|ml|杯|片|根|顆|個)?\s*$",
        prefix,
        flags=re.IGNORECASE,
    )
    chinese = re.search(r"([半一二兩三四五])\s*(杯|片|根|顆|個)\s*$", prefix)
    if numeric:
        amount = float(numeric.group(1))
        unit = (numeric.group(2) or food["serving_unit"]).lower()
        confidence = 0.92
    elif chinese:
        amount = NUMBER_WORDS[chinese.group(1)]
        unit = chinese.group(2)
        confidence = 0.88
    else:
        return food["serving_amount"], food["serving_unit"], 0.55

    if unit in {"克", "g"}:
        unit = "公克"
    elif unit == "ml":
        unit = "毫升"

    if unit == food["serving_unit"]:
        return amount, unit, confidence

    # Only convert household units when the source table gives an unambiguous
    # relationship. Never assume every slice/root/item has the same weight.
    explicit_conversions = {
        ("低脂奶", "杯"): 240.0,
        ("雞蛋", "顆"): 55.0,
    }
    conversion = explicit_conversions.get((food["name"], unit))
    if conversion is None:
        return food["serving_amount"], food["serving_unit"], 0.35
    return amount * conversion, food["serving_unit"], confidence - 0.05


def parse_meal(text: str) -> MealParseResult:
    candidates: list[tuple[int, int, dict, str]] = []
    for food in list_foods():
        for candidate in sorted(
            [food["name"], *food["aliases"]], key=len, reverse=True
        ):
            start = find_food_mention(text, candidate)
            if start >= 0:
                candidates.append((start, start + len(candidate), food, candidate))
                break

    # Prefer longer, non-overlapping matches (e.g. 雞蛋 instead of 蛋).
    candidates.sort(key=lambda item: (item[0], -(item[1] - item[0])))
    selected: list[tuple[int, int, dict, str]] = []
    for candidate in candidates:
        if not any(candidate[0] < end and candidate[1] > start for start, end, *_ in selected):
            selected.append(candidate)

    items: list[ParsedMealItem] = []
    for start, _, food, _ in selected:
        amount, unit, confidence = _amount_before(text, start, food)
        servings = amount / food["serving_amount"]
        items.append(
            ParsedMealItem(
                food_id=food["id"],
                food_name=food["name"],
                amount=round(amount, 1),
                unit=unit,
                servings=round(servings, 2),
                confidence=round(confidence, 2),
                source_page=food["source_page"],
                warning=(
                    "單位無法可靠換算，暫以一份估計，請手動確認。"
                    if confidence < 0.5
                    else ""
                ),
            )
        )

    return MealParseResult(
        raw_text=text,
        items=items,
        unmatched_text="" if items else text,
        requires_confirmation=True,
    )


def create_meal(payload: MealCreate) -> dict:
    resolved = [(resolve_food(item.food_name), item) for item in payload.items]
    with connect() as connection:
        cursor = connection.execute(
            "INSERT INTO meal_entries (eaten_at, meal_name, raw_text) VALUES (?, ?, ?)",
            (payload.eaten_at.isoformat(), payload.meal_name, payload.raw_text),
        )
        meal_id = cursor.lastrowid
        result_items = []
        for food, item in resolved:
            servings = item.amount / food["serving_amount"]
            connection.execute(
                """
                INSERT INTO meal_items
                    (meal_entry_id, food_id, amount, unit, servings)
                VALUES (?, ?, ?, ?, ?)
                """,
                (meal_id, food["id"], item.amount, food["serving_unit"], servings),
            )
            connection.execute(
                """
                INSERT INTO food_preferences (food_id, use_count, last_used_at)
                VALUES (?, 1, CURRENT_TIMESTAMP)
                ON CONFLICT(food_id) DO UPDATE SET
                    use_count=food_preferences.use_count + 1,
                    last_used_at=CURRENT_TIMESTAMP
                """,
                (food["id"],),
            )
            result_items.append(
                {
                    "food_name": food["name"],
                    "amount": item.amount,
                    "unit": food["serving_unit"],
                    "servings": round(servings, 2),
                }
            )
    return {**payload.model_dump(mode="json"), "id": meal_id, "items": result_items}


def delete_meal(meal_id: int) -> None:
    with connect() as connection:
        affected_foods = connection.execute(
            "SELECT DISTINCT food_id FROM meal_items WHERE meal_entry_id = ?",
            (meal_id,),
        ).fetchall()
        cursor = connection.execute("DELETE FROM meal_entries WHERE id = ?", (meal_id,))
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="找不到這筆飲食紀錄")
        for row in affected_foods:
            connection.execute(
                """
                UPDATE food_preferences
                SET use_count = (
                        SELECT COUNT(*)
                        FROM meal_items
                        WHERE food_id = ?
                    ),
                    last_used_at = (
                        SELECT MAX(me.created_at)
                        FROM meal_items mi
                        JOIN meal_entries me ON me.id = mi.meal_entry_id
                        WHERE mi.food_id = ?
                    )
                WHERE food_id = ?
                """,
                (row["food_id"], row["food_id"], row["food_id"]),
            )


def _base_category(category: str) -> str:
    return re.sub(r"（.*$", "", category)


def get_daily_targets() -> dict[str, float]:
    with connect() as connection:
        rows = connection.execute(
            "SELECT category, servings FROM daily_targets ORDER BY category"
        ).fetchall()
    return {row["category"]: row["servings"] for row in rows}


def set_daily_targets(targets: dict[str, float]) -> dict[str, float]:
    with connect() as connection:
        for category, servings in targets.items():
            connection.execute(
                """
                INSERT INTO daily_targets (category, servings) VALUES (?, ?)
                ON CONFLICT(category) DO UPDATE SET servings=excluded.servings
                """,
                (category, servings),
            )
    return get_daily_targets()


def get_nutrient_targets() -> dict[str, float]:
    with connect() as connection:
        rows = connection.execute(
            "SELECT nutrient, amount FROM daily_nutrient_targets ORDER BY nutrient"
        ).fetchall()
    return {row["nutrient"]: row["amount"] for row in rows}


def set_nutrient_targets(targets: dict[str, float]) -> dict[str, float]:
    with connect() as connection:
        for nutrient, amount in targets.items():
            connection.execute(
                """
                INSERT INTO daily_nutrient_targets (nutrient, amount) VALUES (?, ?)
                ON CONFLICT(nutrient) DO UPDATE SET amount=excluded.amount
                """,
                (nutrient, amount),
            )
    return get_nutrient_targets()


def daily_summary(day: date) -> dict:
    with connect() as connection:
        rows = connection.execute(
            """
            SELECT me.id AS meal_entry_id, f.category, f.name, mi.amount,
                   mi.unit, mi.servings,
                   f.protein_g, f.fat_g, f.carbs_g, f.calories,
                   me.meal_name
            FROM meal_entries me
            JOIN meal_items mi ON mi.meal_entry_id = me.id
            JOIN foods f ON f.id = mi.food_id
            WHERE me.eaten_at = ?
            ORDER BY me.id, mi.id
            """,
            (day.isoformat(),),
        ).fetchall()

    totals = defaultdict(float)
    categories = defaultdict(float)
    items = []
    for row in rows:
        item = dict(row)
        servings = item["servings"]
        categories[_base_category(item["category"])] += servings
        for key in ("protein_g", "fat_g", "carbs_g", "calories"):
            totals[key] += item[key] * servings
        items.append(item)
    category_targets = get_daily_targets()
    remaining_servings = {
        category: round(max(0.0, target - categories.get(category, 0.0)), 2)
        for category, target in category_targets.items()
    }
    nutrient_targets = get_nutrient_targets()
    estimated_totals = {key: round(value, 1) for key, value in totals.items()}
    remaining_nutrients = {
        nutrient: round(target - totals.get(nutrient, 0.0), 1)
        for nutrient, target in nutrient_targets.items()
    }
    return {
        "date": day.isoformat(),
        "items": items,
        "category_servings": {key: round(value, 2) for key, value in categories.items()},
        "targets": category_targets,
        "remaining_servings": remaining_servings,
        "nutrient_targets": nutrient_targets,
        "remaining_nutrients": remaining_nutrients,
        "estimated_totals": estimated_totals,
        "notice": "數值依食物代換表估算，不能取代醫師或營養師建議。",
    }

