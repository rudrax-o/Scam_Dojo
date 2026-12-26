# Scam Dojo — Live Sarvam Verification Report

Status: **BLOCKED — Sarvam account has no credits (402).** No live verification is claimed as PASS.

## Modes
- `python3 server/verify_live.py --mode offline` — local/offline verification, no Sarvam calls.
- `SARVAM_API_KEY=... python3 server/verify_live.py --mode live` — live verification; never prints the key.

The script uses small controlled requests and reports each check separately.

## Actual results

### Offline mode
```
MODE: OFFLINE DEMO
Sarvam calls: disabled
health.mode: offline
scenarios: 7
languages: 11
RESULT: OFFLINE MODE VERIFIED (no live AI claim)
```

### Live mode
Run on 2026-12-26 with the supplied key. All live checks returned 402 no credits:

| Check | Result |
|---|---|
| Auth / `sarvam-105b` chat | BLOCKED (402 no credits) |
| Caller / `sarvam-105b-conversations` | BLOCKED (402 no credits) |
| Referee / `sarvam-105b` JSON | BLOCKED (402 no credits) |
| Sensei / `sarvam-105b` JSON | BLOCKED (402 no credits) |
| `saaras:v4` speech recognition | BLOCKED (402 no credits) |
| `bulbul:v4-flash` / `bulbul:v3` TTS — all 11 language configurations | BLOCKED (402 no credits) |
| Odia `bulbul:v3` fallback | BLOCKED (402 no credits) |

Final line:
```
RESULT: LIVE VERIFICATION BLOCKED — Sarvam credits unavailable; no live claims made
```

## What was exercised
- Auth and chat model call.
- Caller model call.
- Referee JSON call.
- Sensei JSON call.
- TTS for every language through `server/app.py::choose_voice` (v4 where available, v3 for Odia/Malayalam/Gujarati/Punjabi/Tamil).
- STT with a 4-second spoken probe cut from `web/public/demo-backup-en-IN.wav`.

## Security
- The key is read from `SARVAM_API_KEY` only.
- The script never prints the key; no key is present in `web/src`, `web/dist` or repository files.
- A failed/blocked check is reported as BLOCKED, never as PASS.

## Required follow-up
Top up Sarvam credits, set `SARVAM_API_KEY` in the server environment, then rerun `python3 server/verify_live.py --mode live`. Until then the live Sarvam path remains **BLOCKED** for beta readiness.
