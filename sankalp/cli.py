"""Sankalp command line: add a resolution, check in, read the streak, speak it."""
from __future__ import annotations

import argparse
import sys

from . import sarvam, store


def cmd_add(args: argparse.Namespace) -> int:
    conn = store.connect(args.db)
    rid = store.add_resolution(conn, args.text, args.language)
    print(f"resolution {rid} saved in {args.language}: {args.text}")
    return 0


def cmd_checkin(args: argparse.Namespace) -> int:
    conn = store.connect(args.db)
    kept = args.answer.strip().lower() not in {"no", "n", "nope", "skip", "didn't", "did not"}
    store.add_checkin(conn, args.resolution, args.answer, kept, args.day)
    print(f"check-in saved for resolution {args.resolution}: kept={kept}")
    return 0


def cmd_summary(args: argparse.Namespace) -> int:
    conn = store.connect(args.db)
    data = store.summary(conn, args.resolution)
    print(
        f"resolution {data['resolution_id']}: {data['kept']} kept, "
        f"{data['missed']} missed, streak {data['streak']}"
    )
    if data["last_answer"]:
        print(f"last answer: {data['last_answer']}")
    return 0


def cmd_ask(args: argparse.Namespace) -> int:
    """One follow-up question from Sarvam 105B, in the resolution's language."""
    conn = store.connect(args.db)
    data = store.summary(conn, args.resolution)
    row = conn.execute(
        "SELECT text, language FROM resolutions WHERE id = ?", (args.resolution,)
    ).fetchone()
    if not row:
        print(f"no resolution {args.resolution}", file=sys.stderr)
        return 1
    text, language = row
    messages = [
        {
            "role": "system",
            "content": (
                "You are a warm, brief accountability partner. Ask one question, "
                f"in {language}, about today's progress on the user's resolution. "
                "No greeting, no summary, at most 25 words."
            ),
        },
        {
            "role": "user",
            "content": f"Resolution: {text}. Streak: {data['streak']} days. Last answer: {data['last_answer']}",
        },
    ]
    print(sarvam.chat(messages))
    return 0


def cmd_say(args: argparse.Namespace) -> int:
    audio = sarvam.speak(args.text, args.language, args.speaker)
    if sarvam._dry_run():
        print(audio.decode())
        return 0
    with open(args.out, "wb") as handle:
        handle.write(audio)
    print(f"wrote {len(audio)} bytes to {args.out}")
    return 0


def cmd_hear(args: argparse.Namespace) -> int:
    print(sarvam.transcribe(args.file, args.language))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="sankalp", description=__doc__)
    parser.add_argument("--db", default=None, help="sqlite file (default $SANKALP_DB or sankalp.db)")
    sub = parser.add_subparsers(dest="command", required=True)

    add = sub.add_parser("add", help="record a resolution")
    add.add_argument("text")
    add.add_argument("--language", default="en-IN")
    add.set_defaults(func=cmd_add)

    checkin = sub.add_parser("checkin", help="record today's answer")
    checkin.add_argument("resolution", type=int)
    checkin.add_argument("answer")
    checkin.add_argument("--day", default=None)
    checkin.set_defaults(func=cmd_checkin)

    summary = sub.add_parser("summary", help="print the streak")
    summary.add_argument("resolution", type=int)
    summary.set_defaults(func=cmd_summary)

    ask = sub.add_parser("ask", help="one follow-up question from Sarvam 105B")
    ask.add_argument("resolution", type=int)
    ask.set_defaults(func=cmd_ask)

    say = sub.add_parser("say", help="speak text with Bulbul into a wav file")
    say.add_argument("text")
    say.add_argument("--language", default="en-IN")
    say.add_argument("--speaker", default="shubh")
    say.add_argument("--out", default="out.wav")
    say.set_defaults(func=cmd_say)

    hear = sub.add_parser("hear", help="transcribe an audio file with Saaras")
    hear.add_argument("file")
    hear.add_argument("--language", default="unknown")
    hear.set_defaults(func=cmd_hear)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
