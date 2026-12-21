from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Settings:
    database_path: Path = Path(
        os.getenv("NUTRIFLOW_DATABASE_PATH", BASE_DIR / "data" / "nutriflow.db")
    )
    upload_dir: Path = Path(
        os.getenv("NUTRIFLOW_UPLOAD_DIR", BASE_DIR / "data" / "uploads")
    )
    ollama_url: str = os.getenv("OLLAMA_URL", "http://localhost:11434")
    ollama_model: str = os.getenv("OLLAMA_MODEL", "")
    ollama_embed_model: str = os.getenv("OLLAMA_EMBED_MODEL", "")
    discord_webhook_url: str = os.getenv("DISCORD_WEBHOOK_URL", "")
    api_key: str = os.getenv("NUTRIFLOW_API_KEY", "")
    max_upload_bytes: int = int(os.getenv("MAX_UPLOAD_BYTES", str(10 * 1024 * 1024)))
    max_pdf_pages: int = int(os.getenv("MAX_PDF_PAGES", "100"))
    timezone: str = os.getenv("NUTRIFLOW_TIMEZONE", "Asia/Taipei")


settings = Settings()

