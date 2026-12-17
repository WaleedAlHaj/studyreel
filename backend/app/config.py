import os
from dataclasses import dataclass
from pathlib import Path


def _load_dotenv(path: Path) -> None:
    """Minimal .env loader so the API key can live in backend/.env (which is gitignored)."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


@dataclass(frozen=True)
class Settings:
    gemini_api_key: str | None
    gemini_model: str
    data_dir: Path
    max_upload_mb: int
    gemini_chat_model: str | None = None
    gemini_fallback_model: str | None = None
    # Public website settings (see render.yaml). Locally these stay off.
    public_mode: bool = False              # secure cookies, stricter defaults
    chat_enabled: bool = True              # "Ask the lecture"; off on the public site for now
    daily_limit: int = 0                   # lectures analyzed per day for everyone together (0 = no limit)
    visitor_daily_limit: int = 0           # lectures per visitor per day (0 = no limit)
    frontend_dir: Path | None = None       # built frontend to serve from the same server

    @staticmethod
    def from_env() -> "Settings":
        _load_dotenv(Path(__file__).resolve().parent.parent / ".env")
        data_dir = Path(os.environ.get("STUDYREEL_DATA_DIR", Path(__file__).resolve().parent.parent / "data"))
        return Settings(
            gemini_api_key=os.environ.get("GEMINI_API_KEY") or None,
            gemini_model=os.environ.get("GEMINI_MODEL", "gemini-3.6-flash"),
            # Optional: a faster/cheaper model just for chat answers.
            gemini_chat_model=os.environ.get("GEMINI_CHAT_MODEL") or None,
            # Optional: used automatically when the main model is overloaded.
            gemini_fallback_model=os.environ.get("GEMINI_FALLBACK_MODEL") or None,
            data_dir=data_dir,
            max_upload_mb=int(os.environ.get("MAX_UPLOAD_MB", "1024")),
            public_mode=_flag("PUBLIC_MODE", False),
            chat_enabled=_flag("CHAT_ENABLED", True),
            daily_limit=int(os.environ.get("DAILY_LIMIT", "0")),
            visitor_daily_limit=int(os.environ.get("VISITOR_DAILY_LIMIT", "0")),
            frontend_dir=Path(os.environ["FRONTEND_DIR"]) if os.environ.get("FRONTEND_DIR") else None,
        )


def _flag(name: str, default: bool) -> bool:
    value = os.environ.get(name)
    if value is None or value == "":
        return default
    return value.strip().lower() in ("1", "true", "yes", "on")
