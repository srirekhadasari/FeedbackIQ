import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent.parent
ENV_PATH = BASE_DIR / ".env"

# Load existing .env without modifying it
if ENV_PATH.exists():
    load_dotenv(dotenv_path=ENV_PATH, override=True)


class Settings:
    """Centralized application settings loaded from environment variables."""

    APP_NAME: str = "FeedbackIQ API"
    APP_VERSION: str = "1.0.0"

    # Security & JWT
    JWT_SECRET: str = os.getenv("JWT_SECRET", "feedbackiq-dev-secret-change-in-production")
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "1440"))

    # Database
    _default_db = "/tmp/feedbackiq.db" if os.getenv("VERCEL") else str(BASE_DIR / "feedbackiq.db")
    DATABASE_PATH: Path = Path(
        os.getenv("DATABASE_PATH", _default_db)
    )

    # Groq AI
    GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "").strip()
    GROQ_MODEL: str = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b").strip()

    # Hindsight Persistent Memory
    HINDSIGHT_API_KEY: str = os.getenv("HINDSIGHT_API_KEY", "").strip()
    HINDSIGHT_API_URL: str = (
        os.getenv("HINDSIGHT_API_URL", "").strip().rstrip("/")
        or (
            "https://api.hindsight.vectorize.io"
            if HINDSIGHT_API_KEY
            else "http://localhost:8888"
        )
    )
    HINDSIGHT_BANK_ID: str = os.getenv("HINDSIGHT_BANK_ID", "feedbackiq-memory").strip()

    # CORS
    CORS_ORIGINS: list[str] = [
        origin.strip()
        for origin in os.getenv(
            "CORS_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://127.0.0.1:3000",
        ).split(",")
        if origin.strip()
    ]


settings = Settings()
