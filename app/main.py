from __future__ import annotations

import logging
import secrets
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.config import BASE_DIR, settings
from app.db import initialize_database
from app.document_service import answer_question, import_pdf
from app.food_service import (
    calculate_exchange,
    create_meal,
    daily_summary,
    delete_meal,
    get_daily_targets,
    get_nutrient_targets,
    list_foods,
    parse_meal,
    recommend_foods,
    set_daily_targets,
    set_food_favorite,
    set_nutrient_targets,
    smart_recommendations,
)
from app.schemas import (
    DailyTargetsUpdate,
    ExchangeRequest,
    ExchangeResult,
    FavoriteUpdate,
    KnowledgeAnswer,
    KnowledgeQuery,
    MealCreate,
    MealParseRequest,
    MealParseResult,
    NutrientTargetsUpdate,
)
from app.time_utils import local_today

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    initialize_database()
    yield


app = FastAPI(
    title="NutriFlow AI",
    description="有來源的食物代換 RAG、精確換算與飲食紀錄服務",
    version="0.1.0",
    lifespan=lifespan,
)

app.mount("/static", StaticFiles(directory=BASE_DIR / "app" / "static"), name="static")


@app.middleware("http")
async def require_api_key(request, call_next):  # type: ignore[no-untyped-def]
    if settings.api_key and request.url.path.startswith("/api/"):
        provided = request.headers.get("X-API-Key", "")
        if not secrets.compare_digest(provided, settings.api_key):
            return JSONResponse(status_code=401, content={"detail": "API Key 無效或未提供"})
    return await call_next(request)


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(BASE_DIR / "app" / "static" / "index.html")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "nutriflow-ai"}


@app.get("/api/foods")
def foods(query: str = Query(default="", max_length=100)) -> list[dict]:
    return list_foods(query)


@app.get("/api/foods/recommendations")
def food_recommendations(
    category: str = Query(default="", max_length=100),
    exclude: str = Query(default="", max_length=100),
    limit: int = Query(default=8, ge=1, le=20),
) -> list[dict]:
    return recommend_foods(category, exclude, limit)


@app.get("/api/foods/smart-recommendations")
def food_smart_recommendations(
    day: date = Query(default_factory=local_today),
    limit: int = Query(default=5, ge=1, le=10),
) -> list[dict]:
    return smart_recommendations(day, limit)


@app.put("/api/foods/{food_id}/favorite")
def food_favorite(food_id: int, payload: FavoriteUpdate) -> dict:
    return set_food_favorite(food_id, payload.is_favorite)


@app.post("/api/documents/upload")
def upload_document(file: UploadFile = File(...)) -> dict:
    filename = Path(file.filename or "document.pdf").name
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="目前只支援 PDF 文件")
    content = file.file.read(settings.max_upload_bytes + 1)
    if len(content) > settings.max_upload_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"PDF 不得超過 {settings.max_upload_bytes // (1024 * 1024)} MB",
        )
    if not content.startswith(b"%PDF-"):
        raise HTTPException(status_code=400, detail="檔案內容不是有效的 PDF")
    destination = settings.upload_dir / f"{uuid4().hex}.pdf"
    destination.write_bytes(content)
    try:
        return import_pdf(destination, filename)
    except ValueError as error:
        destination.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail=f"PDF 解析失敗：{error}") from error
    except Exception as error:
        destination.unlink(missing_ok=True)
        logger.exception("PDF import failed for %s", filename)
        raise HTTPException(
            status_code=400,
            detail="PDF 解析失敗，請確認檔案未損壞且包含可擷取的文字",
        ) from error


@app.post("/api/knowledge/query", response_model=KnowledgeAnswer)
def knowledge_query(payload: KnowledgeQuery) -> KnowledgeAnswer:
    return answer_question(
        payload.question,
        payload.top_k,
        payload.use_llm,
        payload.conversation_id,
    )


@app.post("/api/exchanges/calculate", response_model=ExchangeResult)
def exchange(payload: ExchangeRequest) -> ExchangeResult:
    return calculate_exchange(payload)


@app.post("/api/meals/parse", response_model=MealParseResult)
def meal_parse(payload: MealParseRequest) -> MealParseResult:
    return parse_meal(payload.text)


@app.post("/api/meals", status_code=201)
def meal_create(payload: MealCreate) -> dict:
    return create_meal(payload)


@app.delete("/api/meals/{meal_id}", status_code=204)
def meal_delete(meal_id: int) -> None:
    delete_meal(meal_id)


@app.get("/api/meals/daily")
def meal_daily(day: date = Query(default_factory=local_today)) -> dict:
    return daily_summary(day)


@app.get("/api/settings/daily-targets")
def daily_targets_get() -> dict[str, dict[str, float]]:
    return {"targets": get_daily_targets()}


@app.put("/api/settings/daily-targets")
def daily_targets_put(payload: DailyTargetsUpdate) -> dict[str, dict[str, float]]:
    return {"targets": set_daily_targets(payload.targets)}


@app.get("/api/settings/nutrient-targets")
def nutrient_targets_get() -> dict[str, dict[str, float]]:
    return {"targets": get_nutrient_targets()}


@app.put("/api/settings/nutrient-targets")
def nutrient_targets_put(payload: NutrientTargetsUpdate) -> dict[str, dict[str, float]]:
    return {"targets": set_nutrient_targets(payload.targets)}

