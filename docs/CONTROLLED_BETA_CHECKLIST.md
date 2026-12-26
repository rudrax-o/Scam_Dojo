# Scam Dojo — Controlled Offline Beta Checklist

Date: 2026-12-26. Use PASS / PARTIAL / FAIL / BLOCKED. Do not tick an item without evidence.

## Pre-beta gates
| Gate | Status | Evidence / action |
|---|---|---|
| Automated server tests | PASS | 9 + 9 + 11 + 4 + 6 + 6 + 7 security tests |
| Automated browser tests | PASS | Phase 3 6; Phase 4; Phase 5; Phase 7 8 |
| Production build | PASS | `cd web && npx vite build` |
| Offline verification | PASS | `python3 server/verify_live.py --mode offline` |
| Live Sarvam verification | BLOCKED | 402 no credits; keep live disabled |
| Security sign-off | PASS for High / accepted Medium/Low | `SECURITY_SIGNOFF.md`; config validation tests pass; set `VISITOR_TOKEN_SECRET`, HTTPS, edge limiter |
| Multilingual demo backup | PASS | 11 language `.wav`, `.txt`, `.vtt`; no Sarvam needed |
| Native-speaker review | NOT DONE | Use `MULTILINGUAL_REVIEW_PACK.md`; do not mark approved |
| Five-person usability test | NOT RUN | Use `USABILITY_TEST_PROTOCOL.md` + `TESTER_FEEDBACK_TEMPLATE.md` |
| Physical Android test | NOT RUN | Use `ANDROID_TEST_PLAN.md` device checklist |
| Privacy/consent notice | PASS | Consent screen and About text; offline demo sends nothing |
| Delete Progress | PASS | Browser audit; clears localStorage and resets |
| Get Real Help / Stop Practice | PASS | Available in all states; 1930 / cybercrime.gov.in / Tele-MANAS |
| Daily limit / rate limits | PASS | Signed visitor cookie; 20/day; per-visitor and per-IP limits |
| Call state TTL | PASS | 30 minutes; owner token required |

## Beta environment checklist
- [ ] HTTPS host with valid certificate.
- [ ] HSTS set at proxy and verified on host (app sets it only when it sees HTTPS).
- [ ] `VISITOR_TOKEN_SECRET` set to a long random shared secret; production rejects missing/weak values.
- [ ] Edge/proxy rate limit configured from `deploy/nginx.scam-dojo.conf.example` and verified on host.
- [ ] `SARVAM_API_KEY` not set for offline-only beta, or set only if live is approved.
- [ ] `DEMO_BACKUP` not required; static demo backup files deployed.
- [ ] Logs contain no API key, transcript, audio, OTP or account number.
- [ ] Tester codes only; no names/phone/email in feedback.
- [ ] Bug reports use `BETA_BUG_REPORT_TEMPLATE.md`.
- [ ] Tester feedback uses `TESTER_FEEDBACK_TEMPLATE.md`.
- [ ] Rollback plan: previous ZIP and server env known.

## Beta scope
- Offline demo mode only; 11 languages; all scenarios; scoring/report; Learn; Get Real Help; Elder Mode; challenge links; PWA install; offline shell; multilingual demo backup.
- No live AI claim while live is disabled. The UI labels Offline demo.

## Exit criteria for beta
- At least 5 usability sessions completed and recorded.
- Native-speaker review completed for each launch language used in beta.
- At least one physical low-cost Android device pass.
- No open Critical/High security or privacy bugs.
- Live Sarvam verification only after credits restored and script passes.

## Rollback
If a beta blocker appears: stop new tester invites, keep the previous ZIP, revert server env to offline, and record the issue in the bug tracker. Do not delete tester feedback.
