import json
import logging
import shutil
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel

from app.core.chat import SYSTEM_PROMPT, ChatMessage, build_context, trim_history
from app.core.errors import friendly_ai_error
from app.core.models import LectureAnalysis
from app.core.retrieval import build_passages, search
from app.core.radar import build_radar
from app.core.reel import grade_quiz
from sqlmodel import func, or_, select

from app.db import Lecture, session
from app.demo.lecture import DEMO_ANALYSIS
from app.demo.transcript import DEMO_TRANSCRIPT
from app.pipeline import load_transcript, run_analysis
from app.providers.demo import DemoProvider
from app.providers.base import FileSource, YouTubeSource, parse_youtube_id

router = APIRouter(prefix="/api")
log = logging.getLogger("studyreel.chat")

DEMO_VIDEO = Path(__file__).resolve().parent.parent / "demo" / "demo-lecture.mp4"
ALLOWED_VIDEO_TYPES = {".mp4": "video/mp4", ".mov": "video/quicktime", ".webm": "video/webm", ".mkv": "video/x-matroska"}


class YouTubeRequest(BaseModel):
    url: str


class QuizSubmission(BaseModel):
    answers: dict[str, int]


class ChatRequest(BaseModel):
    messages: list[ChatMessage]


def _state(request: Request):
    return request.app.state


def _visitor(request: Request) -> str | None:
    """Anonymous id from a cookie (set in main.py), so each visitor only sees their own lectures."""
    return getattr(request.state, "visitor", None)


def _client_ip(request: Request) -> str | None:
    if _state(request).settings.public_mode:
        # Behind the host's proxy the real address is the first one in X-Forwarded-For.
        forwarded = request.headers.get("x-forwarded-for", "")
        if forwarded:
            return forwarded.split(",")[0].strip()
    return request.client.host if request.client else None


def _get_lecture(request: Request, lecture_id: int) -> Lecture:
    with session(_state(request).engine) as s:
        lecture = s.get(Lecture, lecture_id)
    # Someone else's lecture looks exactly like a missing one.
    if lecture is None or (lecture.owner is not None and lecture.owner != _visitor(request)):
        raise HTTPException(404, "Lecture not found")
    return lecture


def _check_daily_limits(request: Request) -> None:
    """Protects the shared Gemini key on the public site: a daily cap for everyone, and one per visitor."""
    settings = _state(request).settings
    if not settings.daily_limit and not settings.visitor_daily_limit:
        return
    since = datetime.now(timezone.utc) - timedelta(hours=24)
    recent = (Lecture.source_type != "demo") & (Lecture.created_at >= since)
    with session(_state(request).engine) as s:
        if settings.daily_limit:
            total = s.exec(select(func.count()).select_from(Lecture).where(recent)).one()
            if total >= settings.daily_limit:
                raise HTTPException(429, "The free public demo has reached its limit for today. "
                                         "Try again tomorrow, or open the sample lecture to see how it works.")
        if settings.visitor_daily_limit:
            mine = or_(Lecture.owner == _visitor(request), Lecture.client_ip == _client_ip(request))
            count = s.exec(select(func.count()).select_from(Lecture).where(recent, mine)).one()
            if count >= settings.visitor_daily_limit:
                n = settings.visitor_daily_limit
                raise HTTPException(429, f"You've analyzed {n} lecture{'s' if n != 1 else ''} in the last 24 hours, "
                                         "the limit for the free public demo. Try again tomorrow.")


def _new_lecture(request: Request, **fields) -> Lecture:
    with session(_state(request).engine) as s:
        lecture = Lecture(owner=_visitor(request), client_ip=_client_ip(request), **fields)
        s.add(lecture)
        s.commit()
        s.refresh(lecture)
    return lecture


def _start_analysis(request: Request, tasks: BackgroundTasks, lecture: Lecture, provider, source) -> None:
    tasks.add_task(run_analysis, _state(request).engine, lecture.id, provider, source,
                   with_transcript=_state(request).settings.chat_enabled)


def _require_provider(request: Request):
    provider = _state(request).provider
    if provider is None:
        raise HTTPException(503, "No Gemini API key is set. Add GEMINI_API_KEY to backend/.env, or try the demo lecture.")
    return provider


@router.get("/config")
def config(request: Request):
    settings = _state(request).settings
    return {
        "ai_enabled": _state(request).provider is not None,
        "chat_enabled": settings.chat_enabled,
        "public_mode": settings.public_mode,
        "visitor_daily_limit": settings.visitor_daily_limit,
        "max_upload_mb": settings.max_upload_mb,
    }


@router.post("/lectures/youtube", status_code=202)
def add_youtube(body: YouTubeRequest, request: Request, tasks: BackgroundTasks):
    video_id = parse_youtube_id(body.url)
    if not video_id:
        raise HTTPException(422, "That doesn't look like a YouTube video link.")
    provider = _require_provider(request)
    _check_daily_limits(request)
    lecture = _new_lecture(request, source_type="youtube", youtube_id=video_id)
    _start_analysis(request, tasks, lecture, provider, YouTubeSource(video_id))
    return {"id": lecture.id}


@router.post("/lectures/upload", status_code=202)
def add_upload(file: UploadFile, request: Request, tasks: BackgroundTasks):
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in ALLOWED_VIDEO_TYPES:
        raise HTTPException(415, f"Unsupported file type. Use one of: {', '.join(ALLOWED_VIDEO_TYPES)}")
    provider = _require_provider(request)
    _check_daily_limits(request)
    settings = _state(request).settings
    uploads = settings.data_dir / "uploads"
    uploads.mkdir(parents=True, exist_ok=True)
    stored_name = f"{uuid.uuid4().hex}{suffix}"  # never trust the user's file name on disk
    dest = uploads / stored_name

    limit = settings.max_upload_mb * 1024 * 1024
    written = 0
    with dest.open("wb") as out:
        while chunk := file.file.read(1024 * 1024):
            written += len(chunk)
            if written > limit:
                out.close()
                dest.unlink(missing_ok=True)
                raise HTTPException(413, f"File is larger than {settings.max_upload_mb} MB")
            out.write(chunk)

    lecture = _new_lecture(request, source_type="upload", file_name=stored_name, original_name=file.filename)
    _start_analysis(request, tasks, lecture, provider, FileSource(dest, ALLOWED_VIDEO_TYPES[suffix]))
    return {"id": lecture.id}


@router.post("/lectures/demo", status_code=201)
def add_demo(request: Request):
    """Creates the sample lecture instantly: works without an API key."""
    lecture = _new_lecture(request, source_type="demo", status="ready", analysis_json=DEMO_ANALYSIS.model_dump_json(),
                           transcript_json=json.dumps([c.model_dump() for c in DEMO_TRANSCRIPT]),
                           original_name="Sample lecture")
    return {"id": lecture.id}


@router.get("/lectures")
def list_lectures(request: Request):
    with session(_state(request).engine) as s:
        visible = or_(Lecture.owner == None, Lecture.owner == _visitor(request))  # noqa: E711 (SQL "IS NULL")
        rows = s.exec(select(Lecture).where(visible).order_by(Lecture.created_at.desc()).limit(50)).all()
    return [
        {"id": r.id, "status": r.status, "source_type": r.source_type,
         "title": json.loads(r.analysis_json)["title"] if r.analysis_json else (r.original_name or r.youtube_id)}
        for r in rows
    ]


@router.get("/lectures/{lecture_id}")
def get_lecture(lecture_id: int, request: Request):
    lecture = _get_lecture(request, lecture_id)
    result = {
        "id": lecture.id,
        "status": lecture.status,
        "error": lecture.error,
        "source": {
            "type": lecture.source_type,
            "youtube_id": lecture.youtube_id,
            "video_url": f"/api/lectures/{lecture.id}/video" if lecture.source_type in ("upload", "demo") else None,
        },
    }
    if lecture.status == "ready" and lecture.analysis_json:
        analysis = LectureAnalysis.model_validate_json(lecture.analysis_json)
        data = analysis.model_dump()
        # Answers stay on the server: the quiz is graded by POST /quiz.
        for q in data["quiz"]:
            q.pop("answer_index")
            q.pop("explanation")
        result["analysis"] = data
        result["radar"] = build_radar(analysis).model_dump()
        result["has_transcript"] = bool(lecture.transcript_json)
    return result


@router.post("/lectures/{lecture_id}/quiz")
def submit_quiz(lecture_id: int, body: QuizSubmission, request: Request):
    lecture = _get_lecture(request, lecture_id)
    if lecture.status != "ready" or not lecture.analysis_json:
        raise HTTPException(409, "This lecture isn't ready yet")
    analysis = LectureAnalysis.model_validate_json(lecture.analysis_json)
    result = grade_quiz(analysis, body.answers).model_dump()
    result["answers"] = {q.id: {"correct_index": q.answer_index, "explanation": q.explanation} for q in analysis.quiz}
    return result


def _prepare_chat(request: Request, lecture_id: int, body: ChatRequest):
    """
    "Ask the lecture" is retrieval-augmented generation:
    1. find the transcript passages most relevant to the question (BM25),
    2. give only those, plus the lecture outline, to the AI as context,
    3. the AI answers and cites timestamps the student can click.
    """
    if not _state(request).settings.chat_enabled:
        raise HTTPException(403, "Ask the lecture is coming soon.")
    lecture = _get_lecture(request, lecture_id)
    if lecture.status != "ready" or not lecture.analysis_json:
        raise HTTPException(409, "This lecture isn't ready yet")
    messages = trim_history(body.messages)
    if not messages or messages[-1].role != "user":
        raise HTTPException(422, "The last message must be the student's question")

    # The sample lecture works without a key; real lectures need Gemini.
    provider = _state(request).provider or (DemoProvider() if lecture.source_type == "demo" else None)
    if provider is None:
        raise HTTPException(503, "No Gemini API key is set. Add GEMINI_API_KEY to backend/.env.")

    analysis = LectureAnalysis.model_validate_json(lecture.analysis_json)
    passages = build_passages(analysis, load_transcript(lecture))
    # Search with the latest question plus the previous one, so follow-ups like "why?" still find context.
    user_turns = [m.content for m in messages if m.role == "user"]
    hits = search(passages, " ".join(user_turns[-2:]), k=6)
    system = f"{SYSTEM_PROMPT}\n\n{build_context(analysis, hits)}"
    return provider, system, messages, hits


@router.post("/lectures/{lecture_id}/chat")
def chat(lecture_id: int, body: ChatRequest, request: Request):
    """The whole answer at once (used by tests and simple clients)."""
    provider, system, messages, hits = _prepare_chat(request, lecture_id, body)
    try:
        answer = provider.chat(system, messages)
    except Exception as exc:
        raise HTTPException(502, friendly_ai_error(exc)) from exc
    return {"answer": answer, "sources": [{"start": h.start, "end": h.end} for h in hits]}


@router.post("/lectures/{lecture_id}/chat/stream")
def chat_stream(lecture_id: int, body: ChatRequest, request: Request):
    """
    Streams the answer as plain text while the AI writes it, so it starts appearing in
    a second or two instead of after the whole answer is done.
    """
    provider, system, messages, hits = _prepare_chat(request, lecture_id, body)
    started = time.monotonic()
    log.info("Chat on lecture %s: question received (%d lecture excerpts found)", lecture_id, len(hits))
    pieces = iter(provider.chat_stream(system, messages))
    # Get the first piece before starting the response, so errors like a bad API key
    # still come back as a proper error status instead of half an answer.
    try:
        first = next(pieces, "")
    except Exception as exc:
        log.warning("Chat on lecture %s failed after %.1fs: %s", lecture_id, time.monotonic() - started, exc)
        raise HTTPException(502, friendly_ai_error(exc)) from exc
    log.info("Chat on lecture %s: answer started after %.1fs", lecture_id, time.monotonic() - started)

    def body_stream():
        yield first
        try:
            yield from pieces
            log.info("Chat on lecture %s: answer finished after %.1fs", lecture_id, time.monotonic() - started)
        except Exception as exc:
            log.warning("Chat on lecture %s cut off: %s", lecture_id, exc)
            yield "\n\n(The answer was cut off by a connection problem. Try asking again.)"

    return StreamingResponse(body_stream(), media_type="text/plain; charset=utf-8",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.get("/lectures/{lecture_id}/video")
def get_video(lecture_id: int, request: Request):
    """Streams an uploaded (or demo) video. FileResponse supports range requests, so seeking works."""
    lecture = _get_lecture(request, lecture_id)
    if lecture.source_type == "demo":
        return FileResponse(DEMO_VIDEO, media_type="video/mp4")
    if lecture.source_type != "upload" or not lecture.file_name:
        raise HTTPException(404, "This lecture has no uploaded video")
    path = _state(request).settings.data_dir / "uploads" / lecture.file_name
    if not path.exists():
        raise HTTPException(404, "Video file is missing")
    return FileResponse(path, media_type=ALLOWED_VIDEO_TYPES.get(path.suffix, "video/mp4"))
