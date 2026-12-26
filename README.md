# Scam Dojo — v0.2

live link - [file:///C:/Users/rudra/AppData/Local/Temp/98f04297-c905-43e0-8b33-bb856b1ede22_scam-dojo.zip.e22/scam-dojo/Scam_Dojo.html
Demo Video - ](https://github.com/rudrax-o/Scam_Dojo/blob/main/Scam_Dojo.html)






https://github.com/user-attachments/assets/589d71e1-3433-4748-9f59-fa92afd32cc3








A mobile-first practice game for ending scam calls safely. It keeps the
arcade-maze look of v0.1 and adds a real Sarvam-powered call loop.

```
Scam_Dojo.html            the whole front end (one file; works offline)
server/app.py             FastAPI server: STT, caller, referee, TTS, safety, limits
server/requirements.txt   pinned Python dependencies
server/test_server.py     server tests with a mocked Sarvam client
server/run_fake.py        local server with a fake Sarvam client (for UI tests)
server/Dockerfile         container image
server/.env.example       key placeholder (never put a real key in git)
```



## Phase 3 — React + Vite PWA

The web front end now lives in `web/` (React 18 + Vite). The FastAPI server serves
`web/dist` at `/`; `/Scam_Dojo.html` remains as the legacy fallback.

```
cd web
npm install
npm run build          # writes web/dist
cd ..
uvicorn app:app --app-dir server --host 0.0.0.0 --port 8000
```

PWA files: `web/public/manifest.webmanifest`, `web/public/sw.js`,
`web/public/icons/`. The service worker caches the app shell; API calls are
network-only and return a 503 JSON error when offline. The React app calls the
Phase 1/2 canonical API (`/api/scenarios`, `/api/calls`, `/turns`, `/trap`,
`/hint`, `/end`, `/debrief`, `/api/calls/{id}` pause/resume). Browser game
logic for judge, stages and scoring was removed; only UI state, progress,
MediaRecorder, captions and device voice fallback remain.

Phase 3 tests: `node web/tests/test_phase3.mjs` (requires the server on :8000).

## New canonical API (Phase 1)

The server now owns call state, stage transitions, scoring, traps, hints and the
Sensei report. The old endpoints remain for the current HTML until the React
migration in Phase 3.

```
GET    /api/scenarios?lang=
POST   /api/calls
POST   /api/calls/{id}/turns
POST   /api/calls/{id}/trap
POST   /api/calls/{id}/hint
POST   /api/calls/{id}/end
POST   /api/calls/{id}/debrief
DELETE /api/calls/{id}

# Phase 2 extensions for reconnect and background pause
GET    /api/calls/{id}
POST   /api/calls/{id}/pause
POST   /api/calls/{id}/resume
```

Provider failures return `402` (credits), `429` (rate limit, `Retry-After`) or
`503` (service down). Every response carries `X-Scam-Dojo-Stop-Available: 1` and
`X-Scam-Dojo-Help-Available: 1`. A TTS failure returns `caller.audio: null` and
`caller.caption_only: true`; the call continues.

`POST /api/calls/{id}/debrief` calls `sarvam-105b` with reasoning off and
`max_tokens=800` for the five report strings, validates the JSON, retries once
and falls back to the local templates. Scoring stays in `server/rules.py`.

Environment variables: `SARVAM_API_KEY`, `MAX_CALLS_PER_DEVICE_PER_DAY`,
`CALL_TTL_MINUTES`, `DEMO_BACKUP`, `SCAM_DOJO_HTML`.

Phase 0 map: `docs/IMPLEMENTATION_MAP.md`. Phase 1 tests: `server/test_phase1.py`.

## 1. Try it in Offline demo (no key, no server)

Open `Scam_Dojo.html` in a browser. It runs the scripted call engine and uses
the device's speech engine. The page says **Offline demo** and the consent /
About text say that no AI caller and no Sarvam service is being used.

Offline demo speaks English and Hindi. Typing always works; the microphone
button uses the browser's speech recognition when it is available.

## 2. Run live with Sarvam

Requirements: Python 3.11+ and a Sarvam API key from dashboard.sarvam.ai.
The key stays on the server; it is never sent to the page.

```bash
cd server
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt

# Set the key in your shell or a chmod 600 env file. Never commit it.
export SARVAM_API_KEY="sk_..."

# From the folder that contains Scam_Dojo.html and server/:
cd ..
uvicorn app:app --app-dir server --host 0.0.0.0 --port 8000
```

Open <http://localhost:8000/>. The health check is:

```bash
curl -s http://localhost:8000/api/health
# {"ok":true,"mode":"live",...}
```

If `SARVAM_API_KEY` is missing, `/api/health` returns `"mode":"offline"` and
the page labels itself **Offline demo**. If a Sarvam call fails during a
call, the page falls back to the scripted line and switches the label to
Offline demo for the rest of the call.

### Models and parameters

| Job | Model | Settings |
| --- | --- | --- |
| Hear the player | `saaras:v4` | `mode="codemix"`, `language_code` from the client or `unknown`, keyterms `OTP, KYC, UPI`, 30 s max |
| Caller | `sarvam-105b-conversations` | `temperature=0.7`, `max_tokens=150`, stage goal + history + the player's actual words |
| Referee | `sarvam-105b` | `reasoning_effort=None`, `temperature=0`, `max_tokens=300`, JSON schema output |
| Voice | `bulbul:v4-flash` (fallback `bulbul:v3`) | speaker per language/gender, `output_audio_codec="mp3"`, `enable_preprocessing=True`, pace rises with stage |

`bulbul:v4-flash` has no voices for Malayalam or Odia, and only some
language/gender pairs, so `choose_voice()` falls back to `bulbul:v3` for
those (ml-IN, od-IN, Gujarati male, Punjabi female, Tamil female). All 11
launch languages have a voice.

### API

| Endpoint | Purpose |
| --- | --- |
| `GET /api/health` | mode (`live`/`offline`), model names, limits |
| `POST /api/calls/start` | visitor id, scenario, language, difficulty; enforces 20 live calls/day |
| `POST /api/stt` | multipart audio + `language_code`; returns transcript + detected language |
| `POST /api/caller` | caller line + audio for an opening or scripted stage |
| `POST /api/turn` | referee JSON + caller line + audio for one player turn |
| `POST /api/tts` | text to MP3 (used by scripted fallback lines and the drill) |
| `POST /api/calls/{id}/end` | drop call state |

The server holds no audio on disk. Audio bytes are read into memory for one
request and discarded. Call state is kept in memory for 30 minutes. The
20-call daily limit is per visitor id (a random id in browser storage) and
resets when the server restarts; for a multi-worker deployment, move that
counter to Redis or a database.

### Safety filter

Every AI caller line passes `safety_filter()` before it is spoken. It blocks
web links, 10-digit phone numbers, UPI-like handles, real organisation names
(whole words, so `trai` does not match `straight`) and abuse. On a hit the
server uses the scenario's scripted fallback line. The same whole-word filter
runs in the browser on every caller line.

The referee's JSON is validated with Pydantic; if it is invalid, the client
keeps its own deterministic judge. A plain code check for the practice OTP /
account / parcel / bill / winner / investor ID runs on both sides.

## 3. Deploy over HTTPS (phones need HTTPS for the microphone)

Any HTTPS reverse proxy works. Caddy is the shortest path:

```caddyfile
scamdojo.example.com {
    reverse_proxy 127.0.0.1:8000
}
```

```bash
sudo caddy run --config /etc/caddy/Caddyfile
```

Caddy gets and renews the certificate automatically. Start uvicorn on
`127.0.0.1:8000` (not public) and keep the key in the service environment:

```ini
# /etc/systemd/system/scam-dojo.service
[Service]
WorkingDirectory=/opt/scam-dojo
EnvironmentFile=/etc/scam-dojo.env   # chmod 600, SARVAM_API_KEY=...
ExecStart=/opt/scam-dojo/.venv/bin/uvicorn app:app --app-dir server --host 127.0.0.1 --port 8000 --proxy-headers
Restart=always
```

Nginx equivalent:

```nginx
server {
    listen 443 ssl;
    server_name scamdojo.example.com;
    ssl_certificate     /etc/letsencrypt/live/scamdojo.example.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/scamdojo.example.com/privkey.pem;
    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}
```

Docker:

```bash
docker build -f server/Dockerfile -t scam-dojo .
docker run -p 8000:8000 -e SARVAM_API_KEY="sk_..." scam-dojo
```

Put TLS in front (Caddy, nginx, or your host's managed HTTPS). On Render,
Railway or Fly.io: set the build to the Dockerfile, add `SARVAM_API_KEY` as a
secret, and expose port 8000.

**Never** put the key in `Scam_Dojo.html`, in a query string, in a committed
`.env`, or in any response body. `server/test_server.py` checks that the key
does not appear in the page or in API responses.

## 4. Tests

```bash
# server: voices, safety filter, code leak, Hinglish, rate limit, key absence
cd server && python3 test_server.py

# browser tests (need Node + puppeteer-core + Chromium; see the repo tests)
node test_part1.js       # the 11 behavioural checks
node test_part3.js       # elder mode, say-it-back, challenge link
node test_live_client.js # client against server/run_fake.py
```

The fake server (`python3 server/run_fake.py`) answers with canned Sarvam
responses so the browser wiring, MediaRecorder upload and `/api/turn` path can
be exercised without spending credits.

## 5. What is still limited

- The UI copy is English and Hindi. Calls (caller voice, transcript and AI
  replies) work in all 11 languages in live mode; the offline demo is
  English/Hindi because its lines are local translations.
- Live calls were exercised against the real Sarvam API on 25 Dec 2026:
  `bulbul:v4-flash` speech, `saaras:v4` transcription, the AI caller and
  the referee all returned valid results. Latency and voice quality will
  still vary by region and network.
- The 8-second silence rule is implemented; "hands-free" auto-stop and a
  recorded backup call are not.
- A real phone microphone over HTTPS was not exercised here; the browser
  tests used headless Chromium with a fake audio device.
- The daily limit is in memory and per visitor id. Add a shared store before
  running several workers.


## Phase 4 — 11 languages

One content file per language lives in `content/{lang}.json` (UI, signs, scenarios). The server loads the selected language and raises on missing keys; no silent English fallback. `content/_missing_report.json` reports 0 missing strings. Fonts for Bengali, Tamil, Telugu, Gujarati, Kannada, Malayalam, Gurmukhi and Oriya are bundled alongside Devanagari. Odia uses `od-IN` for REST speech and `or-IN` for realtime, with `bulbul:v3` voices. Tests: `python3 server/test_languages.py` and `node web/tests/test_phase4.mjs`.


## Phase 5 — gameplay, voice and accessibility

Difficulty-specific caller personalities (live prompt), Cyber Desk caller switch, `bank_kyc_app` variant, Block the Number action, complete fictional identity cards, hands-free VAD auto-stop, 30-second countdown, demo backup audio at `/demo-backup.wav`, 16px base text, 48px small buttons, aria labels, captions default, improved contrast and reduced-motion CSS. Tests: `python3 server/test_phase5.py` and `node web/tests/test_phase5.mjs`.


## Phase 7 — completion sprint

Transcript masking, privacy-preserving usage events, complete technical error states, genuine spoken demo backup (two voices, transcript and VTT captions), wired ringtone/connect/end/belt sounds, tap-to-start/stop mic, keyboard mic, report auto-read, share-card label and accessible announcements. Live Sarvam verification is blocked by exhausted credits; offline mode verified. See `docs/PHASE7_FINAL_REPORT.md`.


## Beta readiness

Multilingual demo backups are in `web/public/demo-backup-<lang>.wav` with `.txt` and `.vtt` captions for all 11 languages. Live Sarvam verification is blocked by exhausted credits; offline mode is verified. Native-speaker review, usability testing and physical Android testing are not done. See `docs/V1_RELEASE_READINESS.md`, `MULTILINGUAL_REVIEW_PACK.md`, `LIVE_SARVAM_TEST_REPORT.md`, `ANDROID_TEST_PLAN.md`, `SECURITY_AUDIT.md` and `USABILITY_TEST_PROTOCOL.md`.
