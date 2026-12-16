"""
Analyzes lectures with Google's Gemini API.

YouTube links are passed straight to Gemini, which supports public YouTube URLs
officially; nothing is downloaded or scraped. Uploaded files go through Gemini's
File API.
"""
import time
from collections.abc import Iterator

from google import genai
from google.genai import errors, types

from app.core.chat import ChatMessage
from app.core.models import LectureAnalysis, Transcript, TranscriptChunk

from .base import FileSource, Source, YouTubeSource
from .prompt import PROMPT, TRANSCRIPT_PROMPT

FILE_READY_TIMEOUT = 600  # seconds to wait for Gemini to process an upload
# When Google says the model is busy (HTTP 5xx), wait and try again before giving up.
RETRY_DELAYS = (1.5, 4.0)
# Give up on a request instead of waiting forever (milliseconds).
CHAT_TIMEOUT_MS = 60_000
ANALYSIS_TIMEOUT_MS = 15 * 60_000


def is_temporary(exc: Exception) -> bool:
    """Google-side problems that usually pass in seconds: overloaded (503), internal errors (500), timeouts (504)."""
    return isinstance(exc, errors.ServerError)


class GeminiProvider:
    def __init__(self, api_key: str, model: str, chat_model: str | None = None,
                 fallback_model: str | None = None, sleep=time.sleep):
        self.client = genai.Client(api_key=api_key)
        self.model = model
        self.chat_model = chat_model or model
        # Optional second model to use when the main one is overloaded.
        self.fallback_model = fallback_model
        self._sleep = sleep  # replaceable in tests so retries don't actually wait
        # Chat answers don't need long "thinking": a low thinking level makes replies start much sooner.
        # If a model doesn't accept the setting, we switch it off automatically (see chat_stream).
        self._fast_thinking = True
        self._uploaded: dict[str, types.Part] = {}  # so a file is uploaded once, not once per request

    def _video(self, source: Source) -> types.Part:
        if isinstance(source, YouTubeSource):
            return types.Part(file_data=types.FileData(file_uri=source.url))
        key = str(source.path)
        if key not in self._uploaded:
            self._uploaded[key] = self._upload(source)
        return self._uploaded[key]

    def analyze(self, source: Source) -> LectureAnalysis:
        video = self._video(source)
        response = self._generate(
            contents=types.Content(role="user", parts=[video, types.Part(text=PROMPT)]),
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=LectureAnalysis,
                # Low resolution keeps long lectures within limits; lecture content is mostly speech and slides.
                media_resolution=types.MediaResolution.MEDIA_RESOLUTION_LOW,
                temperature=0.2,
                http_options=types.HttpOptions(timeout=ANALYSIS_TIMEOUT_MS),
            ),
        )
        if response.parsed is None:
            raise RuntimeError("Gemini did not return a usable analysis")
        return response.parsed  # type: ignore[return-value]

    def transcribe(self, source: Source) -> list[TranscriptChunk]:
        """A separate request from analyze(), so a very long transcript can never break the main analysis."""
        response = self._generate(
            contents=types.Content(role="user", parts=[self._video(source), types.Part(text=TRANSCRIPT_PROMPT)]),
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=Transcript,
                media_resolution=types.MediaResolution.MEDIA_RESOLUTION_LOW,
                temperature=0.0,
                http_options=types.HttpOptions(timeout=ANALYSIS_TIMEOUT_MS),
            ),
        )
        if response.parsed is None:
            raise RuntimeError("Gemini did not return a transcript")
        return response.parsed.chunks  # type: ignore[union-attr]

    def _models_to_try(self, primary: str) -> list[str]:
        return [primary] + ([self.fallback_model] if self.fallback_model and self.fallback_model != primary else [])

    def _generate(self, contents, config):
        """generate_content with retries when Google is busy, then the fallback model if one is set."""
        last_error: Exception | None = None
        for model in self._models_to_try(self.model):
            for delay in (0.0, *RETRY_DELAYS):
                if delay:
                    self._sleep(delay)
                try:
                    return self.client.models.generate_content(model=model, contents=contents, config=config)
                except Exception as exc:
                    if not is_temporary(exc):
                        raise
                    last_error = exc
        raise last_error  # type: ignore[misc]

    def _chat_config(self, system: str) -> types.GenerateContentConfig:
        config = types.GenerateContentConfig(
            system_instruction=system, temperature=0.5, http_options=types.HttpOptions(timeout=CHAT_TIMEOUT_MS),
        )
        if self._fast_thinking:
            config.thinking_config = types.ThinkingConfig(thinking_level=types.ThinkingLevel.LOW)
        return config

    def chat_stream(self, system: str, messages: list[ChatMessage]) -> Iterator[str]:
        """Yields the answer piece by piece as Gemini writes it, so the student can start reading right away."""
        contents = [
            types.Content(role="user" if m.role == "user" else "model", parts=[types.Part(text=m.content)])
            for m in messages
        ]
        stream, first = self._open_stream(contents, system)
        if first is not None and first.text:
            yield first.text
        for chunk in stream:
            if chunk.text:
                yield chunk.text

    def _open_stream(self, contents, system):
        """
        Starts a streamed answer and returns (stream, first_piece). Retries while Google is busy,
        then tries the fallback model. Retrying is only safe here, before anything reaches the student.
        """
        last_error: Exception | None = None
        for model in self._models_to_try(self.chat_model):
            for delay in (0.0, *RETRY_DELAYS):
                if delay:
                    self._sleep(delay)
                try:
                    stream = self.client.models.generate_content_stream(
                        model=model, contents=contents, config=self._chat_config(system),
                    )
                    return stream, next(stream, None)  # the request is actually sent here
                except errors.ClientError as exc:
                    if self._fast_thinking and "think" in str(exc).lower():
                        self._fast_thinking = False  # this model doesn't accept the thinking setting
                        return self._open_stream(contents, system)
                    raise
                except Exception as exc:
                    if not is_temporary(exc):
                        raise
                    last_error = exc
        raise last_error  # type: ignore[misc]

    def chat(self, system: str, messages: list[ChatMessage]) -> str:
        answer = "".join(self.chat_stream(system, messages)).strip()
        return answer or "Sorry, I couldn't come up with an answer. Try rephrasing the question."

    def _upload(self, source: FileSource) -> types.Part:
        uploaded = self.client.files.upload(file=source.path, config={"mime_type": source.mime_type})
        deadline = time.time() + FILE_READY_TIMEOUT
        while uploaded.state and uploaded.state.name == "PROCESSING":
            if time.time() > deadline:
                raise TimeoutError("Gemini took too long to process the video")
            time.sleep(5)
            uploaded = self.client.files.get(name=uploaded.name)
        if uploaded.state and uploaded.state.name == "FAILED":
            raise RuntimeError("Gemini could not process this video")
        return types.Part(file_data=types.FileData(file_uri=uploaded.uri, mime_type=source.mime_type))
