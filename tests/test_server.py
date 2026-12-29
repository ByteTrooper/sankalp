"""The web app's routes, with Sarvam stubbed so no test touches the network."""
import pytest
from fastapi.testclient import TestClient

from sankalp import sarvam, server


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("SARVAM_API_KEY", "test-key")
    monkeypatch.setattr(server, "DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setattr(server, "AUDIO_DIR", tmp_path / "audio")
    monkeypatch.setattr(
        sarvam, "transcribe", lambda path, language="unknown": "నేను రోజూ నడుస్తాను"
    )
    monkeypatch.setattr(sarvam, "translate", lambda text, source, target: "I walk every day")
    monkeypatch.setattr(sarvam, "chat", lambda messages, model="sarvam-105b-conversations": "KEPT")
    monkeypatch.setattr(
        sarvam, "speak", lambda text, language_code="en-IN", speaker="shubh": b"RIFF-fake-wav"
    )
    with TestClient(server.app) as test_client:
        yield test_client


def test_index_serves_the_page(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "Sankalp" in response.text
    assert "Saaras" in response.text


def test_healthz_reports_the_evening_hour(client):
    body = client.get("/healthz").json()
    assert body["ok"] is True
    assert body["evening"] == "20:00"
    assert body["key_present"] is True


def test_resolution_arrives_as_speech_and_is_kept_in_english(client):
    response = client.post("/api/resolve", data={"language": "te-IN", "text": ""})
    assert response.status_code == 400

    response = client.post(
        "/api/resolve", data={"language": "te-IN", "text": "నేను రోజూ నడుస్తాను"}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["text"] == "I walk every day"
    assert body["heard"] == "నేను రోజూ నడుస్తాను"


def test_ringing_question_shows_up_in_state(client):
    created = client.post(
        "/api/resolve", data={"language": "te-IN", "text": "నేను రోజూ నడుస్తాను"}
    ).json()
    asked = client.post(f"/api/ask/{created['id']}").json()
    assert asked["question"] == "KEPT"
    assert asked["audio_url"].startswith("/api/audio/")

    state = client.get("/api/state").json()
    assert state["evening"] == "20:00"
    resolution = state["resolutions"][0]
    assert resolution["ringing"] is True
    assert resolution["text"] == "I walk every day"


def test_answer_is_judged_and_moves_the_streak(client):
    created = client.post(
        "/api/resolve", data={"language": "te-IN", "text": "నేను రోజూ నడుస్తాను"}
    ).json()
    checked = client.post(
        "/api/checkin", data={"resolution_id": created["id"], "text": "did it, walked to the park"}
    ).json()
    assert checked["answer"] == "did it, walked to the park"
    assert checked["kept"] is True
    assert checked["streak"] == 1
    assert checked["reply"] == "KEPT"

    state = client.get("/api/state").json()
    assert state["resolutions"][0]["ringing"] is False
    assert state["resolutions"][0]["kept_today"] is True
    assert state["resolutions"][0]["history"] == [{"day": server.now().date().isoformat(), "kept": True}]


def test_missing_audio_is_a_404(client):
    assert client.get("/api/audio/nope.wav").status_code == 404


def test_unknown_resolution_is_a_404(client):
    assert client.post("/api/ask/999").status_code == 404


def test_the_language_name_is_sent_to_the_model_not_the_code():
    assert server.language_name("te-IN") == "Telugu"
    assert server.language_name("ta-IN") == "Tamil"
    assert server.language_name("xx-YY") == "xx-YY"


def test_a_typed_resolution_does_not_get_answered_in_another_language(client):
    body = client.post(
        "/api/resolve", data={"language": "te-IN", "text": "I will read ten pages every night"}
    ).json()
    state = client.get("/api/state").json()
    assert body["text"] == "I will read ten pages every night"
    assert state["resolutions"][0]["language"] == "en-IN"


def test_the_reply_survives_a_reload(client):
    created = client.post(
        "/api/resolve", data={"language": "te-IN", "text": "నేను రోజూ నడుస్తాను"}
    ).json()
    client.post(f"/api/ask/{created['id']}")
    answered = client.post(
        "/api/checkin", data={"resolution_id": created["id"], "text": "నేను నడిచాను"}
    ).json()
    assert answered["reply"]

    card = client.get("/api/state").json()["resolutions"][0]
    assert card["answered_today"]
    assert card["reply_today"] == answered["reply"]
    assert card["question"]


def test_the_reply_audio_can_be_replayed_after_a_reload(client):
    created = client.post(
        "/api/resolve", data={"language": "te-IN", "text": "నేను రోజూ నడుస్తాను"}
    ).json()
    client.post(f"/api/ask/{created['id']}")
    client.post("/api/checkin", data={"resolution_id": created["id"], "text": "నేను నడిచాను"})

    card = client.get("/api/state").json()["resolutions"][0]
    assert card["reply_audio_url"].startswith("/api/audio/")
    assert client.get(card["reply_audio_url"]).status_code == 200
