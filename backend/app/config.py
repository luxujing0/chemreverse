import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent.parent
load_dotenv(BASE_DIR / ".env")
load_dotenv(BASE_DIR / "backend" / ".env")


class Settings:
    PROJECT_NAME: str = "ChemReverse ¹H NMR Adaptive Learning System"
    API_PREFIX: str = "/api"
    # An empty value (e.g. an unset dashboard secret) falls back to the local SQLite file.
    DATABASE_URL: str = (os.getenv("DATABASE_URL") or "").strip() or (
        f"sqlite:///{(BASE_DIR / 'backend' / 'chemreverse.db').as_posix()}"
    )
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "").strip()
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()
    # Optional OpenAI-compatible provider (e.g. DeepSeek, Qwen/DashScope, OpenAI, SiliconFlow)
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "").strip()
    # Never send a generic API key to an implicitly selected third party.
    OPENAI_BASE_URL: str = os.getenv("OPENAI_BASE_URL", "").strip().rstrip("/")
    OPENAI_MODEL: str = os.getenv("OPENAI_MODEL", "").strip()
    # LLM call budget; beyond it the tutor answers with the rule-based fallback.
    LLM_PER_STUDENT_PER_MINUTE: int = int(os.getenv("LLM_PER_STUDENT_PER_MINUTE", "6"))
    LLM_GLOBAL_PER_MINUTE: int = int(os.getenv("LLM_GLOBAL_PER_MINUTE", "60"))
    LLM_GLOBAL_PER_DAY: int = int(os.getenv("LLM_GLOBAL_PER_DAY", "3000"))
    CORS_ORIGINS: list[str] = [
        o.strip()
        for o in os.getenv(
            "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
        ).split(",")
        if o.strip()
    ]


settings = Settings()
