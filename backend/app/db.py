"""SQLite storage. One row per lecture; the analysis is stored as JSON."""
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import text
from sqlmodel import Field, Session, SQLModel, create_engine


class Lecture(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    source_type: str                     # "youtube" | "upload" | "demo"
    youtube_id: str | None = None
    file_name: str | None = None         # stored upload, inside data/uploads
    original_name: str | None = None
    status: str = "processing"           # "processing" | "ready" | "failed"
    error: str | None = None
    analysis_json: str | None = None
    transcript_json: str | None = None    # list of TranscriptChunk, used by the chat
    validation_notes: str | None = None
    owner: str | None = Field(default=None, index=True)   # anonymous visitor id; None = visible to everyone (local use)
    client_ip: str | None = None                           # only used for daily limits
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


def make_engine(data_dir: Path):
    data_dir.mkdir(parents=True, exist_ok=True)
    engine = create_engine(f"sqlite:///{data_dir / 'studyreel.db'}", connect_args={"check_same_thread": False})
    SQLModel.metadata.create_all(engine)
    _add_missing_columns(engine)
    return engine


def _add_missing_columns(engine) -> None:
    """Tiny migration: older databases are missing the newer columns."""
    with engine.begin() as conn:
        columns = {row[1] for row in conn.execute(text("PRAGMA table_info(lecture)"))}
        for name in ("transcript_json", "owner", "client_ip"):
            if name not in columns:
                conn.execute(text(f"ALTER TABLE lecture ADD COLUMN {name} TEXT"))


def session(engine) -> Session:
    return Session(engine)
