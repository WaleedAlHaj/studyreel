from tests.conftest import make_client


class FailingProvider:
    def analyze(self, source):
        raise RuntimeError("API key not valid. Please pass a valid API key.")


class BrokenOutputProvider:
    """Returns AI output with problems that validation must clean up."""
    def analyze(self, source):
        from app.demo.lecture import DEMO_ANALYSIS
        a = DEMO_ANALYSIS.model_copy(deep=True)
        a.sections[-1] = a.sections[-1].model_copy(update={"end": 99999})
        return a


def test_demo_lecture_works_without_an_api_key(client):
    lecture_id = client.post("/api/lectures/demo").json()["id"]
    data = client.get(f"/api/lectures/{lecture_id}").json()
    assert data["status"] == "ready"
    assert data["source"]["video_url"] == f"/api/lectures/{lecture_id}/video"
    assert data["radar"]["ranking"]
    assert data["analysis"]["sections"]


def test_quiz_answers_are_not_sent_to_the_browser(client):
    lecture_id = client.post("/api/lectures/demo").json()["id"]
    quiz = client.get(f"/api/lectures/{lecture_id}").json()["analysis"]["quiz"]
    assert all("answer_index" not in q and "explanation" not in q for q in quiz)


def test_submitting_a_quiz_returns_score_and_rewatch_reel(client, analysis):
    lecture_id = client.post("/api/lectures/demo").json()["id"]
    answers = {q.id: q.answer_index for q in analysis.quiz}
    answers["q4"] = (answers["q4"] + 1) % 4  # get one wrong
    result = client.post(f"/api/lectures/{lecture_id}/quiz", json={"answers": answers}).json()
    assert result["score"] == result["total"] - 1
    assert result["missed_ids"] == ["q4"]
    assert result["reel"]["clips"]
    assert result["answers"]["q4"]["explanation"]


def test_youtube_link_is_analyzed_in_the_background(client):
    res = client.post("/api/lectures/youtube", json={"url": "https://youtu.be/dQw4w9WgXcQ"})
    assert res.status_code == 202
    data = client.get(f"/api/lectures/{res.json()['id']}").json()
    assert data["status"] == "ready"  # TestClient runs background tasks before returning
    assert data["source"]["youtube_id"] == "dQw4w9WgXcQ"


def test_rejects_links_that_are_not_youtube(client):
    res = client.post("/api/lectures/youtube", json={"url": "https://example.com/video"})
    assert res.status_code == 422


def test_without_an_api_key_real_lectures_explain_what_to_do(tmp_path):
    client = make_client(tmp_path, provider=None)
    res = client.post("/api/lectures/youtube", json={"url": "https://youtu.be/dQw4w9WgXcQ"})
    assert res.status_code == 503
    assert "GEMINI_API_KEY" in res.json()["detail"]
    assert client.get("/api/config").json() == {"ai_enabled": False}


def test_failed_analysis_shows_a_helpful_error(tmp_path):
    client = make_client(tmp_path, provider=FailingProvider())
    lecture_id = client.post("/api/lectures/youtube", json={"url": "https://youtu.be/dQw4w9WgXcQ"}).json()["id"]
    data = client.get(f"/api/lectures/{lecture_id}").json()
    assert data["status"] == "failed"
    assert "API key" in data["error"]


def test_ai_output_is_validated_before_saving(tmp_path):
    client = make_client(tmp_path, provider=BrokenOutputProvider())
    lecture_id = client.post("/api/lectures/youtube", json={"url": "https://youtu.be/dQw4w9WgXcQ"}).json()["id"]
    sections = client.get(f"/api/lectures/{lecture_id}").json()["analysis"]["sections"]
    assert sections[-1]["end"] == 1800


def test_upload_rejects_non_video_files(client):
    res = client.post("/api/lectures/upload", files={"file": ("notes.pdf", b"%PDF", "application/pdf")})
    assert res.status_code == 415


def test_upload_rejects_files_over_the_size_limit(tmp_path):
    client = make_client(tmp_path, max_upload_mb=1)
    big = b"0" * (1024 * 1024 + 10)
    res = client.post("/api/lectures/upload", files={"file": ("lecture.mp4", big, "video/mp4")})
    assert res.status_code == 413
    assert not any((tmp_path / "uploads").iterdir())  # the partial file was cleaned up


def test_upload_is_stored_under_a_safe_name_and_streamed_back(tmp_path):
    client = make_client(tmp_path)
    res = client.post("/api/lectures/upload", files={"file": ("../../evil name.mp4", b"fake video bytes", "video/mp4")})
    assert res.status_code == 202
    stored = list((tmp_path / "uploads").iterdir())
    assert len(stored) == 1 and stored[0].name != "evil name.mp4"
    video = client.get(f"/api/lectures/{res.json()['id']}/video")
    assert video.content == b"fake video bytes"


def test_video_supports_seeking_with_range_requests(client):
    lecture_id = client.post("/api/lectures/demo").json()["id"]
    res = client.get(f"/api/lectures/{lecture_id}/video", headers={"Range": "bytes=0-99"})
    assert res.status_code == 206
    assert len(res.content) == 100


def test_unknown_lecture_is_404(client):
    assert client.get("/api/lectures/999").status_code == 404


def test_saved_analysis_round_trips(client, analysis):
    lecture_id = client.post("/api/lectures/demo").json()["id"]
    data = client.get(f"/api/lectures/{lecture_id}").json()["analysis"]
    assert data["title"] == analysis.title
    assert len(data["quiz"]) == len(analysis.quiz)
