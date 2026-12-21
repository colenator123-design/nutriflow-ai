from __future__ import annotations

from datetime import date

from pydantic import BaseModel, Field, field_validator


class KnowledgeQuery(BaseModel):
    question: str = Field(min_length=2, max_length=500)
    top_k: int = Field(default=4, ge=1, le=8)
    use_llm: bool = True
    conversation_id: str | None = Field(default=None, min_length=1, max_length=100)


class Citation(BaseModel):
    source_name: str
    page_number: int
    excerpt: str
    score: float


class KnowledgeAnswer(BaseModel):
    answer: str
    citations: list[Citation]
    mode: str


class ExchangeRequest(BaseModel):
    source_food: str
    source_amount: float = Field(gt=0)
    target_food: str


class ExchangeResult(BaseModel):
    source_food: str
    source_amount: float
    source_unit: str
    servings: float
    target_food: str
    target_amount: float
    target_unit: str
    category: str
    source_pages: list[int]
    explanation: str
    warning: str = ""


class ParsedMealItem(BaseModel):
    food_id: int
    food_name: str
    amount: float
    unit: str
    servings: float
    confidence: float
    source_page: int
    warning: str = ""


class MealParseRequest(BaseModel):
    text: str = Field(min_length=2, max_length=1000)


class MealParseResult(BaseModel):
    raw_text: str
    items: list[ParsedMealItem]
    unmatched_text: str
    requires_confirmation: bool = True


class MealItemInput(BaseModel):
    food_name: str
    amount: float = Field(gt=0)


class MealCreate(BaseModel):
    eaten_at: date
    meal_name: str = Field(min_length=1, max_length=50)
    raw_text: str = ""
    items: list[MealItemInput] = Field(min_length=1)


class DailyTargetsUpdate(BaseModel):
    targets: dict[str, float]

    @field_validator("targets")
    @classmethod
    def validate_targets(cls, value: dict[str, float]) -> dict[str, float]:
        allowed = {
            "乳品類",
            "豆魚蛋肉類",
            "全榖雜糧類",
            "蔬菜類",
            "水果類",
            "油脂與堅果類",
        }
        unknown = set(value) - allowed
        if unknown:
            raise ValueError(f"不支援的食物類別：{', '.join(sorted(unknown))}")
        if any(amount < 0 or amount > 30 for amount in value.values()):
            raise ValueError("每日份數必須介於 0 到 30")
        return value


class NutrientTargetsUpdate(BaseModel):
    targets: dict[str, float]

    @field_validator("targets")
    @classmethod
    def validate_targets(cls, value: dict[str, float]) -> dict[str, float]:
        allowed = {"calories", "protein_g", "carbs_g", "fat_g"}
        unknown = set(value) - allowed
        if unknown:
            raise ValueError(f"不支援的營養素：{', '.join(sorted(unknown))}")
        limits = {
            "calories": 10000,
            "protein_g": 1000,
            "carbs_g": 1500,
            "fat_g": 500,
        }
        if any(amount < 0 or amount > limits[nutrient] for nutrient, amount in value.items()):
            raise ValueError("營養目標超出可接受範圍")
        return value


class FavoriteUpdate(BaseModel):
    is_favorite: bool

