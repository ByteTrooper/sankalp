# Sankalp

**A resolution you say out loud, and a voice that asks you about it every evening.**

Most resolution apps are a checkbox you lie to. Sankalp is a phone call: you tell it your resolution in your own language, it remembers it, and then it rings you each evening and asks how it went. Your answer is speech, not a tap, and the streak is what you actually said.

Built for the Sarvam Year-End Hackathon, Dec 25-30 2026.

## What it uses from Sarvam

| Product | Model | What it does here |
| --- | --- | --- |
| Speech to text | `saaras:v4` | Hears the resolution and each evening's answer in Telugu, Hindi or English |
| Text to speech | `bulbul:v3` | Asks the evening question out loud, in the same language |
| Translate | `mayura:v1` | Moves a resolution between languages without losing the point |
| Chat | `sarvam-105b-conversations` | Writes the follow-up question from the streak and the last answer |

## What works today

| Piece | State |
| --- | --- |
| Store, streak rules, CLI | Working, 11 tests, no network |
| Sarvam client (speech in, speech out, translate, chat) | Written against the published API reference; needs `SARVAM_API_KEY` to run |
| Evening call loop | Next: the scheduler that rings at a set time |
| Web page with the streak | Next |

Nothing in this table is a claim about a demo that does not exist yet.

## Run it

Requires Python 3.10+ and nothing else.

```bash
export SARVAM_API_KEY=...          # from the Sarvam dashboard
python3 -m sankalp add "Walk 5 km every evening" --language te-IN
python3 -m sankalp checkin 1 "did it, walked to the park" --day 2026-12-25
python3 -m sankalp summary 1
```

That prints, from a real run:

```
resolution 1: 1 kept, 0 missed, streak 1
last answer: did it, walked to the park
```

The Sarvam calls:

```bash
python3 -m sankalp say "Miru e roju ela unnaru?" --language te-IN --out question.wav
python3 -m sankalp hear answer.wav --language te-IN
python3 -m sankalp ask 1
```

## See the requests without a key

```bash
SANKALP_DRY_RUN=1 python3 -m sankalp say "Miru e roju ela unnaru?" --language te-IN
```

That prints the exact method, URL, headers (key redacted) and body each call would send, and nothing leaves the machine. It is how the request shapes are tested without a key.

## Tests

```bash
python3 -m pytest -q
```

Eleven tests, no network, under two seconds. The Sarvam client is tested for its failure path (missing key) rather than by calling the API in CI.

## Why this shape

Voice is the only interface a resolution can survive. Opening an app is a decision you can skip; a call at 8 pm in your own language is harder to dodge, and the answer is a sentence you have to mean. That is also where Sarvam's stack is strongest: Indian-language speech in, speech out, and translation that keeps the tone.

## Layout

- `sankalp/sarvam.py` - the four API calls, standard library only
- `sankalp/store.py` - sqlite tables and the streak rule
- `sankalp/cli.py` - `add`, `checkin`, `summary`, `ask`, `say`, `hear`
- `tests/` - the store and CLI, no network

## Status

Day 1 of the hackathon. The honest state is in the table above, and it changes with every commit.
