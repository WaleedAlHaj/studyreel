"""
Checks the request sent to Gemini without calling the real API: the network call is
replaced with a fake response. This caught a real bug: Gemini's schema format rejects
numeric constraints such as exclusiveMinimum.
"""
import json
from unittest import mock

from app.demo.lecture import DEMO_ANALYSIS
from app.providers.base import YouTubeSource
from app.providers.gemini import GeminiProvider


def fake_gemini(captured):
    def request(http_method, path, request_dict, http_options=None):
        captured["path"] = path
        captured["body"] = request_dict

        class Response:
            headers = {}
            body = json.dumps({"candidates": [{"content": {"role": "model", "parts": [
                {"text": DEMO_ANALYSIS.model_dump_json()}]}, "finishReason": "STOP"}]})
        return Response()
    return request


def test_youtube_request_is_well_formed_and_parsed():
    provider = GeminiProvider(api_key="test-key", model="gemini-test")
    captured = {}
    with mock.patch.object(provider.client.models._api_client, "request", side_effect=fake_gemini(captured)):
        result = provider.analyze(YouTubeSource("dQw4w9WgXcQ"))

    assert "gemini-test" in captured["path"]
    parts = captured["body"]["contents"][0]["parts"]
    file_data = parts[0]["fileData"]
    # The SDK may send either spelling; Google's API accepts both.
    assert (file_data.get("fileUri") or file_data.get("file_uri")) == "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
    assert "SECONDS" in parts[1]["text"]
    config = captured["body"]["generationConfig"]
    assert config["responseMimeType"] == "application/json"
    assert config["mediaResolution"] == "MEDIA_RESOLUTION_LOW"
    assert result.title == DEMO_ANALYSIS.title
    assert len(result.quiz) == len(DEMO_ANALYSIS.quiz)


class FakeChunk:
    def __init__(self, text):
        self.text = text


def test_chat_streams_with_system_instruction_roles_and_fast_thinking():
    from app.core.chat import ChatMessage

    provider = GeminiProvider(api_key="test-key", model="gemini-analysis", chat_model="gemini-chat")
    calls = []

    def fake_stream(model, contents, config):
        calls.append((model, contents, config))
        return iter([FakeChunk("Answer "), FakeChunk(""), FakeChunk("[1:00]")])

    with mock.patch.object(provider.client.models, "generate_content_stream", side_effect=fake_stream):
        pieces = list(provider.chat_stream("SYSTEM RULES", [
            ChatMessage(role="user", content="first"),
            ChatMessage(role="assistant", content="reply"),
            ChatMessage(role="user", content="second"),
        ]))

    assert pieces == ["Answer ", "[1:00]"]  # empty pieces are skipped
    model, contents, config = calls[0]
    assert model == "gemini-chat"           # chat can use its own (faster) model
    assert [c.role for c in contents] == ["user", "model", "user"]
    assert config.system_instruction == "SYSTEM RULES"
    assert config.thinking_config.thinking_level.name == "LOW"
    assert config.http_options.timeout == 60_000  # never waits forever for an answer


def test_chat_retries_without_thinking_setting_if_the_model_rejects_it():
    from google.genai import errors

    from app.core.chat import ChatMessage

    provider = GeminiProvider(api_key="test-key", model="m")
    configs = []

    def fake_stream(model, contents, config):
        configs.append(config)
        if config.thinking_config is not None:
            def failing():
                raise errors.ClientError(400, {"error": {"code": 400, "message": "Thinking level is not supported for this model.", "status": "INVALID_ARGUMENT"}})
                yield  # makes this a generator, like the real stream
            return failing()
        return iter([FakeChunk("ok")])

    with mock.patch.object(provider.client.models, "generate_content_stream", side_effect=fake_stream):
        assert provider.chat("S", [ChatMessage(role="user", content="q")]) == "ok"
        provider.chat("S", [ChatMessage(role="user", content="q")])

    assert configs[0].thinking_config is not None
    assert configs[1].thinking_config is None
    assert configs[2].thinking_config is None  # remembered: doesn't try the rejected setting again


def test_other_errors_are_not_retried():
    import pytest
    from google.genai import errors

    from app.core.chat import ChatMessage

    provider = GeminiProvider(api_key="bad", model="m")

    def fake_stream(model, contents, config):
        def failing():
            raise errors.ClientError(400, {"error": {"code": 400, "message": "API key not valid.", "status": "INVALID_ARGUMENT"}})
            yield
        return failing()

    with mock.patch.object(provider.client.models, "generate_content_stream", side_effect=fake_stream):
        with pytest.raises(errors.ClientError):
            provider.chat("S", [ChatMessage(role="user", content="q")])
