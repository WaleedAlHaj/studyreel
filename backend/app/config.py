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
        )
