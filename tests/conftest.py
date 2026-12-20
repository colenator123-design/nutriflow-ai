from __future__ import annotations

import os
from pathlib import Path

TEST_DATA = Path(__file__).parent / ".data"
os.environ["NUTRIFLOW_DATABASE_PATH"] = str(TEST_DATA / "test.db")
os.environ["NUTRIFLOW_UPLOAD_DIR"] = str(TEST_DATA / "uploads")


def pytest_sessionstart(session):  # type: ignore[no-untyped-def]
    database = TEST_DATA / "test.db"
    database.unlink(missing_ok=True)

