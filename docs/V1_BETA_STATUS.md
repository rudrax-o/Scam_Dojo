# Scam Dojo — V1 Beta Status

Date: 2026-12-26
Status: **Controlled offline beta — conditional go. Live Sarvam beta — BLOCKED.**

## Readiness
| Area | Status | Notes |
|---|---|---|
| Offline app | PASS | All automated tests, build, offline verification pass |
| Multilingual support | PASS (automated) / PARTIAL (human) | 11 languages, 0 missing strings; native-speaker review not done |
| Multilingual demo backup | PASS | 11 language audio + transcript + VTT; local voices |
| Security | PASS for High / accepted Medium/Low | High H1–H6 fixed; secret validation, HSTS, CSP and edge config prepared; deployed HTTPS/edge not verified |
| Privacy | PASS | Masking, no audio storage, no accounts, Delete Progress, consent notice |
| Live Sarvam | BLOCKED | 402 no credits; no live claim |
| Configuration validation | PASS | Production rejects missing/weak `VISITOR_TOKEN_SECRET`; tests pass |
| Usability | NOT RUN | Protocol and templates ready |
| Android device testing | NOT RUN | Plan and checklist ready; simulated browser checks only |
| Native-speaker review | NOT DONE | Review pack ready; translations not approved |
| Production readiness | NOT CLAIMED | Beta only |

## What testers can use now
- Offline demo mode on port 8000 / HTTPS host.
- 11 languages, all scenarios, scoring, report, Learn, Get Real Help, Elder Mode, challenge links, PWA install and offline shell.
- Multilingual demo backup audio with captions/transcript.
- Accessibility controls and tap/keyboard mic controls.

## Known limitations
- Live Sarvam cannot be tested until credits are restored.
- Demo backup audio uses local Piper/eSpeak voices; native-speaker audio review is pending.
- Physical Android performance/battery/memory not measured.
- Medium/Low security residuals: deployed HTTPS/HSTS and edge rate limiter not verified; CSP inline styles accepted; in-memory counters reset on restart.
- P2 features (interrupt caller, daily challenge, family-emergency scenario, native Android, group results) are not in v1.

## Required before public launch
1. Restore Sarvam credits and run `server/verify_live.py --mode live` until all checks pass.
2. Complete native-speaker review for every launch language.
3. Complete five usability sessions and record actual results.
4. Complete physical low-cost Android testing.
5. Deploy the nginx edge limiter, set shared `VISITOR_TOKEN_SECRET`, and verify HTTPS/HSTS/certificate on the host.
6. Resolve or formally accept remaining Medium/Low security risks.

## Evidence
- Server tests: 9 + 9 + 11 + 4 + 6 + 6 + 7 PASS.
- Browser tests: Phase 3 6 PASS; Phase 4 PASS; Phase 5 PASS; Phase 7 8 PASS.
- Production build: PASS.
- Offline verification: PASS.
- Live verification: BLOCKED (402).
