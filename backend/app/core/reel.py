"""
The rewatch reel: after a quiz, gather the exact video clips that explain the
questions you got wrong, and play only those.

Clips are padded slightly (so you hear the lead-in), clamped to the video,
sorted, and merged when they overlap or nearly touch, so the reel never plays
the same moment twice or jumps back and forth.
"""
from pydantic import BaseModel

from .models import LectureAnalysis, QuizQuestion, TimeRange

PAD_BEFORE = 3.0     # seconds of lead-in before each clip
PAD_AFTER = 1.0
MERGE_GAP = 8.0      # clips closer than this are joined into one


class ReelClip(BaseModel):
    start: float
    end: float
    question_ids: list[str]


class Reel(BaseModel):
    clips: list[ReelClip]
    total_seconds: float


def build_reel(missed: list[QuizQuestion], duration: float) -> Reel:
    raw: list[tuple[float, float, str]] = []
    for q in missed:
        for c in q.clips:
            start = max(0.0, c.start - PAD_BEFORE)
            end = min(duration, c.end + PAD_AFTER)
            if end > start:
                raw.append((start, end, q.id))

    clips: list[ReelClip] = []
    for start, end, qid in sorted(raw):
        if clips and start <= clips[-1].end + MERGE_GAP:
            last = clips[-1]
            last.end = max(last.end, end)
            if qid not in last.question_ids:
                last.question_ids.append(qid)
        else:
            clips.append(ReelClip(start=start, end=end, question_ids=[qid]))

    return Reel(clips=clips, total_seconds=round(sum(c.end - c.start for c in clips), 1))


class QuizResult(BaseModel):
    score: int
    total: int
    missed_ids: list[str]
    missed_concepts: list[str]
    reel: Reel
    # How much shorter the reel is than rewatching the whole lecture.
    time_saved_seconds: float


def grade_quiz(a: LectureAnalysis, answers: dict[str, int]) -> QuizResult:
    """Unanswered questions count as missed."""
    missed = [q for q in a.quiz if answers.get(q.id) != q.answer_index]
    reel = build_reel(missed, a.duration)
    return QuizResult(
        score=len(a.quiz) - len(missed),
        total=len(a.quiz),
        missed_ids=[q.id for q in missed],
        missed_concepts=sorted({q.concept for q in missed}),
        reel=reel,
        time_saved_seconds=round(a.duration - reel.total_seconds, 1),
    )
