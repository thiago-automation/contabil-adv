import os
import secrets
from pathlib import Path


class Settings:
    database_url: str = os.getenv("DATABASE_URL", f"sqlite:///{Path(__file__).resolve().parent.parent / 'contabil.db'}")
    secret_key: str = os.getenv("SECRET_KEY") or secrets.token_urlsafe(48)
    token_minutes: int = int(os.getenv("TOKEN_MINUTES", "480"))
    cors_origins: list[str] = [o for o in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",") if o]
    uploads_dir: Path = Path(os.getenv("UPLOADS_DIR", Path(__file__).resolve().parent.parent / "uploads"))


settings = Settings()
