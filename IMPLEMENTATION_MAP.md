# Scam Dojo — Phase 0 implementation map

Source of truth: `Scam_Dojo_app_specification_1.pdf` (23 pages, identical text to the earlier 23-page spec). Read in full before this map was written. Phase 0 inspected every project file and the live server code.

## Current architecture (before Phase 1)

```
Scam_Dojo.html        single-file front end (vanilla JS/CSS, embedded fonts)
src/app.js            browser game engine, screens, local judge, scoring, reports
src/data.js           pixel art, UI strings, signs, scenarios (JS constants)
src/style.css         neon arcade theme (deliberate later decision)
src/index.html        HTML shell for the build
build.py              stitches src/* + fonts into Scam_Dojo.html
server/app.py         FastAPI + sarvamai: old thin proxy (/api/calls/start, /api/turn, ...)
server/run_fake.py    fake Sarvam runner for UI tests
server/test_server.py old endpoint tests
tests/                browser tests (part1, part3, live client)
```

Phase 1 adds the canonical server engine alongside the old endpoints. The old HTML still uses the old endpoints until Phase 3, so the running app keeps working during migration.

## Existing working features (preserve)

- Neon Tomb-of-the-Mask theme, branding, pixel art, sound effects.
- 15 screens plus stop, drill and challenge screens.
- 5 scam scenarios + genuine delivery in Mystery mode.
- P0 gameplay: consent, language tiles, mic check, incoming call, push-to-talk/typing, captions, trap cards, stop practice, report card, replay, Get real help, safety filter.
- Deterministic scoring, belts, streak, best scores, localStorage progress, share card.
- English/Hindi UI and offline content; live caller/STT/TTS in 11 languages.
- "Is this real?" practice box, `leaked_secret` referee field, Elder mode, challenge link.
- Live Sarvam mode with fallback to Offline demo; 20 live calls/day per visitor.
- Security: key only on server; audio not written to disk; whole-word safety filter; code leak check.

## Gap map (PDF requirement -> current status -> implementation file / plan)

| PDF area | Requirement | Status after Phase 1 | File / next phase |
|---|---|---|---|
| p1, p16 | React + Vite front end | Not done | Phase 3: `web/` |
| p1, p16 | Installable PWA | Not done | Phase 3: `web/public/manifest.webmanifest`, service worker |
| p16-17 | Server owns call state, stages, scoring, safety | **Phase 1 done for new API** | `server/game.py`, `server/rules.py`, `server/app.py` |
| p16-17 | Exact API contract `/api/scenarios`, `/api/calls`, `/turns`, `/trap`, `/hint`, `/end`, `/debrief`, `DELETE` | **Phase 1 done** | `server/app.py` |
| p17 | Call state in memory, deleted after 30 minutes | **Phase 1 done** | `server/game.py` TTL + lifespan cleanup |
| p17 | Env vars `SARVAM_API_KEY`, `MAX_CALLS_PER_DEVICE_PER_DAY`, `CALL_TTL_MINUTES`, `DEMO_BACKUP` | **Phase 1 done** | `server/app.py`, `server/.env.example` |
| p11, p15 | Sensei AI report, `sarvam-105b`, reasoning off, 800 tokens, JSON, retry once, fallback | **Phase 1 done** | `server/app.py` `_call_sensei`, `server/game.py` fallback |
| p17 | Usage events with timings | Not done | Phase 5 |
| p18 | Output filter across all scripts, transliterations, regenerate once | **Phase 2 done** | `server/safety.py`, `server/app.py` `call_caller` |
| p8, p18 | Player abuse ends call; technical failure ending | **Phase 2 done** | `server/safety.py`, `server/game.py` |
| p21 | All error states, countdown, retry/reconnect, 402/429/503, pause/resume | **Phase 2 backend done**; UI countdown/pause in Phase 3 | `server/app.py`, `server/game.py` |
| p2, p5, p20 | 11-language UI/content/reports/offline, Noto fonts, Odia | Partial (voice/STT 11; UI en/hi) | Phase 4 |
| p6-7 | Cyber Desk identity, bank app variant, investment block, caller styles, full identities | Not done | Phase 4 |
| p3 | Hands-free talking, recorded demo backup | Not done | Phase 5 |
| p20 | 16px body, 48px targets, ARIA, contrast, reduced motion | Partial | Phase 5 |
| p21 | 11-language tests, unsafe AI, technical failure, persistence, PWA, mobile | **Safety/error tests in Phase 2**; full matrix Phase 6 | `server/test_phase2.py` |
| p15 | Referee schema `leaked_secret` | **Kept deliberately** | `server/app.py` |
| p19 | Calm indigo look | **Deliberately not reverted** | neon theme kept |

## Phase 1 files

Created:
- `server/scenarios/*.json` — six scenario files + `_order.json` (signs/order), exported from `src/data.js`.
- `server/rules.py` — server judge, leak check, scoring formula, sign helper.
- `server/game.py` — Call/Turn state, stage transitions, traps, hints, end, debrief, TTL.
- `server/test_phase1.py` — API contract, state, scoring, Sensei, offline, expiry, limit tests.

Modified:
- `server/app.py` — env config, lifespan cleanup, Sensei, new API endpoints, old endpoints preserved.
- `server/.env.example` — new env names.
- `server/test_server.py` — still passes.

## Migration risks

1. **Two API surfaces during migration.** Old HTML uses `/api/calls/start` + `/api/turn`; new API uses `/api/calls` + `/api/calls/{id}/turns`. Both are live. Phase 3 must move the UI to the new API, then old endpoints can be removed.
2. **Server judge vs browser judge.** Both exist. The new API uses `server/rules.py`; the old HTML uses `src/app.js`. Keep them aligned until Phase 3.
3. **Scenario data duplication.** `src/data.js` and `server/scenarios/*.json` are currently both present. Phase 4 should make the JSON files the single source and generate/remove the JS copy.
4. **TTL at import.** `game.TTL_SECONDS` reads `CALL_TTL_MINUTES` at import. Restart the server after changing the env var.
5. **Sarvam costs.** New API calls caller + TTS for each turn and Sensei once per debrief. Use the fake client in tests; use a real key only for smoke tests.
6. **React migration.** Do not replace the working HTML until the new API is stable. Build `web/` beside it and switch the served index at the end of Phase 3.
7. **PWA HTTPS.** Microphone and service worker need HTTPS; localhost is the only non-HTTPS exception.


## Phase 2 files (added)

- `server/safety.py` — multiscript organisation filter with transliterations, abuse detection.
- `server/test_phase2.py` — safety and error-state tests.
- `docs/PHASE2_REPORT.md` — Phase 2 report.

Phase 2 added `GET /api/calls/{id}`, `POST /api/calls/{id}/pause` and
`POST /api/calls/{id}/resume` as extensions for reconnection and background
pause. The old HTML does not use them yet; Phase 3 wires the UI.

## Phase 3 files (added)

- `web/` — React 18 + Vite app. Screens: `web/src/App.jsx`; API client: `web/src/api.js`; pixel art: `web/src/Pixel.jsx`; theme: `web/src/styles.css`; data: `web/src/data.js`.
- `web/public/manifest.webmanifest`, `web/public/sw.js`, `web/public/icons/*`.
- `web/tests/test_phase3.mjs` — integration and PWA checks.
- `web/dist/` — production build served by FastAPI.
- `docs/PHASE3_REPORT.md`.

Phase 3 status:
- React/Vite: **done**
- PWA manifest, service worker, icons, installability: **done**
- New API wiring: **done**
- Duplicated browser judge/stage/scoring removed: **done**
- MediaRecorder push-to-talk, typing fallback, captions: **done**
- Loading/reconnecting/error states: **done**
- Legacy `Scam_Dojo.html` remains at `/Scam_Dojo.html` as a fallback.

## Phase 4 files

- `content/{lang}.json` for all 11 languages, `content/_missing_report.json`.
- `server/content.py`, `server/test_languages.py`.
- `web/src/i18n.js`, `web/src/assets/fonts/noto-*.ttf`.
- `web/tests/test_phase4.mjs`.
- `docs/PHASE4_REPORT.md`.

Phase 4 status: content files complete (0 missing per `_missing_report.json`), server and web read the selected language, 11-language matrix passes. Live Sarvam calls remain untested because the key credits were exhausted during translation.

## Phase 5 files

- `server/test_phase5.py`, `web/tests/test_phase5.mjs`.
- `server/scenarios/bank_kyc_app.json`, updated `stuck_parcel.json` (`caller_switch`), `_order.json`.
- `content/*.json` updated with `n_block`, complete identities and `bank_kyc_app`.
- `web/public/demo-backup.wav`, `web/public/demo-backup.txt`, `web/tests/vad-test.wav`.
- `docs/PHASE5_REPORT.md`.
