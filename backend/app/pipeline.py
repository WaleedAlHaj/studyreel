"""
Runs an analysis in the background: provider → validation → storage.
Kept separate from the API so it can be tested directly and later moved to a
real job queue (e.g. Celery or RQ) without changing the API.
"""
import json
import logging

from app.core.errors import friendly_ai_error
from app.core.models import TranscriptChunk
from app.core.validate import validate_analysis, validate_transcript
from app.db import Lecture, session
from app.providers.base import AnalysisProvider, Source

log = logging.getLogger("studyreel.pipeline")


def run_analysis(engine, lecture_id: int, provider: AnalysisProvider, source: Source,
                 with_transcript: bool = True) -> None:
    try:
        raw = provider.analyze(source)
        analysis, report = validate_analysis(raw)
        notes = report.fixed + report.dropped
        with session(engine) as s:
            lecture = s.get(Lecture, lecture_id)
            lecture.analysis_json = analysis.model_dump_json()
            lecture.validation_notes = json.dumps(notes)
            lecture.status = "ready"
            s.add(lecture)
            s.commit()
        if notes:
            log.info("Lecture %s: validation adjusted %d items", lecture_id, len(notes))
        # The lecture is usable now; the transcript (for the chat) is a bonus that follows.
        # Skipped when the chat is turned off, to save the API quota.
        if with_transcript:
            _add_transcript(engine, lecture_id, provider, source, analysis.duration)
    except Exception as exc:  # report any failure to the user instead of leaving it "processing" forever
        log.exception("Lecture %s failed", lecture_id)
        with session(engine) as s:
            lecture = s.get(Lecture, lecture_id)
            lecture.status = "failed"
            lecture.error = _friendly_error(exc)
            s.add(lecture)
            s.commit()


def _add_transcript(engine, lecture_id: int, provider: AnalysisProvider, source: Source, duration: float) -> None:
    """If this fails the chat still works, using the lecture's notes instead of the full transcript."""
    try:
        chunks = validate_transcript(provider.transcribe(source), duration)
        with session(engine) as s:
            lecture = s.get(Lecture, lecture_id)
            lecture.transcript_json = json.dumps([c.model_dump() for c in chunks])
            s.add(lecture)
            s.commit()
    except Exception:
        log.exception("Lecture %s: transcript failed (chat will use the lecture notes)", lecture_id)


def load_transcript(lecture: Lecture) -> list[TranscriptChunk]:
    if not lecture.transcript_json:
        return []
    return [TranscriptChunk.model_validate(c) for c in json.loads(lecture.transcript_json)]


def _friendly_error(exc: Exception) -> str:
    lowered = str(exc).lower()
    if "private" in lowered or "unlisted" in lowered or ("not found" in lowered and getattr(exc, "code", None) == 404):
        return "That video couldn't be opened. Only public YouTube videos are supported."
    message = friendly_ai_error(exc)
    return message.replace("The AI couldn't answer right now:", "Analysis failed:")
