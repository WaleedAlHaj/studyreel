"""
A provider turns a lecture video into a LectureAnalysis. The rest of the app
doesn't care which one is used, which keeps the AI vendor swappable and lets
tests run without network access or an API key.
"""
import re
from dataclasses import dataclass
from pathlib import Path
from collections.abc import Iterator
from typing import Protocol

from app.core.chat import ChatMessage
from app.core.models import LectureAnalysis, TranscriptChunk

_YOUTUBE_PATTERNS = [
    r"(?:https?://)?(?:www\.|m\.)?youtube\.com/watch\?(?:.*&)?v=([A-Za-z0-9_-]{11})",
    r"(?:https?://)?(?:www\.)?youtu\.be/([A-Za-z0-9_-]{11})",
    r"(?:https?://)?(?:www\.|m\.)?youtube\.com/(?:shorts|embed|live)/([A-Za-z0-9_-]{11})",
]


def parse_youtube_id(url: str) -> str | None:
    """Returns the 11-character video ID, or None if this isn't a YouTube video link."""
    url = url.strip()
    for pattern in _YOUTUBE_PATTERNS:
        m = re.match(pattern, url)
        if m:
            return m.group(1)
    return None


@dataclass
class YouTubeSource:
    video_id: str

    @property
    def url(self) -> str:
        return f"https://www.youtube.com/watch?v={self.video_id}"


@dataclass
class FileSource:
    path: Path
    mime_type: str


Source = YouTubeSource | FileSource


class AnalysisProvider(Protocol):
    def analyze(self, source: Source) -> LectureAnalysis: ...

    def transcribe(self, source: Source) -> list[TranscriptChunk]: ...

    def chat(self, system: str, messages: list[ChatMessage]) -> str: ...

    def chat_stream(self, system: str, messages: list[ChatMessage]) -> Iterator[str]: ...
