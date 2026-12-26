# Phase 2 report — safety engine and error handling

## Files created

- `server/safety.py` — multiscript real-organisation filter, transliterations, abuse detection, `check_safety`, `safety_filter`.
- `server/test_phase2.py` — 11 Phase 2 tests.
- `docs/PHASE2_REPORT.md` — this report.

## Files modified

- `server/app.py` — safety module wiring, caller regeneration once, caption-only TTS fallback, 402/429/503 mapping with headers, Stop/Help headers, pause/resume/reconnect endpoints, abuse flag, technical ending support.
- `server/game.py` — abuse termination, `scored` flag, technical/stopped unscored reports, pause/resume fields.
- `server/rules.py` — `score_call` returns `scored: false` for stopped/technical; scoring unchanged for normal calls.
- `server/test_phase1.py` — Sensei test now ends with a scored hang-up (a stopped call is correctly unscored).
- `docs/IMPLEMENTATION_MAP.md`, `README.md` — Phase 2 notes.

## Implemented

1. **Multiscript organisation detection**: Latin + Hindi, Bengali, Tamil, Telugu, Gujarati, Kannada, Malayalam, Marathi, Punjabi and Odia variants for real banks, regulators, agencies, apps and courts. Unicode-letter boundaries keep “straight” safe.
2. **Unsafe caller response detection**: `check_safety` returns reasons: empty, link, phone, upi, real_org, abuse.
3. **Regenerate once**: an unsafe caller reply triggers one corrective chat call; if still unsafe, the scenario fallback line is used.
4. **Player abuse**: `is_abuse` runs before the trap/judge; the call ends as `stopped` with `stop_reason: abuse`, no caller reply, unscored.
5. **Technical failure**: `end` reason `technical` sets `scored: false`; debrief returns score 0, no qualification and no Sensei call.
6. **402 / 429 / 503**: `_sarvam_error` maps credits, rate limit and service-down; headers include `X-Scam-Dojo-Error`, `Retry-After` for 429/503, and `X-Scam-Dojo-Backup` for 402/503.
7. **Reconnect/resume**: `GET /api/calls/{id}` returns live state, turns and seconds left within the 30-minute TTL; expired calls return 404.
8. **Background pause/resume**: `POST /pause` and `POST /resume`; turns/trap/hint are rejected with 409 while paused; end still works.
9. **Speech failure**: TTS errors return text with `audio: null`, `caption_only: true`, `tts_error`; the call continues.
10. **Stop/Help always available**: every response has `X-Scam-Dojo-Stop-Available: 1` and `X-Scam-Dojo-Help-Available: 1`; `/api/health` reports `actions: {stop: true, help: true}`.

## Tests run

- `python3 server/test_server.py` → 9 PASS.
- `python3 server/test_phase1.py` → 9 PASS.
- `python3 server/test_phase2.py` → 11 PASS.
- `node test_part1.js` → 19 PASS, `ERRORS []`.
- `node test_part3.js` → all PASS, `ERRORS []`.

Phase 2 tests cover: multiscript orgs, abuse detection, regenerate-once, regenerate-fails fallback, player abuse ending, technical ending unscored, 402/429/503 mapping and endpoint headers, 429 from caller chat, reconnect/pause/resume/expiry, caption-only TTS failure, referee `leaked_secret` preservation, Stop/Help headers.

## Not done yet

- Phase 3: wire the old HTML to the new API and implement the visible countdown, reconnect banner, “Call paused” overlay, and 402/429/503 UI messages; React/Vite/PWA.
- Phase 4: 11-language UI/content.
- Phase 5: hands-free, recorded backup, accessibility, usage events.
- Phase 6: full acceptance matrix.
