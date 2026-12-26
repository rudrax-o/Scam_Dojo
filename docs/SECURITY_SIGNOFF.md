# Scam Dojo — Security Sign-Off

Date: 2026-12-26
Scope: controlled offline beta.

## Engineering sign-off

**Status: PASS for High issues; accepted Medium/Low residual risks; NOT a full production security certification.**

| Item | Status | Evidence |
|---|---|---|
| Critical issues | PASS — none found | `SECURITY_AUDIT.md` |
| High issues H1–H6 | PASS — fixed and regression-tested | `server/test_security.py` 7 PASS; all suites pass |
| Medium M2 HTTPS/HSTS | PASS in code; NOT VERIFIED on host | HSTS only when request is HTTPS; nginx example; verify certificate/HSTS on host |
| Medium M3 memory caps | PASS — pruned/capped maps | `test_rate_maps_and_visitor_counters_are_pruned_and_capped` |
| Low L1 HSTS | PASS in code; host verification pending | HSTS header test; nginx example |
| Low L2 Permissions-Policy | PASS | Header test |
| Medium M1 CSP inline styles | ACCEPTED for beta | CSP tightened; inline styles remain; scripts `'self'` |
| Medium M4 usage-event retention | ACCEPTED for beta | In-memory bounded deque; no PII |
| Medium M5 live provider privacy | ACCEPTED with disclosure | Consent screen; offline sends nothing |
| Medium M6 shared visitor secret | PASS in code / condition | Production/beta rejects missing/weak secrets; set shared `VISITOR_TOKEN_SECRET`; tests added |
| Medium M7 edge rate limit | CONFIG PROVIDED / NOT VERIFIED | nginx example in `deploy/nginx.scam-dojo.conf.example`; verify on host |
| Low L3 legacy endpoints | ACCEPTED | Protected by token/rate/owner checks |

## Conditions for controlled beta
1. Serve over HTTPS and verify HSTS/certificate on the host.
2. Set a shared `VISITOR_TOKEN_SECRET` (production rejects missing/weak values).
3. Deploy and test the edge/proxy rate limiter from `deploy/nginx.scam-dojo.conf.example`.
4. Keep live Sarvam disabled until credits and live verification are available.
5. Complete native-speaker, usability and physical Android testing before public launch.

## Tests performed
- `server/test_security.py`: 9 PASS.
- Server suites: 9 + 9 + 11 + 4 + 6 + 6 PASS.
- Browser suites: Phase 3 6 PASS; Phase 4 PASS; Phase 5 PASS; Phase 7 8 PASS.
- Production build: PASS.

## Remaining risks
HTTPS/HSTS and edge rate limiting are configured but **not verified in a deployed environment**; in-memory counters reset on restart; CSP allows inline styles; live provider privacy is disclosed but not independently audited; live Sarvam verification is BLOCKED by 402 credits.
