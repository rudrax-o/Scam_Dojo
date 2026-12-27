# Scam Dojo — Security Sign-Off

Date: 2026-12-26
Scope: controlled offline beta.

## Engineering sign-off

**Status: PASS for High issues; accepted Medium/Low residual risks; NOT a full production security certification.**

| Item | Status | Evidence |
|---|---|---|
| Critical issues | PASS — none found | `SECURITY_AUDIT.md` |
| High issues H1–H6 | PASS — fixed and regression-tested | `server/test_security.py` 7 PASS; all suites pass |
| Medium M2 HTTPS/HSTS | PASS in code; deployment must terminate HTTPS | HSTS when HTTPS/`X-Forwarded-Proto: https`; cookie Secure |
| Medium M3 memory caps | PASS — pruned/capped maps | `test_rate_maps_and_visitor_counters_are_pruned_and_capped` |
| Low L1 HSTS | PASS in code | HSTS header test |
| Low L2 Permissions-Policy | PASS | Header test |
| Medium M1 CSP inline styles | ACCEPTED for beta | React inline styles; scripts remain `'self'` |
| Medium M4 usage-event retention | ACCEPTED for beta | In-memory bounded deque; no PII |
| Medium M5 live provider privacy | ACCEPTED with disclosure | Consent screen; offline sends nothing |
| Medium M6 shared visitor secret | CONDITION | Production must set `VISITOR_TOKEN_SECRET` |
| Medium M7 edge rate limit | CONDITION | Add edge/proxy limiter before public beta |
| Low L3 legacy endpoints | ACCEPTED | Protected by token/rate/owner checks |

## Conditions for controlled beta
1. Serve over HTTPS and set HSTS at the proxy.
2. Set a shared `VISITOR_TOKEN_SECRET`.
3. Add an edge/proxy rate limit.
4. Keep live Sarvam disabled until credits and live verification are available.
5. Complete native-speaker, usability and physical Android testing before public launch.

## Tests performed
- `server/test_security.py`: 7 PASS.
- Server suites: 9 + 9 + 11 + 4 + 6 + 6 PASS.
- Browser suites: Phase 3 6 PASS; Phase 4 PASS; Phase 5 PASS; Phase 7 8 PASS.
- Production build: PASS.

## Remaining risks
Application-level limits are not an edge limiter; in-memory counters reset on restart; CSP allows inline styles; live provider privacy is disclosed but not independently audited; live Sarvam verification is BLOCKED by 402 credits.
