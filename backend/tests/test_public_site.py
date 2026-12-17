"""Rules for the public website: private lectures per visitor, daily limits, chat switched off."""
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from tests.conftest import make_client

YOUTUBE = {"url": "https://youtu.be/dQw4w9WgXcQ"}


def second_visitor(client: TestClient) -> TestClient:
    """Another browser on the same server: same app, separate cookies."""
    return TestClient(client.app)


def test_each_visitor_only_sees_their_own_lectures(tmp_path):
    alice = make_client(tmp_path)
    bob = second_visitor(alice)
    lecture_id = alice.post("/api/lectures/youtube", json=YOUTUBE).json()["id"]

    assert [l["id"] for l in alice.get("/api/lectures").json()] == [lecture_id]
    assert bob.get("/api/lectures").json() == []
    assert bob.get(f"/api/lectures/{lecture_id}").status_code == 404
    assert bob.post(f"/api/lectures/{lecture_id}/quiz", json={"answers": {}}).status_code == 404
    assert alice.get(f"/api/lectures/{lecture_id}").status_code == 200


def test_a_made_up_cookie_gets_replaced(tmp_path):
    client = make_client(tmp_path)
    client.cookies.set("studyreel_visitor", "../../not-an-id")
    res = client.get("/api/config")
    assert len(res.cookies["studyreel_visitor"]) == 32


def test_visitor_daily_limit(tmp_path):
    client = make_client(tmp_path, visitor_daily_limit=2)
    assert client.post("/api/lectures/youtube", json=YOUTUBE).status_code == 202
    assert client.post("/api/lectures/youtube", json=YOUTUBE).status_code == 202
    res = client.post("/api/lectures/youtube", json=YOUTUBE)
    assert res.status_code == 429
    assert "limit" in res.json()["detail"]
    # The sample lecture doesn't use the AI, so it never counts.
    assert client.post("/api/lectures/demo").status_code == 201


def test_clearing_cookies_does_not_reset_the_visitor_limit(tmp_path):
    client = make_client(tmp_path, visitor_daily_limit=1, public_mode=True)
    headers = {"x-forwarded-for": "203.0.113.7"}
    assert client.post("/api/lectures/youtube", json=YOUTUBE, headers=headers).status_code == 202
    fresh_browser = second_visitor(client)
    assert fresh_browser.post("/api/lectures/youtube", json=YOUTUBE, headers=headers).status_code == 429
    other_person = second_visitor(client)
    assert other_person.post("/api/lectures/youtube", json=YOUTUBE,
                             headers={"x-forwarded-for": "198.51.100.2"}).status_code == 202


def test_daily_limit_for_everyone(tmp_path):
    alice = make_client(tmp_path, daily_limit=1)
    bob = second_visitor(alice)
    assert alice.post("/api/lectures/youtube", json=YOUTUBE).status_code == 202
    res = bob.post("/api/lectures/youtube", json=YOUTUBE)
    assert res.status_code == 429
    assert "today" in res.json()["detail"]


def test_limit_is_checked_before_an_upload_is_saved(tmp_path):
    client = make_client(tmp_path, visitor_daily_limit=1)
    assert client.post("/api/lectures/youtube", json=YOUTUBE).status_code == 202
    res = client.post("/api/lectures/upload", files={"file": ("lecture.mp4", b"x" * 1000, "video/mp4")})
    assert res.status_code == 429
    assert not (tmp_path / "uploads").exists() or not any((tmp_path / "uploads").iterdir())


def test_chat_can_be_switched_off(tmp_path):
    client = make_client(tmp_path, chat_enabled=False)
    assert client.get("/api/config").json()["chat_enabled"] is False
    lecture_id = client.post("/api/lectures/demo").json()["id"]
    question = {"messages": [{"role": "user", "content": "What is recursion?"}]}
    res = client.post(f"/api/lectures/{lecture_id}/chat", json=question)
    assert res.status_code == 403
    assert "coming soon" in res.json()["detail"]
    assert client.post(f"/api/lectures/{lecture_id}/chat/stream", json=question).status_code == 403


def test_no_transcript_request_when_chat_is_off(tmp_path):
    from app.providers.demo import DemoProvider

    class CountingProvider(DemoProvider):
        transcribed = 0

        def transcribe(self, source):
            CountingProvider.transcribed += 1
            return super().transcribe(source)

    client = make_client(tmp_path, provider=CountingProvider(), chat_enabled=False)
    lecture_id = client.post("/api/lectures/youtube", json=YOUTUBE).json()["id"]
    assert client.get(f"/api/lectures/{lecture_id}").json()["status"] == "ready"
    assert CountingProvider.transcribed == 0


def test_serves_the_website_from_the_same_server(tmp_path):
    site = tmp_path / "site"
    site.mkdir()
    (site / "index.html").write_text("<h1>StudyReel</h1>")
    settings = Settings(gemini_api_key=None, gemini_model="test", data_dir=tmp_path / "data", max_upload_mb=5,
                        frontend_dir=site)
    client = TestClient(create_app(settings))
    assert "StudyReel" in client.get("/").text
    assert client.get("/api/config").status_code == 200


def test_lectures_older_than_a_day_stop_counting(tmp_path):
    from datetime import datetime, timedelta, timezone

    from app.db import Lecture, session

    client = make_client(tmp_path, visitor_daily_limit=1)
    lecture_id = client.post("/api/lectures/youtube", json=YOUTUBE).json()["id"]
    assert client.post("/api/lectures/youtube", json=YOUTUBE).status_code == 429
    with session(client.app.state.engine) as s:
        lecture = s.get(Lecture, lecture_id)
        lecture.created_at = datetime.now(timezone.utc) - timedelta(hours=25)
        s.add(lecture)
        s.commit()
    assert client.post("/api/lectures/youtube", json=YOUTUBE).status_code == 202
