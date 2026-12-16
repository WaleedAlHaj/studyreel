"""Builds the tutor prompt for "Ask the lecture". Pure functions, so it's easy to test."""
from pydantic import BaseModel, Field

from .models import LectureAnalysis
from .retrieval import Passage


class ChatMessage(BaseModel):
    role: str = Field(pattern="^(user|assistant)$")
    content: str = Field(min_length=1, max_length=2000)


MAX_HISTORY = 12

SYSTEM_PROMPT = """You are a friendly, knowledgeable tutor. The student is studying a recorded lecture,
and you have excerpts from it below, but they can ask you anything, just like any AI assistant:
questions about the lecture, related topics, other subjects, study help, or general questions.

How to answer:
- Answer every question helpfully and directly. Never refuse just because the lecture doesn't cover it.
- When the lecture covers the topic, build your answer on the LECTURE EXCERPTS below and cite the moment
  for those points with the time in square brackets exactly as given, e.g. [12:34]. The student can click
  these to watch that part. Never invent quotes or timestamps.
- When the lecture doesn't cover it, answer from your own knowledge. If the question is clearly about the
  lecture's subject, you can mention in a few words that the lecture didn't go into it.
- When a lecture-based answer would benefit from extra context the professor didn't give, you may add it
  under a line that starts with "Beyond the lecture:".
- Explain simply. Prefer short paragraphs, an example when it helps, and bullet points only when they help.
- Keep answers under about 250 words unless the student asks for more detail."""


def fmt(t: float) -> str:
    t = int(t)
    return f"{t // 3600}:{t % 3600 // 60:02d}:{t % 60:02d}" if t >= 3600 else f"{t // 60}:{t % 60:02d}"


def build_context(analysis: LectureAnalysis, passages: list[Passage]) -> str:
    outline = "\n".join(f"- [{fmt(s.start)}] {s.title}: {s.summary}" for s in analysis.sections)
    if passages:
        excerpts = "\n".join(
            f"[{fmt(p.start)}] ({'transcript' if p.kind == 'transcript' else 'lecture notes'}) {p.text}" for p in passages
        )
    else:
        excerpts = "(No excerpt matched this question.)"
    return f"LECTURE: {analysis.title}\n\nOUTLINE:\n{outline}\n\nLECTURE EXCERPTS:\n{excerpts}"


def trim_history(messages: list[ChatMessage]) -> list[ChatMessage]:
    """Keeps the most recent turns; the conversation must end with the student's question."""
    recent = messages[-MAX_HISTORY:]
    while recent and recent[0].role != "user":
        recent = recent[1:]
    return recent
