# Scam Dojo — V1 Release Readiness

Date: 2026-12-26. Scope: controlled public beta preparation.

## Verdict

**Conditionally ready for an offline/local beta; NOT ready for a live Sarvam public beta.**
All local automated tests pass. Live Sarvam verification is **BLOCKED** by exhausted credits. Native-speaker review, five-person usability testing and physical Android testing are **NOT RUN**. Do not describe the app as production-ready.

## Release readiness matrix

| Area | Status | Evidence / remaining work |
|---|---|---|
| Multilingual demo backup | **PASS** (implementation/offline) | 11 language audio files `web/public/demo-backup-<lang>.wav` plus `.txt` and `.vtt`; caller + player dialogue from translated content; Piper voices for 9 languages, local eSpeak voices for Punjabi and Odia; captions/transcript; error overlay labels it scripted practice, not live AI; no Sarvam access needed. Native-speaker audio review is still pending. |
| Live Sarvam verification | **BLOCKED** | `server/verify_live.py --mode live`: all checks returned 402 no credits. Offline mode PASS. See `LIVE_SARVAM_TEST_REPORT.md`. |
| Language quality | **PARTIAL** | `MULTILINGUAL_REVIEW_PACK.md` created for all 11 languages with opening, signs, refusal, caller response, report and Get Real Help. Native-speaker review is **NOT DONE**; translations are not native-speaker approved. |
| Usability testing | **PARTIAL** | `USABILITY_TEST_PROTOCOL.md` created for 5 participants (2 over 60); **NOT RUN**; no participant results fabricated. |
| Android performance | **PARTIAL** | `ANDROID_TEST_PLAN.md` created; physical low-cost Android tests **NOT RUN**. Simulated browser checks at 320/390/430 px pass; those are not device measurements. |
| Security/privacy | **PASS for High issues / PARTIAL residual** | `SECURITY_AUDIT.md`: signed visitor cookie, call owner checks, authenticated live endpoints, text cap, per-IP/visitor rate limits and `/api/events` auth are fixed and tested. Residual Medium/Low: edge rate limit, shared `VISITOR_TOKEN_SECRET`, HTTPS/HSTS, in-memory counter caps, CSP inline styles. |
| Automated tests | **PASS** | Server: 9 + 9 + 11 + 4 + 6 + 6 tests; browser: Phase 3 6, Phase 4, Phase 5, Phase 7 8; production build PASS; mobile overflow PASS. |
| Existing features preserved | **PASS** | Elder Mode, challenge links, neon theme, practice box, leaked_secret, 11 languages, 7 scenarios and PWA remain. |
| V1 deliverables | **PASS** | This file, `MULTILINGUAL_REVIEW_PACK.md`, `LIVE_SARVAM_TEST_REPORT.md`, `ANDROID_TEST_PLAN.md`, `SECURITY_AUDIT.md`, updated ZIP. |

## Beta blockers

1. **Live Sarvam credits** — top up and rerun `server/verify_live.py --mode live`; current live path is BLOCKED.
2. **Native-speaker review** — complete the review pack for all 11 languages; do not mark approved until signed off.
3. **Five-person usability test** — run the protocol and record actual results.
4. **Physical Android testing** — run the plan on at least one low-cost device; record actual results separately from simulated checks.
5. **Security residual** — add an edge rate limit, set shared `VISITOR_TOKEN_SECRET`, enforce HTTPS/HSTS and cap in-memory counters before public launch. High issues are fixed.

## What is safe to show in a controlled offline beta

- The full offline demo, all 11 languages, all scenarios, scoring, report card, Learn, Get Real Help, Elder Mode, challenge links, PWA install and offline shell.
- Multilingual demo backup audio/captions.
- Accessibility controls, tap-to-start/stop mic, sounds and transcript masking.
- No live AI claim is made in offline mode; the UI labels Offline demo.

## Required test evidence

- `server/test_server.py` 9 PASS; `test_phase1.py` 9 PASS; `test_phase2.py` 11 PASS; `test_languages.py` 4 PASS; `test_phase5.py` 6 PASS; `test_phase7.py` 6 PASS.
- `web/tests/test_phase3.mjs` 6 PASS; `test_phase4.mjs` PASS; `test_phase5.mjs` PASS; `test_phase7.mjs` 8 PASS.
- `cd web && npx vite build` PASS.
- `python3 server/verify_live.py --mode offline` PASS; `--mode live` BLOCKED (402).

## Recommendation

Proceed with a **controlled offline beta** only after accepting the security residual risks and starting native-speaker review. Do not open the live Sarvam beta or call the release production-ready until live verification, native-speaker review, usability testing and physical Android testing are complete.
