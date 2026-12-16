"""
Never trust AI output blindly. The model can return timestamps past the end of the
video, overlapping sections, quiz answers that point at an option that doesn't exist,
or empty fields. This module repairs what can be repaired and drops what can't,
and reports what it changed so problems are visible instead of silent.
"""
from dataclasses import dataclass, field

from .models import Emphasis, Flashcard, LectureAnalysis, QuizQuestion, Section, TimeRange, TranscriptChunk

MIN_SECTION_SECONDS = 5
MAX_CLIP_SECONDS = 180


@dataclass
class ValidationReport:
    fixed: list[str] = field(default_factory=list)
    dropped: list[str] = field(default_factory=list)


def _clamp(t: float, duration: float) -> float:
    return max(0.0, min(float(t), duration))


def validate_analysis(a: LectureAnalysis) -> tuple[LectureAnalysis, ValidationReport]:
    report = ValidationReport()
    if a.duration <= 0:
        raise ValueError("The analysis has no valid video length")
    d = a.duration

    # --- Sections: in time order, inside the video, not overlapping, not empty ---
    sections: list[Section] = []
    for s in sorted(a.sections, key=lambda s: s.start):
        start, end = _clamp(s.start, d), _clamp(s.end, d)
        if (start, end) != (s.start, s.end):
            report.fixed.append(f"section '{s.title}': clamped times to the video length")
        if sections and start < sections[-1].end:
            report.fixed.append(f"section '{s.title}': overlapped the previous section")
            start = sections[-1].end
        if end - start < MIN_SECTION_SECONDS or not s.title.strip():
            report.dropped.append(f"section '{s.title}': too short or untitled")
            continue
        sections.append(s.model_copy(update={
            "start": start, "end": end,
            "key_points": [p for p in s.key_points if p.strip()],
            "concepts": sorted({c.strip().lower() for c in s.concepts if c.strip()}),
        }))

    # --- Emphasis moments: inside the video, with a quote ---
    emphasis: list[Emphasis] = []
    for e in a.emphasis:
        if not (0 <= e.time <= d) or not e.quote.strip():
            report.dropped.append(f"emphasis at {e.time:.0f}s: outside the video or no quote")
            continue
        emphasis.append(e.model_copy(update={"concept": e.concept.strip().lower()}))

    # --- Quiz: valid answer, at least 2 options, at least one usable clip ---
    quiz: list[QuizQuestion] = []
    for q in a.quiz:
        options = [o for o in q.options if o.strip()]
        if len(options) < 2 or not (0 <= q.answer_index < len(q.options)) or not q.options[q.answer_index].strip():
            report.dropped.append(f"quiz '{q.id}': answer does not match an option")
            continue
        answer = q.options[q.answer_index]
        clips: list[TimeRange] = []
        for c in q.clips:
            start, end = _clamp(c.start, d), _clamp(c.end, d)
            if end <= start:
                continue
            if end - start > MAX_CLIP_SECONDS:
                end = start + MAX_CLIP_SECONDS
                report.fixed.append(f"quiz '{q.id}': shortened a clip longer than {MAX_CLIP_SECONDS}s")
            clips.append(TimeRange(start=start, end=end))
        if not clips:
            report.dropped.append(f"quiz '{q.id}': no valid clip in the video")
            continue
        quiz.append(q.model_copy(update={
            "options": options, "answer_index": options.index(answer),
            "clips": clips, "concept": q.concept.strip().lower(),
        }))

    flashcards: list[Flashcard] = [
        f.model_copy(update={"time": _clamp(f.time, d)})
        for f in a.flashcards if f.front.strip() and f.back.strip()
    ]

    if not sections:
        raise ValueError("The analysis has no usable sections")

    return a.model_copy(update={
        "sections": sections, "emphasis": emphasis, "quiz": quiz, "flashcards": flashcards,
    }), report


MAX_TRANSCRIPT_CHUNKS = 3000


def validate_transcript(chunks: list[TranscriptChunk], duration: float) -> list[TranscriptChunk]:
    """Keeps transcript chunks that are inside the video and not empty, in time order."""
    cleaned = []
    for c in sorted(chunks, key=lambda c: c.start):
        start, end = _clamp(c.start, duration), _clamp(c.end, duration)
        text = " ".join(c.text.split())
        if not text or end < start:
            continue
        cleaned.append(TranscriptChunk(start=start, end=max(end, start), text=text))
    return cleaned[:MAX_TRANSCRIPT_CHUNKS]
