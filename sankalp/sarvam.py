"""Thin client for the Sarvam AI endpoints Sankalp uses.

Every function reads the key from SARVAM_API_KEY. Nothing here writes the key
anywhere, and no test in this repository calls the network.
"""
from __future__ import annotations

import json
import os
import urllib.request
import uuid

BASE = "https://api.sarvam.ai"


class SarvamError(RuntimeError):
    """Raised when the API answers with a non-2xx status."""


def _dry_run() -> bool:
    """True when SANKALP_DRY_RUN is set: build the request, send nothing."""
    return os.environ.get("SANKALP_DRY_RUN", "").strip() not in ("", "0", "false")


def describe_request(path: str, payload: dict | None = None, multipart: dict | None = None) -> dict:
    """The request a call would make, with the key never included.

    This is what `SANKALP_DRY_RUN=1` prints, and what the tests assert against,
    so the shapes are checked without a key and without the network.
    """
    described = {
        "method": "POST",
        "url": BASE + path,
        "headers": {"api-subscription-key": "<redacted>", "Content-Type": "application/json"},
    }
    if payload is not None:
        described["json"] = payload
    if multipart is not None:
        described["headers"]["Content-Type"] = "multipart/form-data"
        described["form"] = multipart
    return described


def _key() -> str:
    key = os.environ.get("SARVAM_API_KEY", "").strip()
    if not key:
        raise SarvamError("SARVAM_API_KEY is not set")
    return key


def _post_json(path: str, payload: dict) -> dict:
    if _dry_run():
        return {"dry_run": describe_request(path, payload=payload)}
    body = json.dumps(payload).encode()
    req = urllib.request.Request(
        BASE + path,
        data=body,
        headers={"api-subscription-key": _key(), "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as exc:  # pragma: no cover - network path
        raise SarvamError(f"{path} returned {exc.code}: {exc.read()[:200]!r}") from exc


def _post_multipart(path: str, fields: dict, file_field: str, file_path: str) -> dict:
    if _dry_run():
        return {"dry_run": describe_request(path, multipart={**fields, file_field: os.path.basename(file_path)})}
    boundary = uuid.uuid4().hex
    parts = []
    for name, value in fields.items():
        parts.append(
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"{name}\"\r\n\r\n{value}\r\n".encode()
        )
    name = os.path.basename(file_path)
    parts.append(
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"{file_field}\"; filename=\"{name}\"\r\n"
        f"Content-Type: application/octet-stream\r\n\r\n".encode()
    )
    with open(file_path, "rb") as handle:
        parts.append(handle.read())
    parts.append(f"\r\n--{boundary}--\r\n".encode())
    req = urllib.request.Request(
        BASE + path,
        data=b"".join(parts),
        headers={
            "api-subscription-key": _key(),
            "Content-Type": f"multipart/form-data; boundary={boundary}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as exc:  # pragma: no cover - network path
        raise SarvamError(f"{path} returned {exc.code}: {exc.read()[:200]!r}") from exc


def transcribe(audio_path: str, language_code: str = "unknown") -> str:
    """Speech to text with Saaras. Returns the transcript."""
    data = _post_multipart(
        "/speech-to-text",
        {"model": "saaras:v4", "language_code": language_code},
        "file",
        audio_path,
    )
    if "dry_run" in data:
        return str(data["dry_run"])
    return data.get("transcript", "")


def speak(text: str, language_code: str = "en-IN", speaker: str = "shubh") -> bytes:
    """Text to speech with Bulbul. Returns WAV bytes."""
    data = _post_json(
        "/text-to-speech",
        {
            "text": text,
            "language_code": language_code,
            "speaker": speaker,
            "model": "bulbul:v3",
            "speech_sample_rate": 16000,
        },
    )
    if "dry_run" in data:
        return str(data["dry_run"]).encode()
    import base64

    audios = data.get("audios") or []
    if not audios:
        raise SarvamError("text-to-speech returned no audio")
    return base64.b64decode(audios[0])


def translate(text: str, source: str, target: str) -> str:
    """Translate with Mayura. `source` may be 'auto'."""
    data = _post_json(
        "/translate",
        {
            "input": text,
            "source_language_code": source,
            "target_language_code": target,
            "model": "mayura:v1",
        },
    )
    if "dry_run" in data:
        return str(data["dry_run"])
    return data.get("translated_text", "")


def chat(messages: list[dict], model: str = "sarvam-105b-conversations") -> str:
    """One chat completion. Returns the assistant text."""
    data = _post_json("/v2/chat/completions", {"model": model, "messages": messages})
    if "dry_run" in data:
        return str(data["dry_run"])
    try:
        return data["choices"][0]["message"]["content"]
    except (KeyError, IndexError) as exc:
        raise SarvamError(f"unexpected chat response: {data}") from exc
