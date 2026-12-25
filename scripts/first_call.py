"""One real round trip through all four Sarvam calls, recorded for the repo.

Run by .github/workflows/first-call.yml with SARVAM_API_KEY from the repository
secret. It writes docs/first-call.md with what actually came back, and never
prints or stores the key.
"""
from __future__ import annotations

import os
from datetime import datetime, timezone

from sankalp import sarvam

TELUGU = "నేను రోజూ ఐదు కిలోమీటర్లు నడుస్తాను."
ENGLISH_QUESTION = "How did the walk go today?"


def main() -> int:
    lines = [
        "# First live call",
        "",
        f"Recorded {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')} by "
        "`.github/workflows/first-call.yml`, one run of each Sarvam call.",
        "",
    ]

    translated = sarvam.translate(TELUGU, "te-IN", "en-IN")
    lines += ["## Translate (Mayura, te-IN to en-IN)", "", f"- input: `{TELUGU}`", f"- output: `{translated}`", ""]

    audio = sarvam.speak(ENGLISH_QUESTION, "en-IN", "shubh")
    with open("question.wav", "wb") as handle:
        handle.write(audio)
    lines += ["## Text to speech (Bulbul, en-IN, shubh)", "", f"- asked: `{ENGLISH_QUESTION}`", f"- audio: {len(audio)} bytes of WAV", ""]

    transcript = sarvam.transcribe("question.wav", "en-IN")
    lines += ["## Speech to text (Saaras, en-IN)", "", f"- heard: `{transcript}`", ""]

    reply = sarvam.chat(
        [
            {"role": "system", "content": "You are a brief accountability partner. One question, at most 20 words."},
            {"role": "user", "content": f"Resolution: walk 5 km daily. Yesterday: walked. Today: not yet."},
        ]
    )
    lines += ["## Chat (Sarvam 105B)", "", f"- reply: `{reply}`", ""]

    os.makedirs("docs", exist_ok=True)
    with open("docs/first-call.md", "w") as handle:
        handle.write("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
