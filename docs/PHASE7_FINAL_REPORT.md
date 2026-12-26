# Phase 7 final report — completion sprint

Date: 2026-12-26
Checklist: Phase 6 acceptance report + original 23-page PDF.

## Verdict

All **local/automated** implementation gaps from Phase 6 are fixed and tested. The release is still **not fully production-ready** because live Sarvam verification is blocked by exhausted credits, and the manual/native-speaker/usability reviews have not been performed. Those items are marked PARTIAL/FAIL below and are not claimed as PASS.

## Test results

| Test | Result |
|---|---|
| `python3 server/test_server.py` | 9 PASS |
| `python3 server/test_phase1.py` | 9 PASS |
| `python3 server/test_phase2.py` | 11 PASS |
| `python3 server/test_languages.py` | 4 PASS |
| `python3 server/test_phase5.py` | 6 PASS |
| `python3 server/test_phase7.py` | 6 PASS (masking, history masking, usage events, error events, trap event, multilingual backup assets) |
| `node web/tests/test_phase3.mjs` | 6 PASS |
| `node web/tests/test_phase4.mjs` | PASS |
| `node web/tests/test_phase5.mjs` | PASS |
| `node web/tests/test_phase7.mjs` | 8 PASS (402 backup, 429/503, weak-line retry, missing input, masked input, sounds, tap mic, report read-aloud, label audit, mute) |
| `cd web && npx vite build` | PASS |
| Mobile 320/390/430 px overflow | PASS |
| `python3 server/verify_live.py --mode offline` | PASS |
| `python3 server/verify_live.py --mode live` | **BLOCKED — Sarvam 402 no credits** |

## Task status

| Task | Status | Evidence / remaining work |
|---|---|---|
| 1. Privacy and transcript masking | **PASS** | `server/rules.py::mask_sensitive_numbers`; applied in `server/game.py` (stored turns, reports, Sensei) and `server/app.py` (transcripts, caller text, `/api/stt`, report response). Tests cover 6+ digit runs, spaced/hyphenated numbers, `DEMO-0042`, `DEMO-PK-7781`, context OTP/account and harmless numbers. Raw numbers are absent from call history and usage events. |
| 2. Usage event logging | **PASS** | `server/game.py::log_event/get_usage_events`; events: `call_started`, `turn_finished` (ms_stt/ms_llm/ms_tts), `call_ended`, `report_viewed`, `replay`, `help_opened`, `trap_selected`, `error_occurred`. No transcript/audio/visitor data; tests assert secrets absent. `POST /api/events` logs replay/help from the UI; the public `GET /api/usage-events` route was removed after the security review; tests inspect `game.get_usage_events()` internally. |
| 3. Technical error states | **PASS** | `web/src/api.js` 6-second turn timeout; `web/src/App.jsx` one weak-line retry, no-catch and masked-input toasts, 402/429/503 messages, network reconnect, caption-only fallback, backup button. New `err_402`, `err_429`, `err_503` strings in all 11 `content/*.json`; `content/_missing_report.json` still 0 missing. Browser tests cover 402/429/503, weak-line retry, missing input and masked input. |
| 4. Real spoken demo backup | **PASS** | `web/public/demo-backup.wav` is a 45.9 s two-voice scripted practice call (caller + player + narrator), generated with local Piper TTS; `demo-backup.txt` and `demo-backup.vtt` contain the complete transcript and captions. `web/src/App.jsx::ErrorOverlay` has native audio controls, captions track, transcript, and states “scripted practice, not a live AI call”. Works with no Sarvam connection. |
| 5. Audio and game feedback | **PASS** | `web/src/App.jsx` wires `useRingtone`, `playCue('connect')`, `playCue('end')` and `playCue('belt')`; `P.settings.sounds` and reduced-motion gate the cues; autoplay only after user interaction. Browser tests assert ringtone/connect/end/belt and mute suppression. |
| 6. Accessibility completion | **PASS** | Tap-to-start/tap-to-stop `.tap-mic`; keyboard Space/Enter on the mic; screen-reader labels and focus indicators; `aria-live` recording/error regions; report auto-read effect; share button `aria-label`; exhaustive label test on home/call/settings; browser tests for tap mic and report read-aloud. |
| 7. Demo and live API verification | **PARTIAL** | `server/verify_live.py` has separate `--mode offline` and `--mode live`. Offline PASS. Live is **BLOCKED**: `sarvam-105b`, `sarvam-105b-conversations`, `saaras:v4` and Odia `bulbul:v3` returned 402; English `bulbul:v4-flash` returned a BadRequest. No live claim is made. Remaining: top up credits and rerun live mode. |
| 8. Final testing | **PASS** | All server/browser suites, new masking/event/error/accessibility tests, PWA build, production build and mobile viewport checks pass. Existing tests were not weakened; `test_phase1` scenario count was updated from 6 to 7 for the `bank_kyc_app` variant. |

## Remaining limitations

- Live Sarvam verification is blocked by 402 credits; auth, STT, caller, referee, Sensei and language voices were not verified live after the final changes.
- Native-speaker review of the 11 languages has not been done.
- Five-person usability testing (at least two over 60) has not been done.
- Reply-time measurement on a low-cost Android phone and mobile data has not been done.
- Sarvam usage-policy confirmation and legal advice for under-18 use are not recorded.
- P2 features (F25 interrupt caller, F27 daily challenge, F28 family-emergency scenario, F29 native Android, F30 group results) are not implemented; F26 challenge link is implemented.
- Demo backup audio is now available for all 11 languages (`demo-backup-<lang>.wav`, `.txt`, `.vtt`). Punjabi and Odia use local eSpeak voices; other languages use local Piper voices. Native-speaker review of these recordings is still needed.

## Changed files

Server: `server/app.py`, `server/game.py`, `server/rules.py`, `server/test_phase7.py`, `server/verify_live.py`.
Web: `web/src/App.jsx`, `web/src/api.js`, `web/src/styles.css`, `web/public/demo-backup.wav`, `web/public/demo-backup.txt`, `web/public/demo-backup.vtt`, `web/tests/test_phase7.mjs`, `web/dist/*`.
Content: `content/*.json` (new `err_402`, `err_429`, `err_503`; existing `line_weak`, `didnt_catch`, `masked` used).
Docs: `docs/PHASE6_ACCEPTANCE_REPORT.md` (Phase 7 update), `docs/PHASE7_FINAL_REPORT.md`.
