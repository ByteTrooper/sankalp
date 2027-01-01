# Sankalp

**A resolution you say out loud, and a voice that asks you about it every evening.**

Most resolution apps are a checkbox you lie to. Sankalp is a voice: you tell it your resolution in your own language, it remembers it, and every evening it asks you how it went. Your answer is speech, not a tap, and the streak is what you actually said.

Built for the Sarvam Year-End Hackathon, Dec 25-30 2026.

**Demo offline, 31 Dec 2026.** The live instance ran on Render's free tier and stopped when the workspace used its 750 free instance hours. It is being moved to a host that does not expire; until then the recording below is the demo, and the code runs locally with the steps under "Run it".

A 15-second recording of one real run, typed resolution to kept answer: [docs/sankalp-checkpoint2-15s.mp4](docs/sankalp-checkpoint2-15s.mp4)

<!-- Live until 31 Dec 2026: **Live: https://sankalp-2x2s.onrender.com** (free Render instance, so the first load after a quiet spell takes a few seconds to wake) -->

## What it uses from Sarvam

| Product | Model | What it does here |
| --- | --- | --- |
| Speech to text | `saaras:v4` | Hears the resolution and each evening's answer in any of eight languages: Telugu, Hindi, Tamil, Kannada, Malayalam, Marathi, Bengali and English |
| Text to speech | `bulbul:v3` | Asks the evening question out loud, in the same language |
| Translate | `mayura:v1` | Puts the resolution into English so the streak is readable, and keeps the language you spoke |
| Chat | `sarvam-105b-conversations` | Writes tonight's question from the streak and the last answer, decides kept or missed from what you said, and writes the reply |

## What works today

| Piece | State |
| --- | --- |
| Store, streak rules, CLI | Working, tested offline |
| Web page: speak a resolution, see the streak | Working, live |
| Evening question written by Sarvam 105B and spoken by Bulbul | Working, live |
| Answer by voice, judged kept or missed, reply spoken back | Working, live |
| Type instead of speaking, for a machine with no mic | Working, live: a typed resolution or answer goes through the same 105B path |
| Scheduler that writes the evening question at the set hour | Working: a background thread checks every 30 seconds and writes the question for every resolution that is unanswered at 20:00 Asia/Kolkata |
| A real phone call | Not done, on purpose. A PSTN leg needs a paid telephony account, so the call happens in the browser: the page plays the question and records your answer. Nothing here pretends a phone rings |

Where the table says live, the app works but its hosted instance is offline as of 31 Dec 2026; the recording is the demo until it is hosted again.

Every number and quote below comes from a real run against the live app, not from a mock.

## Try it in a minute

These steps need the running app, either the hosted one once it is back or a local copy from "Run it" below. While it is offline, the recording above shows the same loop.

1. Open the live link, pick a language, tap the red button and say your resolution. Saaras transcribes it, Mayura translates it, and the card appears.
2. Press **Ring me now**. Sarvam 105B writes the evening question and Bulbul speaks it; the audio plays in the page.
3. Press **Answer by voice**, say how it went, and tap again. Saaras transcribes your answer, 105B decides kept or missed, writes a reply, Bulbul speaks it, and the streak moves.

You do not have to wait until 20:00 to see the loop, but if you do, the scheduler has already written the question by then and the card shows it waiting for you.

## Run it

Requires Python 3.10+.

```bash
python3 -m pip install -r requirements.txt
export SARVAM_API_KEY=... # from the Sarvam dashboard
uvicorn sankalp.server:app --port 8000
```

Then open http://localhost:8000.

The command line works too, against the same store:

```bash
python3 -m sankalp add "Walk 5 km every evening" --language te-IN
python3 -m sankalp checkin 1 "did it, walked to the park" --day "$(date +%F)"
python3 -m sankalp summary 1
```

The check-in is dated today, because the streak counts consecutive days ending today: with a fixed
date in the past the same commands print `streak 0`. That prints, from a real run:

```
resolution 1: 1 kept, 0 missed, streak 1
last answer: did it, walked to the park
```

## The API the page talks to

| Route | What it does |
| --- | --- |
| `GET /` | the page |
| `GET /api/state` | every resolution, its streak, and whether tonight's question is waiting |
| `POST /api/resolve` | audio or text in, English text out (Saaras, then Mayura) |
| `POST /api/ask/{id}` | write and speak tonight's question (105B, then Bulbul) |
| `POST /api/checkin` | audio in, kept or missed out, with a spoken reply |
| `GET /api/audio/{name}` | the WAV Bulbul produced |
| `GET /healthz` | whether the key is present, the evening hour, the timezone |

## See the requests without a key

```bash
SANKALP_DRY_RUN=1 python3 -m sankalp say "Miru e roju ela unnaru?" --language te-IN
```

That prints the exact method, URL, headers (key redacted) and body each call would send, and nothing leaves the machine. It is how the request shapes are tested without a key.

## Tests

```bash
python3 -m pip install -r requirements-dev.txt
python3 -m pytest -q
```

`requirements.txt` is the app; `requirements-dev.txt` adds the test runner and the HTTP client the
web tests use, so the command above works on a fresh clone. Twenty-two tests, no network, under two seconds. The Sarvam client is stubbed in the web tests, so the routes, the streak rules and the kept-or-missed path are checked without spending a credit. CI runs them on Python 3.10 and 3.12.

## Where the key lives

`SARVAM_API_KEY` is an environment variable: a GitHub Actions secret for the first-call workflow, and a Render environment variable for the live app. It is not in this repo, not in a commit, and not in any file.

## Layout

```
sankalp/store.py      resolutions, check-ins, the streak rules
sankalp/sarvam.py     the four Sarvam calls, with a dry-run mode
sankalp/cli.py        the command line
sankalp/server.py     the web app, the routes and the evening scheduler
sankalp/templates/    the page
tests/                offline tests for the store, the client and the routes
docs/first-call.md    the first live run of all four calls, recorded by a workflow
```
