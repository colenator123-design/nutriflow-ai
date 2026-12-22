from __future__ import annotations

import http.client
import io
from dataclasses import replace
from pathlib import Path

from fastapi.testclient import TestClient
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from app import document_service
from app.config import settings
from app.db import connect
from app.main import app


def test_health_and_seed_foods() -> None:
    with TestClient(app) as client:
        assert client.get("/health").json()["status"] == "ok"
        foods = client.get("/api/foods").json()
        assert any(food["name"] == "白飯" for food in foods)


def test_exchange_rice_for_sweet_potato() -> None:
    with TestClient(app) as client:
        response = client.post(
            "/api/exchanges/calculate",
            json={
                "source_food": "白飯",
                "source_amount": 80,
                "target_food": "地瓜",
            },
        )
    assert response.status_code == 200
    result = response.json()
    assert result["servings"] == 2
    assert result["target_amount"] == 110


def test_exchange_rejects_different_categories() -> None:
    with TestClient(app) as client:
        response = client.post(
            "/api/exchanges/calculate",
            json={
                "source_food": "白飯",
                "source_amount": 40,
                "target_food": "雞胸肉",
            },
        )
    assert response.status_code == 400


def test_protein_exchange_warns_when_fat_category_differs() -> None:
    with TestClient(app) as client:
        response = client.post(
            "/api/exchanges/calculate",
            json={
                "source_food": "雞胸肉",
                "source_amount": 60,
                "target_food": "傳統豆腐",
            },
        )
    assert response.status_code == 200
    result = response.json()
    assert result["target_amount"] == 160
    assert "不代表熱量相同" in result["warning"]


def test_parse_natural_language_meal() -> None:
    with TestClient(app) as client:
        response = client.post(
            "/api/meals/parse",
            json={"text": "早餐吃80克白飯和60克雞胸肉"},
        )
        oats_response = client.post(
            "/api/meals/parse",
            json={"text": "早餐吃40克燕麥"},
        )
    items = {item["food_name"]: item for item in response.json()["items"]}
    assert items["白飯"]["servings"] == 2
    assert items["雞胸肉"]["servings"] == 2
    oats = oats_response.json()["items"][0]
    assert oats["food_name"] == "麥片"
    assert oats["servings"] == 2


def test_rag_returns_page_citation() -> None:
    with TestClient(app) as client:
        with connect() as connection:
            connection.execute(
                """
                INSERT OR REPLACE INTO document_chunks
                    (source_name, page_number, chunk_index, content)
                VALUES (?, ?, ?, ?)
                """,
                (
                    "食物代換表.pdf",
                    10,
                    0,
                    "香蕉每份可食量70公克，含碳水化合物15公克，熱量60大卡。",
                ),
            )
        response = client.post(
            "/api/knowledge/query",
            json={"question": "香蕉一份多少公克？", "use_llm": False},
        )
    assert response.status_code == 200
    result = response.json()
    assert result["mode"] == "structured-rag"
    assert result["citations"][0]["page_number"] == 10
    assert "70公克" in result["answer"]
    assert "60大卡" in result["answer"]


def test_rag_follow_up_remembers_previous_answer(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    calls = []

    def fake_answer(
        question,
        citations,
        previous_question="",
        previous_answer="",
    ):  # type: ignore[no-untyped-def]
        calls.append((question, previous_question, previous_answer))
        return "可以考慮雞胸肉與鮪魚。" if previous_answer else "可以考慮雞蛋。"

    monkeypatch.setattr(document_service, "_ollama_answer", fake_answer)
    with TestClient(app) as client:
        with connect() as connection:
            connection.execute(
                """
                INSERT OR REPLACE INTO document_chunks
                    (source_name, page_number, chunk_index, content)
                VALUES (?, ?, ?, ?)
                """,
                (
                    "蛋白質指南.pdf",
                    3,
                    0,
                    "低脂蛋白質來源包括雞蛋、雞胸肉、鮪魚、蝦仁與豆腐。",
                ),
            )

        first = client.post(
            "/api/knowledge/query",
            json={
                "question": "有哪些脂肪較低的蛋白質來源？",
                "conversation_id": "discord:test-user",
            },
        )
        second = client.post(
            "/api/knowledge/query",
            json={
                "question": "有沒有別的？",
                "conversation_id": "discord:test-user",
            },
        )

    assert first.status_code == 200
    assert first.json()["answer"] == "可以考慮雞蛋。"
    assert second.status_code == 200
    assert second.json()["answer"] == "可以考慮雞胸肉與鮪魚。"
    assert calls[1][1] == "有哪些脂肪較低的蛋白質來源？"
    assert calls[1][2] == "可以考慮雞蛋。"


def test_rag_falls_back_when_ollama_disconnects(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    def disconnect(*args, **kwargs):  # type: ignore[no-untyped-def]
        raise http.client.RemoteDisconnected("model restarted")

    monkeypatch.setattr(
        document_service,
        "settings",
        replace(settings, ollama_model="test-model"),
    )
    monkeypatch.setattr(document_service.urllib.request, "urlopen", disconnect)
    with TestClient(app) as client:
        with connect() as connection:
            connection.execute(
                """
                INSERT OR REPLACE INTO document_chunks
                    (source_name, page_number, chunk_index, content)
                VALUES (?, ?, ?, ?)
                """,
                (
                    "斷線測試.pdf",
                    1,
                    0,
                    "斷線測試專用資料：毛豆屬於蛋白質來源。",
                ),
            )

        response = client.post(
            "/api/knowledge/query",
            json={"question": "斷線測試專用資料說了什麼？"},
        )

    assert response.status_code == 200
    assert response.json()["mode"] == "retrieval-only"
    assert "逾時或無法回應" in response.json()["answer"]


def test_follow_up_redacts_and_filters_previous_foods() -> None:
    previous = """以下是建議：
1. **蝦米**：低脂
2. **鰹魚、鮪魚**：低脂
"""
    context = "蝦米、鰹魚、鮪魚、毛豆都列在文件中。"
    redacted = document_service._redact_recommended_foods(context, previous)
    assert "蝦米" not in redacted
    assert "鰹魚" not in redacted
    assert "鮪魚" not in redacted
    assert "毛豆" in redacted

    generated = """其他選項如下：
1. **蝦米**：重複項目
2. **毛豆**：每份蛋白質 7 公克
3. **黑豆**：每份蛋白質 7 公克
"""
    result = document_service._format_numbered_answer(generated, previous)
    assert result is not None
    assert "蝦米" not in result
    assert "毛豆" in result
    assert "黑豆" in result


def test_rejects_fake_pdf() -> None:
    with TestClient(app) as client:
        response = client.post(
            "/api/documents/upload",
            files={"file": ("fake.pdf", b"not a pdf", "application/pdf")},
        )
    assert response.status_code == 400
    assert "不是有效的 PDF" in response.json()["detail"]


def test_rejects_pdf_without_extractable_text() -> None:
    buffer = io.BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    writer.write(buffer)
    with TestClient(app) as client:
        response = client.post(
            "/api/documents/upload",
            files={"file": ("notes.pdf", buffer.getvalue(), "application/pdf")},
        )
    assert response.status_code == 400
    assert "沒有可擷取的文字" in response.json()["detail"]


def test_accepts_small_text_pdf() -> None:
    buffer = io.BytesIO()
    writer = PdfWriter()
    page = writer.add_blank_page(width=300, height=200)
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    font_reference = writer._add_object(font)
    page[NameObject("/Resources")] = DictionaryObject(
        {
            NameObject("/Font"): DictionaryObject(
                {NameObject("/F1"): font_reference}
            )
        }
    )
    content = DecodedStreamObject()
    content.set_data(b"BT /F1 12 Tf 20 100 Td (Nutrition notes) Tj ET")
    page[NameObject("/Contents")] = writer._add_object(content)
    writer.write(buffer)
    with TestClient(app) as client:
        response = client.post(
            "/api/documents/upload",
            files={"file": ("notes.pdf", buffer.getvalue(), "application/pdf")},
        )
    assert response.status_code == 200
    assert response.json()["pages"] == 1
    assert response.json()["chunks"] == 1


def test_ambiguous_household_unit_requires_confirmation() -> None:
    with TestClient(app) as client:
        result = client.post(
            "/api/meals/parse", json={"text": "早餐吃兩片吐司"}
        ).json()
    assert result["items"][0]["confidence"] < 0.5
    assert result["items"][0]["warning"]


def test_meal_nutrient_targets_summary_and_delete() -> None:
    with TestClient(app) as client:
        target_response = client.put(
            "/api/settings/nutrient-targets",
            json={
                "targets": {
                    "calories": 500,
                    "protein_g": 20,
                    "carbs_g": 60,
                    "fat_g": 20,
                }
            },
        )
        assert target_response.status_code == 200

        meal_response = client.post(
            "/api/meals",
            json={
                "eaten_at": "2026-12-20",
                "meal_name": "午餐",
                "raw_text": "80克白飯",
                "items": [{"food_name": "白飯", "amount": 80}],
            },
        )
        assert meal_response.status_code == 201
        meal_id = meal_response.json()["id"]

        summary = client.get("/api/meals/daily?day=2026-12-20").json()
        assert summary["category_servings"]["全榖雜糧類"] == 2
        assert summary["estimated_totals"]["calories"] == 140
        assert summary["estimated_totals"]["carbs_g"] == 30
        assert summary["remaining_nutrients"]["calories"] == 360
        assert summary["remaining_nutrients"]["protein_g"] == 16

        assert client.delete(f"/api/meals/{meal_id}").status_code == 204
        assert not client.get("/api/meals/daily?day=2026-12-20").json()["items"]


def test_favorites_and_usage_drive_recommendations() -> None:
    with TestClient(app) as client:
        foods = client.get("/api/foods").json()
        banana = next(food for food in foods if food["name"] == "香蕉")
        favorite = client.put(
            f"/api/foods/{banana['id']}/favorite",
            json={"is_favorite": True},
        )
        assert favorite.status_code == 200
        assert favorite.json()["is_favorite"] is True

        meal = client.post(
            "/api/meals",
            json={
                "eaten_at": "2026-12-21",
                "meal_name": "點心",
                "raw_text": "70克香蕉",
                "items": [{"food_name": "香蕉", "amount": 70}],
            },
        )
        assert meal.status_code == 201

        recommendations = client.get(
            "/api/foods/recommendations?category=水果類&limit=3"
        ).json()
        assert recommendations[0]["name"] == "香蕉"
        assert recommendations[0]["is_favorite"] is True
        assert recommendations[0]["use_count"] >= 1

        smart = client.get(
            "/api/foods/smart-recommendations?day=2026-12-21&limit=3"
        )
        assert smart.status_code == 200
        assert len(smart.json()) == 3
        assert all("reason" in food for food in smart.json())
        assert all("recommendation_score" in food for food in smart.json())


def test_deleting_meal_restores_food_usage_count() -> None:
    with TestClient(app) as client:
        before = next(
            food for food in client.get("/api/foods").json() if food["name"] == "白飯"
        )["use_count"]
        meal = client.post(
            "/api/meals",
            json={
                "eaten_at": "2026-12-22",
                "meal_name": "早餐",
                "raw_text": "40克白飯",
                "items": [{"food_name": "白飯", "amount": 40}],
            },
        ).json()
        after_create = next(
            food for food in client.get("/api/foods").json() if food["name"] == "白飯"
        )["use_count"]
        assert after_create == before + 1

        assert client.delete(f"/api/meals/{meal['id']}").status_code == 204
        after_delete = next(
            food for food in client.get("/api/foods").json() if food["name"] == "白飯"
        )["use_count"]
        assert after_delete == before


def test_frontend_does_not_render_rag_with_inner_html() -> None:
    source = Path("app/static/app.js").read_text(encoding="utf-8")
    assert "innerHTML" not in source


def test_optional_api_key_protects_api_but_not_health() -> None:
    original = settings.api_key
    object.__setattr__(settings, "api_key", "test-secret")
    try:
        with TestClient(app) as client:
            assert client.get("/health").status_code == 200
            assert client.get("/api/foods").status_code == 401
            assert (
                client.get(
                    "/api/foods", headers={"X-API-Key": "test-secret"}
                ).status_code
                == 200
            )
    finally:
        object.__setattr__(settings, "api_key", original)

