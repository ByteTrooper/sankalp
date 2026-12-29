"""Sankalp's web app: say a resolution out loud, get rung every evening.

Everything the page shows comes from a real Sarvam call. Saaras transcribes the
resolution, Mayura puts it in English, Sarvam 105B writes the evening question
and the reply, and Bulbul speaks them. Nothing here is canned.

The evening call happens in the browser: the page plays the question in the
language you spoke and records your answer. There is no telephone leg, because
a real PSTN number needs a paid telephony account.
"""
from __future__ import annotations

import datetime as dt
import os
import sqlite3
import threading
import time
import uuid
from pathlib import Path
from zoneinfo import ZoneInfo

from contextlib import asynccontextmanager

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse

from . import sarvam, store

TZ = ZoneInfo(os.environ.get("SANKALP_TZ", "Asia/Kolkata"))
EVENING_HOUR = int(os.environ.get("SANKALP_EVENING_HOUR", "20"))
EVENING_MINUTE = int(os.environ.get("SANKALP_EVENING_MINUTE", "0"))
AUDIO_DIR = Path(os.environ.get("SANKALP_AUDIO_DIR", "/tmp/sankalp-audio"))
DB_PATH = os.environ.get("SANKALP_DB", "sankalp.db")
INDEX = Path(__file__).resolve().parent / "templates" / "index.html"

LANGUAGE_NAMES = {
    "te-IN": "Telugu",
    "hi-IN": "Hindi",
    "en-IN": "English",
    "ta-IN": "Tamil",
    "kn-IN": "Kannada",
    "ml-IN": "Malayalam",
    "mr-IN": "Marathi",
    "bn-IN": "Bengali",
}


def language_name(code: str) -> str:
    """The model is asked in a language name, not a code: given 'te-IN' it guessed Marathi."""
    return LANGUAGE_NAMES.get(code, code)


CALLS_SCHEMA = """
CREATE TABLE IF NOT EXISTS calls (
    resolution_id INTEGER NOT NULL,
    day TEXT NOT NULL,
    question TEXT NOT NULL,
    audio TEXT NOT NULL,
    PRIMARY KEY (resolution_id, day)
);
"""

@asynccontextmanager
async def lifespan(_: FastAPI):
    threading.Thread(target=_loop, daemon=True).start()
    yield


app = FastAPI(
    title="Sankalp",
    description="A resolution you say out loud, and a voice that asks about it every evening.",
    lifespan=lifespan,
)


def db() -> sqlite3.Connection:
    conn = store.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.executescript(CALLS_SCHEMA)
    return conn


def now() -> dt.datetime:
    return dt.datetime.now(TZ)


def _keep_upload(upload: UploadFile) -> str:
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    suffix = Path(upload.filename or "answer.wav").suffix or ".wav"
    path = AUDIO_DIR / f"in-{uuid.uuid4().hex}{suffix}"
    path.write_bytes(upload.file.read())
    return str(path)


def _store_audio(wav: bytes) -> str:
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    name = f"out-{uuid.uuid4().hex}.wav"
    (AUDIO_DIR / name).write_bytes(wav)
    return name


def _row(conn: sqlite3.Connection, resolution_id: int) -> sqlite3.Row:
    row = conn.execute(
        "SELECT id, text, language FROM resolutions WHERE id = ?", (resolution_id,)
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail=f"no resolution {resolution_id}")
    return row


def _question(conn: sqlite3.Connection, row: sqlite3.Row) -> str:
    """The one sentence Sankalp says when the person picks up."""
    s = store.summary(conn, row["id"])
    prompt = (
        "Write the one sentence you say when this person picks up the phone tonight. "
        f"Their resolution: {row['text']}. "
        f"Kept so far {s['kept']}, missed {s['missed']}, current streak {s['streak']} days. "
        f"Last answer: {s['last_answer'] or 'none yet'}. "
        f"Write it in {language_name(row['language'])}. "
        "It must ask how today went with that resolution, not what the resolution means. "
        "At most 25 words. No emoji, no quotes."
    )
    text = sarvam.chat(
        [
            {
                "role": "system",
                "content": "You are Sankalp, a warm voice that rings the same person every evening. You write short spoken sentences.",
            },
            {"role": "user", "content": prompt},
        ]
    )
    return text.strip().strip('"')


def _kept(answer: str, resolution: str) -> bool:
    verdict = sarvam.chat(
        [
            {
                "role": "system",
                "content": "You decide one thing from what a person said: did they keep the resolution today? Reply with one word, KEPT or MISSED.",
            },
            {"role": "user", "content": f"Resolution: {resolution}\nWhat they said: {answer}"},
        ]
    )
    return verdict.strip().upper().startswith("KEPT")


def _reply(answer: str, resolution: str, kept: bool, streak: int, language: str) -> str:
    text = sarvam.chat(
        [
            {
                "role": "system",
                "content": "You are Sankalp, a warm voice on the phone. One short spoken sentence back, no emoji, no quotes.",
            },
            {
                "role": "user",
                "content": (
                    f"Resolution: {resolution}\nThey said: {answer}\nKept today: {kept}\n"
                    f"Streak: {streak} days\nReply in {language_name(language)}. At most 20 words."
                ),
            },
        ]
    )
    return text.strip().strip('"')


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return INDEX.read_text(encoding="utf-8")


@app.get("/healthz")
def healthz() -> dict:
    return {
        "ok": True,
        "evening": f"{EVENING_HOUR:02d}:{EVENING_MINUTE:02d}",
        "timezone": str(TZ),
        "key_present": bool(os.environ.get("SARVAM_API_KEY", "").strip()),
    }


@app.get("/api/state")
def state() -> dict:
    conn = db()
    today = now().date().isoformat()
    resolutions = []
    for row in conn.execute(
        "SELECT id, text, language, created_on FROM resolutions ORDER BY id"
    ).fetchall():
        s = store.summary(conn, row["id"])
        call = conn.execute(
            "SELECT question, audio FROM calls WHERE resolution_id = ? AND day = ?",
            (row["id"], today),
        ).fetchone()
        answered = conn.execute(
            "SELECT answer, kept, reply, reply_audio FROM checkins WHERE resolution_id = ? AND day = ?",
            (row["id"], today),
        ).fetchone()
        history = conn.execute(
            "SELECT day, kept FROM checkins WHERE resolution_id = ? ORDER BY day DESC LIMIT 7",
            (row["id"],),
        ).fetchall()
        resolutions.append(
            {
                "id": row["id"],
                "text": row["text"],
                "language": row["language"],
                "created_on": row["created_on"],
                "kept": s["kept"],
                "missed": s["missed"],
                "streak": s["streak"],
                "last_answer": s["last_answer"],
                "ringing": bool(call) and answered is None,
                "question": call["question"] if call else None,
                "audio_url": f"/api/audio/{call['audio']}" if call else None,
                "answered_today": answered["answer"] if answered else None,
                "reply_today": answered["reply"] if answered else None,
                "reply_audio_url": (
                    f"/api/audio/{answered['reply_audio']}"
                    if answered and answered["reply_audio"]
                    else None
                ),
                "kept_today": bool(answered["kept"]) if answered else None,
                "history": [
                    {"day": h["day"], "kept": bool(h["kept"])} for h in reversed(history)
                ],
            }
        )
    return {
        "now": now().isoformat(timespec="seconds"),
        "evening": f"{EVENING_HOUR:02d}:{EVENING_MINUTE:02d}",
        "timezone": str(TZ),
        "resolutions": resolutions,
    }


@app.post("/api/resolve")
async def resolve(
    language: str = Form("te-IN"),
    text: str = Form(""),
    audio: UploadFile | None = File(None),
) -> dict:
    """Hear a resolution, put it in English, keep the language it was spoken in."""
    heard = ""
    if audio is not None and audio.filename:
        heard = sarvam.transcribe(_keep_upload(audio), language).strip()
    spoken = heard or text.strip()
    if not spoken:
        raise HTTPException(status_code=400, detail="no speech and no text arrived")
    if not heard and language != "en-IN" and spoken.isascii():
        # A typed resolution is not evidence of the language it was spoken in, and
        # an English sentence answered in Telugu is the first thing a new user trips on.
        language = "en-IN"
    english = (
        spoken
        if language.startswith("en")
        else sarvam.translate(spoken, language, "en-IN").strip()
    )
    conn = db()
    resolution_id = store.add_resolution(conn, english, language, now().date().isoformat())
    return {"id": resolution_id, "text": english, "heard": spoken}


@app.post("/api/ask/{resolution_id}")
def ask(resolution_id: int) -> dict:
    """Ring now: write and speak tonight's question. The scheduler calls this at the evening hour."""
    conn = db()
    row = _row(conn, resolution_id)
    question = _question(conn, row)
    name = _store_audio(sarvam.speak(question, row["language"]))
    conn.execute(
        "INSERT OR REPLACE INTO calls (resolution_id, day, question, audio) VALUES (?, ?, ?, ?)",
        (resolution_id, now().date().isoformat(), question, name),
    )
    conn.commit()
    return {"question": question, "audio_url": f"/api/audio/{name}"}


@app.post("/api/checkin")
async def checkin(
    resolution_id: int = Form(...),
    text: str = Form(""),
    audio: UploadFile | None = File(None),
) -> dict:
    conn = db()
    row = _row(conn, resolution_id)
    answer = ""
    if audio is not None and audio.filename:
        answer = sarvam.transcribe(_keep_upload(audio), row["language"]).strip()
    answer = answer or text.strip()
    if not answer:
        raise HTTPException(status_code=400, detail="no answer arrived")
    kept = _kept(answer, row["text"])
    store.add_checkin(conn, resolution_id, answer, kept, now().date().isoformat())
    s = store.summary(conn, resolution_id)
    reply = _reply(answer, row["text"], kept, s["streak"], row["language"])
    name = _store_audio(sarvam.speak(reply, row["language"]))
    store.set_reply(conn, resolution_id, reply, audio=name)
    return {
        "answer": answer,
        "kept": kept,
        "reply": reply,
        "audio_url": f"/api/audio/{name}",
        "streak": s["streak"],
        "kept_total": s["kept"],
        "missed": s["missed"],
    }


@app.get("/api/audio/{name}")
def audio(name: str) -> FileResponse:
    path = AUDIO_DIR / Path(name).name
    if not path.is_file():
        raise HTTPException(status_code=404, detail="no such audio")
    return FileResponse(path, media_type="audio/wav")


def ring_due() -> int:
    """Write tonight's question for every resolution that is due and unanswered."""
    if not os.environ.get("SARVAM_API_KEY", "").strip():
        return 0
    current = now()
    if (current.hour, current.minute) < (EVENING_HOUR, EVENING_MINUTE):
        return 0
    today = current.date().isoformat()
    conn = db()
    written = 0
    for row in conn.execute("SELECT id FROM resolutions").fetchall():
        answered = conn.execute(
            "SELECT 1 FROM checkins WHERE resolution_id = ? AND day = ?", (row["id"], today)
        ).fetchone()
        asked = conn.execute(
            "SELECT 1 FROM calls WHERE resolution_id = ? AND day = ?", (row["id"], today)
        ).fetchone()
        if answered or asked:
            continue
        try:
            full = _row(conn, row["id"])
            question = _question(conn, full)
            name = _store_audio(sarvam.speak(question, full["language"]))
            conn.execute(
                "INSERT OR IGNORE INTO calls (resolution_id, day, question, audio) VALUES (?, ?, ?, ?)",
                (row["id"], today, question, name),
            )
            conn.commit()
            written += 1
        except Exception as exc:  # keep one bad resolution from stopping the rest
            print(f"ring {row['id']} failed: {exc}", flush=True)
    return written


def _loop() -> None:
    while True:
        try:
            ring_due()
        except Exception as exc:
            print(f"scheduler error: {exc}", flush=True)
        time.sleep(30)
