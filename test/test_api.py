
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_endpoint():
    response = client.get("/health")

    assert response.status_code == 200

    data = response.json()
    assert data["status"] == "ok"
    assert "quiz" in data["modules"]


def test_poster_models_endpoint():
    response = client.get("/api/v1/poster/models")

    assert response.status_code == 200

    data = response.json()
    assert "allowed_profiles" in data
    assert "profiles" in data


def test_email_template_config_endpoint():
    response = client.get("/api/v1/email-template/config")

    assert response.status_code == 200

    data = response.json()
    assert "scenarios" in data
    assert "tones" in data
    assert "languages" in data
    assert "design_styles" in data
