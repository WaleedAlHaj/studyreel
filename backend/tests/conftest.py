import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.demo.lecture import DEMO_ANALYSIS
from app.main import create_app
from app.providers.demo import DemoProvider


@pytest.fixture
def analysis():
    return DEMO_ANALYSIS.model_copy(deep=True)


def make_client(tmp_path, provider=DemoProvider(), max_upload_mb=5, **public):
    settings = Settings(gemini_api_key=None, gemini_model="test", data_dir=tmp_path, max_upload_mb=max_upload_mb, **public)
    return TestClient(create_app(settings, provider=provider))


@pytest.fixture
def client(tmp_path):
    return make_client(tmp_path)
