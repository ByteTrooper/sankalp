"""Local store for resolutions and check-ins, plus the streak rules."""
from __future__ import annotations

import os
import sqlite3
from datetime import date, timedelta

SCHEMA = """
CREATE TABLE IF NOT EXISTS resolutions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    text TEXT NOT NULL,
    language TEXT NOT NULL,
    created_on TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS checkins (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    resolution_id INTEGER NOT NULL REFERENCES resolutions(id),
    day TEXT NOT NULL,
    answer TEXT NOT NULL,
    kept INTEGER NOT NULL,
    reply TEXT,
    reply_audio TEXT
);
"""


def connect(path: str | None = None) -> sqlite3.Connection:
    path = path or os.environ.get("SANKALP_DB", "sankalp.db")
    conn = sqlite3.connect(path)
    conn.executescript(SCHEMA)
    _add_missing_columns(conn)
    return conn


def _add_missing_columns(conn: sqlite3.Connection) -> None:
    """Bring a database made before the reply column up to date, in place."""
    have = {row[1] for row in conn.execute("PRAGMA table_info(checkins)")}
    if "reply" not in have:
        conn.execute("ALTER TABLE checkins ADD COLUMN reply TEXT")
    if "reply_audio" not in have:
        conn.execute("ALTER TABLE checkins ADD COLUMN reply_audio TEXT")
    conn.commit()


def add_resolution(conn: sqlite3.Connection, text: str, language: str, on: str | None = None) -> int:
    on = on or date.today().isoformat()
    cur = conn.execute(
        "INSERT INTO resolutions (text, language, created_on) VALUES (?, ?, ?)",
        (text, language, on),
    )
    conn.commit()
    return int(cur.lastrowid)


def add_checkin(conn: sqlite3.Connection, resolution_id: int, answer: str, kept: bool, day: str | None = None) -> None:
    day = day or date.today().isoformat()
    conn.execute(
        "INSERT INTO checkins (resolution_id, day, answer, kept) VALUES (?, ?, ?, ?)",
        (resolution_id, day, answer, 1 if kept else 0),
    )
    conn.commit()


def set_reply(
    conn: sqlite3.Connection,
    resolution_id: int,
    reply: str,
    day: str | None = None,
    audio: str | None = None,
) -> None:
    """Keep what Sankalp said back, and the audio of it, so the exchange survives a reload."""
    day = day or date.today().isoformat()
    conn.execute(
        "UPDATE checkins SET reply = ?, reply_audio = ? WHERE resolution_id = ? AND day = ?",
        (reply, audio, resolution_id, day),
    )
    conn.commit()


def streak(days: list[str]) -> int:
    """Length of the run of consecutive days ending today or yesterday.

    A streak survives until a whole day is missed, which is why yesterday counts.
    """
    if not days:
        return 0
    unique = sorted({d for d in days})
    last = date.fromisoformat(unique[-1])
    today = date.today()
    if last not in (today, today - timedelta(days=1)):
        return 0
    run = 1
    for current in reversed(unique[:-1]):
        if date.fromisoformat(current) == last - timedelta(days=1):
            run += 1
            last = date.fromisoformat(current)
        else:
            break
    return run


def summary(conn: sqlite3.Connection, resolution_id: int) -> dict:
    rows = conn.execute(
        "SELECT day, kept, answer FROM checkins WHERE resolution_id = ? ORDER BY day",
        (resolution_id,),
    ).fetchall()
    kept_days = [r[0] for r in rows if r[1]]
    return {
        "resolution_id": resolution_id,
        "checkins": len(rows),
        "kept": len(kept_days),
        "missed": len(rows) - len(kept_days),
        "streak": streak(kept_days),
        "last_answer": rows[-1][2] if rows else None,
    }
