# Scam Dojo — Deployment Security Guide

Status: **configuration guidance; HTTPS and edge rate limiting were not verified in a live deployed environment from this sandbox.** Do not claim them verified until you run the checks below on the real host.

## 1. Environment variables

Use `.env.example` (placeholders only) or your host's secret manager. Never commit a real secret.

| Variable | Production requirement |
|---|---|
| `SCAM_DOJO_ENV` | `production` or `beta` enables strict config validation. |
| `VISITOR_TOKEN_SECRET` | Required in production; at least 32 characters, high entropy, shared across instances. Generate with `python3 -c "import secrets; print(secrets.token_hex(32))"`. |
| `SARVAM_API_KEY` | Only if live Sarvam mode is approved; leave empty for offline beta. |
| `MAX_CALLS_PER_DEVICE_PER_DAY` | Default 20. |
| `CALL_TTL_MINUTES` | Default 30. |
| `MAX_TEXT_CHARS` | Default 2000. |
| `API_RATE_LIMIT_PER_MINUTE` | Application per-IP default 300. |
| `MAX_VISITOR_COUNTERS` / `MAX_RATE_KEYS` | In-memory map caps. |
| `DEMO_BACKUP` | Optional; static multilingual backups work without it. |

The server rejects `SCAM_DOJO_ENV=production`/`beta` when `VISITOR_TOKEN_SECRET` is missing, shorter than 32 characters, a known placeholder, or too repetitive. This is covered by `server/test_security.py`.

## 2. HTTPS and HSTS

- Terminate TLS at a reverse proxy (nginx example: `deploy/nginx.scam-dojo.conf.example`).
- Redirect HTTP to HTTPS; never send HSTS on the HTTP server block.
- Use a valid certificate (for example Let's Encrypt) and TLS 1.2/1.3.
- Run Uvicorn with `--proxy-headers` and trusted proxy IPs so `request.url.scheme` is `https`.
- The app emits `Strict-Transport-Security: max-age=31536000; includeSubDomains` only when it sees an HTTPS request. The proxy also emits HSTS on the HTTPS block.
- Do not trust arbitrary `X-Forwarded-Proto` from the public internet; restrict `--forwarded-allow-ips` to your proxy.

## 3. Edge rate limiting

The nginx example adds:
- `limit_req_zone ... rate=300r/m` on `/api/` with `burst=60 nodelay`.
- `limit_conn` 20 per IP.
- `/api/health` is excluded from the API burst budget.
- `429` responses include `Retry-After: 60`.

Application limits remain in place: per-visitor 120 req/min, per-IP 300 API req/min, 20 calls/day per signed visitor. Gameplay, reconnect (`GET /api/calls/{id}`) and resume remain within these limits for normal use. If a legitimate user hits the edge limit, they receive HTTP 429 with `Retry-After`.

## 4. Content Security Policy

The app sends:
```
default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline';
img-src 'self' data: blob:; font-src 'self'; media-src 'self' data: blob:;
connect-src 'self'; frame-ancestors 'none'; frame-src 'none'; object-src 'none';
worker-src 'self'; manifest-src 'self'; base-uri 'self'; form-action 'self'
```
`style-src 'unsafe-inline'` is accepted for beta because React uses inline style attributes. Scripts remain `'self'`. On HTTPS, `upgrade-insecure-requests` is added. Do not add third-party scripts without re-reviewing CSP.

## 5. Verify on the real host

After deploying, check from an external machine:

```bash
curl -sI https://your-host/ | grep -iE 'strict-transport-security|content-security-policy|permissions-policy|x-frame-options'
curl -sI http://your-host/ | head -5          # should redirect to HTTPS
curl -s -o /dev/null -w '%{http_code}\n' https://your-host/api/health
# Repeat API requests to confirm 429 + Retry-After; do not exceed the beta limit.
```

Also check:
- `SCAM_DOJO_ENV=production` without `VISITOR_TOKEN_SECRET` fails to start.
- Certificate chain and renewal.
- Proxy access logs do not contain API keys, transcripts or audio.
- `/api/usage-events` is 404.
- Static PWA and demo backup files load over HTTPS.

## 6. Not verified here

This sandbox has no public HTTPS host or edge proxy. HTTPS, certificate, HSTS-in-deployment and edge rate-limit behavior are **not verified** by the local test suite; only application headers and config validation were tested locally.
