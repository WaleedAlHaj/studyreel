"""Gemini sometimes answers "503 UNAVAILABLE: high demand". The app should retry, then fall back, then explain."""
from unittest import mock

import pytest
from google.genai import errors

from app.core.chat import ChatMessage
from app.core.errors import friendly_ai_error
from app.providers.gemini import GeminiProvider

BUSY = {"error": {"code": 503, "message": "This model is currently experiencing high demand.", "status": "UNAVAILABLE"}}
QUESTION = [ChatMessage(role="user", content="q")]


class Chunk:
    def __init__(self, text):
        self.text = text


def failing_stream(exc):
    def gen():
        raise exc
        yield
    return gen()


def provider(**kwargs):
    sleeps = []
    p = GeminiProvider(api_key="k", model="main", sleep=sleeps.append, **kwargs)
    return p, sleeps


def test_chat_retries_when_gemini_is_busy_and_then_succeeds():
    p, sleeps = provider()
    attempts = []

    def fake(model, contents, config):
        attempts.append(model)
        return failing_stream(errors.ServerError(503, BUSY)) if len(attempts) < 3 else iter([Chunk("ok")])

    with mock.patch.object(p.client.models, "generate_content_stream", side_effect=fake):
        assert p.chat("S", QUESTION) == "ok"
    assert attempts == ["main", "main", "main"]
    assert sleeps == [1.5, 4.0]  # waits a little longer each time


def test_chat_switches_to_the_fallback_model_when_the_main_one_stays_busy():
    p, _ = provider(fallback_model="backup")
    attempts = []

    def fake(model, contents, config):
        attempts.append(model)
        return failing_stream(errors.ServerError(503, BUSY)) if model == "main" else iter([Chunk("from backup")])

    with mock.patch.object(p.client.models, "generate_content_stream", side_effect=fake):
        assert p.chat("S", QUESTION) == "from backup"
    assert attempts == ["main", "main", "main", "backup"]


def test_chat_gives_up_after_retrying_and_reports_the_busy_error():
    p, sleeps = provider()
    with mock.patch.object(p.client.models, "generate_content_stream",
                           side_effect=lambda model, contents, config: failing_stream(errors.ServerError(503, BUSY))):
        with pytest.raises(errors.ServerError):
            p.chat("S", QUESTION)
    assert len(sleeps) == 2


def test_mistakes_on_our_side_are_not_retried():
    p, sleeps = provider()
    bad_key = errors.ClientError(400, {"error": {"code": 400, "message": "API key not valid.", "status": "INVALID_ARGUMENT"}})
    with mock.patch.object(p.client.models, "generate_content_stream",
                           side_effect=lambda model, contents, config: failing_stream(bad_key)):
        with pytest.raises(errors.ClientError):
            p.chat("S", QUESTION)
    assert sleeps == []


def test_lecture_analysis_also_retries_when_busy():
    p, sleeps = provider()
    calls = []

    def fake(model, contents, config):
        calls.append(model)
        if len(calls) == 1:
            raise errors.ServerError(503, BUSY)
        return "response"

    with mock.patch.object(p.client.models, "generate_content", side_effect=fake):
        assert p._generate(contents="c", config=None) == "response"
    assert sleeps == [1.5]


@pytest.mark.parametrize("exc, expected", [
    (errors.ServerError(503, BUSY), "overloaded"),
    (errors.ClientError(429, {"error": {"code": 429, "message": "Resource exhausted", "status": "RESOURCE_EXHAUSTED"}}), "usage limit"),
    (errors.ClientError(400, {"error": {"code": 400, "message": "API key not valid.", "status": "INVALID_ARGUMENT"}}), "API key"),
    (RuntimeError("something odd"), "something odd"),
])
def test_errors_become_plain_english(exc, expected):
    assert expected in friendly_ai_error(exc)
