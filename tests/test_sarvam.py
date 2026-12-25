import pytest

from sankalp import sarvam


def test_missing_key_is_reported_not_crashed(monkeypatch):
    monkeypatch.delenv("SARVAM_API_KEY", raising=False)
    with pytest.raises(sarvam.SarvamError):
        sarvam.chat([{"role": "user", "content": "hi"}])


def test_key_is_read_from_the_environment(monkeypatch):
    monkeypatch.setenv("SARVAM_API_KEY", "test-key")
    assert sarvam._key() == "test-key"


def test_dry_run_describes_the_request_without_a_key(monkeypatch):
    monkeypatch.delenv("SARVAM_API_KEY", raising=False)
    monkeypatch.setenv("SANKALP_DRY_RUN", "1")
    described = sarvam.translate("walk 5 km", "auto", "te-IN")
    assert "https://api.sarvam.ai/translate" in described
    assert "api-subscription-key" in described
    assert "walk 5 km" in described


def test_dry_run_covers_all_four_calls(monkeypatch, tmp_path):
    monkeypatch.delenv("SARVAM_API_KEY", raising=False)
    monkeypatch.setenv("SANKALP_DRY_RUN", "1")
    audio = tmp_path / "answer.wav"
    audio.write_bytes(b"RIFF")
    assert "/speech-to-text" in sarvam.transcribe(str(audio), "te-IN")
    assert "/text-to-speech" in sarvam.speak("hello", "te-IN").decode()
    assert "/v2/chat/completions" in sarvam.chat([{"role": "user", "content": "hi"}])
