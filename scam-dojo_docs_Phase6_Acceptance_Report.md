# Phase 6 release acceptance audit

> **Phase 7 update (2026-12-26):** Masking, usage events, technical error states, spoken demo backup, sounds, accessibility and automated tests were completed in the Phase 7 sprint. See `docs/PHASE7_FINAL_REPORT.md`. Remaining limitations: live Sarvam verification is blocked by 402 credits; native-speaker, five-person usability, low-cost Android timing and policy/legal reviews are still not done. The original Phase 6 audit text below is kept as history.


Date: 2026-12-26
Project: Scam Dojo v1
Source of truth: `Scam_Dojo_app_specification.pdf` (23 pages) and `docs/IMPLEMENTATION_MAP.md` gap map.

## Verdict

**Not production-ready.** Automated suites pass, but several requirements are PARTIAL or FAIL. The critical gaps are: long account-like numbers are not masked in transcripts; the demo backup is a generated audio clip, not a scripted spoken backup call; some technical error states are not implemented or tested; sounds and usage-event logging are missing; live Sarvam was not retested after credits ran out; native-speaker and five-person usability reviews were not done.

## Automated test results

| Command | Result |
|---|---|
| `python3 server/test_server.py` | 9 PASS |
| `python3 server/test_phase1.py` | 9 PASS |
| `python3 server/test_phase2.py` | 11 PASS |
| `python3 server/test_languages.py` | 4 PASS |
| `python3 server/test_phase5.py` | 6 PASS |
| `node web/tests/test_phase3.mjs` | 6 PASS |
| `node web/tests/test_phase4.mjs` | PASS |
| `node web/tests/test_phase5.mjs` | PASS |
| `cd web && npx vite build` | built successfully |
| Browser audit: Learn, Help, Settings, About, Delete Progress, 320/390/430 px overflow | PASS |

## 18 requested checks

| # | Requirement | Status | Evidence / remaining work |
|---|---|---|---|
| 1 | All 15 screens and navigation | PASS | S1-S15 present in `web/src/App.jsx` (screens `splash`, `consent`, `language`, `mic`, `home`, `briefing`, `incoming`, `call`, `debrief`, `report`, `transcript`, `learn`, `help`, `settings`, plus trap card overlay). Phase 3/4/5 browser tests plus audit script cover main flow, settings, about, help and learn. |
| 2 | All six playable call types | PASS | Six scam scenarios plus genuine delivery in `server/scenarios/*.json`; `bank_kyc_app` variant is an additional 7th scenario. |
| 3 | Scoring examples 100, 75, 50, 28 | PASS | `server/test_phase1.py::test_scoring_examples_direct` and `test_trap_give_scoring_example_28`; all four exact scores asserted. |
| 4 | Hint penalty and pass mark | PASS | `server/rules.py` pass mark 70 and hint −5; `server/test_phase1.py::test_hint_once_per_caller_line`. |
| 5 | Trap detection and scoring | PASS | `server/game.py` trap handling; `server/test_phase1.py::test_trap_give_scoring_example_28`. |
| 6 | Sensei report generation and fallback | PASS | `server/test_phase1.py::test_sensei_retry_and_fallback`; fake provider validates retry then deterministic fallback. Live Sarvam Sensei is not retested (see PARTIAL below). |
| 7 | All 11 languages | PASS | `server/test_languages.py`; `content/_missing_report.json` reports 0 missing strings. Native-speaker review is a separate PARTIAL item. |
| 8 | Multiscript safety filtering | PASS | `server/test_phase2.py::test_multiscript_org_detection`; `server/safety.py`. |
| 9 | Unsafe AI response regeneration | PASS | `server/test_phase2.py::test_regenerate_unsafe_caller_once` and `test_regenerate_fails_then_safe_fallback`. |
| 10 | Player abuse handling | PASS | `server/test_phase2.py::test_abuse_detection` and `test_abusive_player_ends_call`. |
| 11 | All technical error states | **PARTIAL** | Server covers 402/429/503, TTS caption-only, technical failure, pause/resume, unsafe caller, referee leak. Missing/untested UI behaviour: 6-second slow-reply “The line is weak” retry; “I didn’t catch that” no-catch path; mic-blocked UI test; invalid-referee UI test. Files: `web/src/api.js` has a 20-second timeout, not 6 seconds; `web/src/App.jsx` has unused `line_weak` string; `content/*.json` has no `no_catch` / `input_masked` keys. |
| 12 | 30-minute call resumption | PASS | `server/test_phase2.py::test_resume_pause_and_expiry`; `CALL_TTL_MINUTES=30` in `server/app.py`. |
| 13 | PWA installation and offline functionality | PASS | `web/tests/test_phase3.mjs`; manifest, service worker, icons and offline shell served by `server/app.py`. |
| 14 | Hands-free recording | PASS | `web/tests/test_phase5.mjs` uses a speech-then-silence clip; VAD auto-stops recording. 30-second cap remains. |
| 15 | Demo backup | **PARTIAL** | `web/public/demo-backup.wav` is a generated tone clip plus `web/public/demo-backup.txt`; not a scripted spoken backup call. `web/src/App.jsx::ErrorOverlay` shows backup only for 402/503; no multi-turn scripted call and no UI test of the 402/503 path. `server/app.py` reads `DEMO_BACKUP` but does not gate the route with it. |
| 16 | Accessibility | **PARTIAL** | 16px base, 48px small buttons, aria labels, captions default, contrast fix and reduced motion pass (`web/tests/test_phase5.mjs`). Missing: tap-to-start/tap-to-stop alternative to holding the mic (`web/src/App.jsx` mic handlers only use pointer down/up); exhaustive screen-reader-label audit; not all controls were checked. |
| 17 | API security and environment configuration | PASS | `server/test_server.py::test_key_never_in_responses`; no key in `web/src` or `web/dist`; `SARVAM_API_KEY`, `MAX_CALLS_PER_DEVICE_PER_DAY`, `CALL_TTL_MINUTES`, `DEMO_BACKUP` read in `server/app.py`. Note: daily limit is per client-supplied visitor id; clearing storage resets it. |
| 18 | Mobile responsiveness | PASS | Audit at 320, 390 and 430 px showed no horizontal overflow on home/settings; Phase 3/4/5 browser tests run at 390 px. Not tested on a physical low-cost Android phone. |

## Extra verification

| Requirement | Status | Evidence / remaining work |
|---|---|---|
| No API keys exposed in frontend | PASS | Grep of `web/src` and `web/dist`; `test_key_never_in_responses`. |
| No unnecessary real personal information stored | PASS | `localStorage` stores only visitor UUID, language, settings, belt, scores and scenario/score/date history; no names, phone numbers or contacts. |
| Audio not stored | PASS | Server sends audio bytes to Sarvam and does not write player audio to disk; only the static backup asset exists. |
| Long account-like number masked | **FAIL** | No masking logic exists in `server/app.py` or `server/rules.py`; transcript text is returned and stored in call memory unmasked. PDF p18/p21 requires masking long digit runs. Remaining: add masking before storage/return and a test. |
| Progress stays on-device | PASS | `web/src/App.jsx` uses `localStorage` (`scamdojo.proto.v1`); no progress API. |
| Daily call limits work | PASS | `server/test_phase1.py::test_daily_limit_new_api`; `server/app.py::_record_call`. |
| Delete Progress works | PASS | Browser audit accepted confirm dialog and reset `localStorage` to default. |
| Challenge and Elder Mode still work | PASS | `web/tests/test_phase3.mjs` checks challenge hash banner and Elder Mode class/hidden score. |
| Share card | **PARTIAL** | `web/src/App.jsx::shareCard` creates a canvas image with belt and score, no transcript/audio; no automated download test. |
| Report headline and tip read aloud automatically | **PARTIAL** | `web/src/App.jsx::renderReport` has a manual speaker button only; no automatic read-aloud effect. |
| Sounds: ringtone, connect, end, belt | **FAIL** | `useRingtone` is defined in `web/src/App.jsx` but never called; no connect/end/belt sound cues. Mute setting exists. |
| Usage events with timings | **FAIL** | `server/game.py` stores `ms_stt/ms_llm/ms_tts` on turns, but `server/app.py` has no usage-event log for call started, trap choice, call ended, report viewed, replay, help opened or error code. |
| Native-speaker review of 11 languages | **PARTIAL** | Automated translation/content checks pass; no native-speaker review recorded. |
| Five-person usability test (2 over 60) | **FAIL** | Not performed. |
| Reply-time measurement on low-cost Android | **PARTIAL** | Timings are stored on turns; no median/slowest-5% measurement on a low-cost Android phone and mobile data. |
| Sarvam usage-policy confirmation / legal advice | **PARTIAL** | Not confirmed or documented. |
| Live Sarvam end-to-end after final translations | **PARTIAL** | Earlier live tests passed; final live TTS/STT/caller/Sensei not rerun because credits were exhausted. |
| P2 features | **FAIL / deferred** | F25 interrupt caller, F27 daily challenge, F28 family-emergency scenario, F29 native Android, F30 group results are not implemented (P2, outside v1). F26 challenge link is implemented. |

## Exact remaining work for PARTIAL/FAIL

1. **Transcript masking** — `server/app.py` (`_transcribe_bytes`, `api_turn`, `api_stt`) and `server/rules.py`: mask long digit/account-like runs before storing in `Call.turns` and before returning; add test in `server/test_phase2.py`.
2. **Technical error states** — `web/src/api.js`: 6-second weak-line timeout and one retry; `web/src/App.jsx`: use `line_weak`, add no-catch state; add `no_catch` and `input_masked` to `content/*.json`; add UI tests for mic blocked, nothing heard, invalid referee, slow reply.
3. **Demo backup** — `web/public/demo-backup.wav`: replace generated tone clip with a scripted spoken backup call; `web/src/App.jsx::ErrorOverlay`: play full scripted backup and test 402/503; `server/app.py`: gate `/demo-backup.wav` with `DEMO_BACKUP`.
4. **Accessibility** — `web/src/App.jsx` mic controls: add tap-to-start/tap-to-stop; audit every control for an accessible name; add automated check.
5. **Sounds** — `web/src/App.jsx`: call `useRingtone` and add connect/end/belt sounds tied to `P.settings.sounds`; test mute.
6. **Report auto-read** — `web/src/App.jsx::renderReport`: add effect that speaks headline and tip once; test.
7. **Usage events** — `server/app.py`: add event logger for call started, turn timings, trap choice, call ended, report viewed, replay, help opened and error code; no text or audio.
8. **Release validation** — native-speaker review for all 11 languages; five-person usability test; low-cost Android timing; Sarvam policy/legal confirmation; final live Sarvam smoke test.
9. **P2** — implement or explicitly defer F25, F27, F28, F29 and F30.

## Production-readiness statement

Do not release as production-ready until items 1-9 above are resolved or explicitly accepted. The automated test suite is green, but the privacy masking gap, incomplete error handling, incomplete backup, missing sounds/usage logging and missing human validation are release blockers.
