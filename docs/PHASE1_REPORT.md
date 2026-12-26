# Phase 1 report — backend architecture, server state, API contract, Sensei

## Files created

- `server/scenarios/bank_kyc.json`, `lucky_draw.json`, `stuck_parcel.json`, `power_bill.json`, `investment.json`, `genuine_delivery.json`, `_order.json`
- `server/rules.py` — server judge, leak check, sign helper, deterministic scoring.
- `server/game.py` — Call/Turn state, stage transitions, traps, hints, end, debrief, TTL cleanup.
- `server/test_phase1.py` — Phase 1 tests.
- `docs/IMPLEMENTATION_MAP.md` — Phase 0 map.
- `docs/PHASE1_REPORT.md` — this report.

## Files modified

- `server/app.py` — env config, lifespan cleanup, Sensei, canonical API endpoints; old endpoints preserved.
- `server/.env.example` — new env names.
- `README.md` — new API section.
- `/scratch/output/scam-dojo/` and `scam-dojo.zip` — refreshed package.

## Implemented

1. **Server-owned call state**: stage, turn count, status, end reason, hints, signs heard/named, turns, timings, trap resolution, TTL and expiry.
2. **Canonical API**: `GET /api/scenarios?lang=`, `POST /api/calls`, `POST /api/calls/{id}/turns` (JSON text or multipart audio), `POST /api/calls/{id}/trap`, `POST /api/calls/{id}/hint`, `POST /api/calls/{id}/end`, `POST /api/calls/{id}/debrief`, `DELETE /api/calls/{id}`.
3. **Stage engine**: 5 stages, question holds one turn, off-topic steered once, trap card, turn limit 6/8/10, code leak check, distress/bye/abuse-ready ending.
4. **Deterministic scoring**: PDF formula, four worked examples, genuine-call scoring, pass mark 70, hint -5.
5. **Sensei**: `sarvam-105b`, reasoning off, `max_tokens=800`, JSON schema with five required strings, one retry, local fallback. A compact result payload is sent because the live model returned placeholder `...` fields when the full parts breakdown was included.
6. **Env vars**: `SARVAM_API_KEY`, `MAX_CALLS_PER_DEVICE_PER_DAY`, `CALL_TTL_MINUTES`, `DEMO_BACKUP`.
7. **Call expiry**: 30-minute TTL, lazy prune plus 60-second background cleanup.
8. **Old API compatibility**: `/api/calls/start`, `/api/turn`, `/api/caller`, `/api/stt`, `/api/tts`, `/api/calls/{id}/end` still work for the current HTML.

## Tests run

- `python3 server/test_server.py` → **9 PASS**, 0 FAIL.
- `python3 server/test_phase1.py` → **9 PASS**, 0 FAIL.
  - scenarios + new call; server state and turns; trap give scoring 28; hint once per line; Sensei retry/fallback; offline mode; expiry/cleanup; daily limit; direct four scoring examples.
- `node test_part1.js` → **19 PASS**, `ERRORS []`.
- `node test_part3.js` → all PASS, `ERRORS []`.
- Live smoke with the real key: `POST /api/calls` → opening audio 127,616 bytes; one turn → caller text + audio; `POST /end` → checklist; `POST /debrief` → score 100, `ai: true`, five real Sensei fields.

## Not done yet (by phase)

- Phase 2: output filter all scripts/transliterations + regenerate once; player abuse ending; technical-failure ending; full error states.
- Phase 3: React + Vite, PWA, switch the UI to the canonical API, countdown/reconnect/background pause.
- Phase 4: 11-language UI/content/reports/offline, Noto fonts, Odia config, scenario variants, caller styles.
- Phase 5: hands-free VAD, recorded demo backup, accessibility, usage events.
- Phase 6: full test matrix (11 languages, PWA install, mobile, latency).
