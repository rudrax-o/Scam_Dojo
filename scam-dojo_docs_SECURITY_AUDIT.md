# Scam Dojo — Security and Privacy Audit

Date: 2026-12-26. Scope: server, web client, content and deployment config.
This revision records the beta-readiness security fixes and the remaining risks.

## Summary

| Area | Status | Notes |
|---|---|---|
| API key protection | PASS | `SARVAM_API_KEY` is read only in `server/app.py`; no key in `web/src`, `web/dist` or responses. `test_key_never_in_responses` passes. |
| Server-side call state | PASS | Stages, scoring, traps, hints and endings are server-owned in `server/game.py`; calls are in memory with 30-minute TTL. |
| Transcript masking | PASS | `server/rules.py::mask_sensitive_numbers` masks 6+ digit runs, spaced/hyphenated numbers, OTP/account context and `DEMO-*` IDs before storage/display; report and Sensei fields masked. |
| Usage-event data | PASS | Allowlisted fields only; no transcript/audio/visitor data. Public `GET /api/usage-events` removed. |
| Data retention | PASS (in-memory bounded) | Calls expire after 30 minutes; usage events are bounded at 5000; daily counters and rate maps are pruned and capped. |
| Delete Progress | PASS | Settings confirm dialog clears `localStorage` progress and resets the UI; server call state is separate and expires by TTL. |
| Audio handling | PASS | Player audio is sent to Sarvam and never written to disk; `MAX_AUDIO_BYTES` caps uploads; only static demo backups are stored. |
| Rate limiting | PASS (application level) | Signed visitor token + 20 calls/day; per-visitor 120 req/min; per-IP 300 API req/min; provider 429/402/503 mapping. Edge rate limiting is still recommended. |
| CORS and API security | PASS (same-origin) | No permissive CORS middleware; same-origin by default. CSP, `X-Frame-Options: DENY`, `X-Content-Type-Options`, `Referrer-Policy`; call endpoints require owner token. |

## Original issues, classification, fixes and tests

| ID | Original issue | Class | Real-world impact | Fix implemented | Files changed | Tests |
|---|---|---|---|---|---|---|
| H1 | `visitor_id` was client-controlled; clearing storage or changing it bypassed the 20 calls/day limit. | **High** | A user or bot could make unlimited live calls, spending the owner's Sarvam credits. | Server-issued HMAC-signed HttpOnly visitor cookie (`scamdojo_vid`); client-supplied `visitor_id` ignored for rate limiting. Per-visitor 120 req/min and per-IP 300 API req/min added. `VISITOR_TOKEN_SECRET` configurable. | `server/app.py`, `server/.env.example` | `test_signed_cookie_blocks_visitor_id_spoofing`, `test_per_ip_rate_limit`; all suites pass |
| H2 | Call state was bearer-by-ID: anyone with a `call_id` could read, turn, end or delete it. | **High** | Leaked call ID could expose transcript/report or let another person end/manipulate a call. | `_owned_call()` requires a valid signed visitor cookie and matches `call.visitor_id`; all call endpoints use it. | `server/app.py` | `test_call_state_requires_owner_token` |
| H3 | Live proxy endpoints `/api/stt`, `/api/tts`, `/api/caller`, `/api/turn` accepted requests without a visitor token. | **High** | Cost abuse and resource exhaustion against Sarvam and the server. | Require valid signed visitor token + per-visitor rate limit; legacy caller/turn also check `CALL_STATE` owner. `/api/health` issues the cookie for the first load. | `server/app.py` | `test_live_endpoints_require_visitor_token`; existing live tests updated to acquire cookie |
| H4 | Turn text and live request fields had no strict length cap. | **High** | Large request bodies could cause memory/CPU abuse or expensive model calls. | `MAX_TEXT_CHARS=2000`; `api_call_turns` returns 413 above limit; Pydantic max length on `CallerReq.player_text`, `scripted_line`, `TTSReq.text`; `EventReq` IDs capped. | `server/app.py`, `server/.env.example` | `test_turn_text_size_cap`; existing suites pass |
| H5 | No per-IP/global rate limit. | **High** | Distributed call/API abuse could exhaust credits or overload the server. | Added per-IP API rate limit (default 300/min) and per-visitor rate limit (120/min). Edge/proxy rate limiting is still recommended. | `server/app.py`, `server/.env.example` | `test_per_ip_rate_limit` |
| H6 | `POST /api/events` was unauthenticated and accepted arbitrary call IDs. | **High** | Event spam and possible metadata pollution; no transcript was accepted but abuse was possible. | Requires signed visitor cookie; if `call_id` is supplied it must belong to that visitor. | `server/app.py` | `test_live_endpoints_require_visitor_token`; `test_usage_events_and_no_sensitive_data` |
| M1 | CSP allows inline styles (`style-src 'unsafe-inline'`) because React uses style attributes. | **Medium** | A future injected inline style could be rendered; scripts remain `'self'`. | CSP tightened with `object-src 'none'`, `frame-src 'none'`, `worker-src 'self'`, `manifest-src 'self'`, `font-src 'self'`, and HTTPS `upgrade-insecure-requests`; inline styles remain accepted for beta. | `server/app.py` | `test_security_headers_https_and_permissions_policy` |
| M2 | HTTPS/HSTS is deployment-side. | **Medium** | Without HTTPS, microphone/service worker fail and traffic could be intercepted. | HSTS added only when the app sees HTTPS (`request.url.scheme == "https"`); nginx HTTPS example in `deploy/nginx.scam-dojo.conf.example`; cookie `Secure` on HTTPS. **Not verified on a deployed host.** | `server/app.py`, `deploy/nginx.scam-dojo.conf.example`, `docs/DEPLOYMENT_SECURITY_GUIDE.md` | `test_security_headers_https_and_permissions_policy`; deployed HTTPS not tested |
| M3 | `CALLS_BY_VISITOR` daily counter has no size cap. | **Medium** | Many unique visitor tokens could grow memory. | `_prune_visitor_counters()` drops previous-day entries and caps at `MAX_VISITOR_COUNTERS`; `_prune_rate_maps()` drops expired buckets and caps `IP_REQUESTS`/`VISITOR_REQUESTS` at `MAX_RATE_KEYS`. | `server/app.py`, `server/.env.example` | `test_rate_maps_and_visitor_counters_are_pruned_and_capped` |
| M4 | Usage events are in-memory deque (max 5000), not persisted. | **Low** | No long-term retention; restart clears them. | Documented; no PII logged. | `server/game.py` | `test_usage_events_and_no_sensitive_data` |
| M5 | Live calls send audio/transcript to Sarvam. | **Medium** | Third-party processing of voice/text. | Consent screen discloses Sarvam; offline mode sends nothing; no audio stored locally. | `web/src/App.jsx`, `server/app.py` | Offline demo test; no live provider privacy test |
| M6 | `VISITOR_TOKEN_SECRET` defaults to a random per-process secret. | **Medium** | Tokens/daily counters reset on restart; multi-instance deployments need shared secret. | Production/beta mode rejects missing, short, placeholder or weak secrets; development still generates a random secret. `.env.example` and deployment guide added. | `server/app.py`, `server/.env.example`, `.env.example` | `test_visitor_secret_configuration_validation`, `test_production_import_rejects_missing_secret` |
| M7 | No edge/global rate limit beyond application limits. | **Medium** | Botnet traffic could still reach the server. | nginx example with 300r/m, burst 60, 20 connections/IP and `/api/health` exemption; app limits retained. **Edge limiter not verified in a deployed environment.** | `deploy/nginx.scam-dojo.conf.example`, `docs/DEPLOYMENT_SECURITY_GUIDE.md` | `test_per_ip_rate_limit` (app level); edge not tested |
| L1 | No HSTS header. | **Low** | First request could be HTTP before redirect. | HSTS header added on HTTPS requests (`Strict-Transport-Security`); still set HSTS at the proxy as well. | `server/app.py` | `test_security_headers_https_and_permissions_policy` |
| L2 | No explicit `Permissions-Policy` header. | **Low** | Browser feature policy could be tightened. | `Permissions-Policy: microphone=(self), camera=(), geolocation=()` added. | `server/app.py` | `test_security_headers_https_and_permissions_policy` |
| L3 | Legacy `/api/calls/start`, `/api/turn`, `/api/caller` endpoints remain. | **Low** | Larger surface; now token/rate/owner protected. | Kept for compatibility; protected. | `server/app.py` | Existing tests pass with token |

## Fix details

- **Signed visitor cookie**: `scamdojo_vid` is HttpOnly, SameSite=Lax, Secure when HTTPS, 30-day max age, HMAC-SHA256 signature with timestamp. `X-Visitor-Token` is also accepted for API clients. Invalid/tampered tokens are rejected.
- **Owner check**: every `/api/calls/{id}` endpoint returns 404 for a non-owner; missing token returns 401.
- **Rate limits**: `IP_REQUESTS` 300 API requests/min per IP; `VISITOR_REQUESTS` 120 requests/min per visitor; daily call limit remains 20 per signed visitor.
- **Text caps**: `MAX_TEXT_CHARS` 2000; TTS text 2500; event IDs 64 chars.
- **Security headers**: CSP, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`; API `Cache-Control: no-store`.
- **Removed exposure**: public `GET /api/usage-events` removed; tests inspect `game.get_usage_events()` internally.

## Tests performed

- `python3 server/test_security.py` — **9 PASS** (spoofed visitor, owner check, unauthenticated live endpoints, text cap, per-IP rate limit, HTTPS/Permissions-Policy headers, map pruning/caps, secret validation, production import rejection).
- `python3 server/test_server.py` — 9 PASS.
- `python3 server/test_phase1.py` — 9 PASS.
- `python3 server/test_phase2.py` — 11 PASS.
- `python3 server/test_languages.py` — 4 PASS.
- `python3 server/test_phase5.py` — 6 PASS.
- `python3 server/test_phase7.py` — 6 PASS.
- Browser: `test_phase3.mjs` 6 PASS, `test_phase4.mjs` PASS, `test_phase5.mjs` PASS, `test_phase7.mjs` 8 PASS.
- Production build: `npx vite build` PASS.
- Tests were updated only to acquire the signed visitor cookie and to bind legacy `CALL_STATE` fixtures to that cookie; no security assertions were removed.

## Remaining risks

1. Application rate limits are not a substitute for an edge/proxy limiter. Add one for public beta.
2. `VISITOR_TOKEN_SECRET` defaults to a random per-process secret. Production must set a shared value; otherwise tokens and daily counters reset on restart and multi-instance cookies fail.
3. HTTPS/HSTS must still be enforced at the proxy; the app sets HSTS only when it sees HTTPS or `X-Forwarded-Proto: https`.
4. Complete native-speaker, usability and physical Android testing; this audit does not cover those.
5. Live Sarvam verification remains blocked by 402 credits; no live privacy/provider test was possible.
6. CSP still allows inline styles (`style-src 'unsafe-inline'`) because React uses inline style attributes; scripts remain `'self'`.
7. Usage events remain in-memory only (bounded deque) and legacy endpoints remain for compatibility; both are documented and protected.
8. No edge/global rate limit beyond application per-IP/per-visitor limits.

## Recommendation

The High issues identified in this audit are fixed and covered by regression tests. The project is acceptable for a **controlled beta** behind HTTPS with an edge rate limit and a configured `VISITOR_TOKEN_SECRET`, subject to the remaining Medium/Low items and external human validation. It is not fully hardened for a public production launch.
