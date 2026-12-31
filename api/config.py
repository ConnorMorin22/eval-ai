import os
from pathlib import Path

from pydantic import BaseModel


ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseModel):
    database_url: str = os.environ.get(
        "DATABASE_URL", "postgresql+psycopg://evalai:evalai@localhost:54329/evalai"
    )
    web_base_url: str = os.environ.get("WEB_BASE_URL", "http://localhost:3000")
    judge_model: str = os.environ.get("JUDGE_MODEL", "claude-sonnet-5-6")
    judge_effort: str = os.environ.get("JUDGE_EFFORT", "medium")
    retention_days: int = 14


settings = Settings()
