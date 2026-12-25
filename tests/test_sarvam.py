import pytest

from sankalp import sarvam


def test_missing_key_is_reported_not_crashed(monkeypatch):
    monkeypatch.delenv("SARVAM_API_KEY", raising=False)
    with pytest.raises(sarvam.SarvamError):
        sarvam.chat([{"role": "user", "content": "hi"}])


def test_key_is_read_from_the_environment(monkeypatch):
    monkeypatch.setenv("SARVAM_API_KEY", "test-key")
    assert sarvam._key() == "test-key"
