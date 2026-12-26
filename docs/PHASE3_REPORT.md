# Phase 3 report — React + Vite frontend and installable PWA

## Files created

- `web/package.json`, `web/package-lock.json`, `web/vite.config.js`, `web/index.html`
- `web/src/main.jsx`, `web/src/App.jsx`, `web/src/api.js`, `web/src/Pixel.jsx`, `web/src/data.js`, `web/src/styles.css`
- `web/src/assets/press.woff2`, `web/src/assets/noto-deva.woff2`
- `web/public/manifest.webmanifest`, `web/public/sw.js`, `web/public/icons/icon-192.png`, `icon-512.png`, `icon-maskable-512.png`
- `web/tests/test_phase3.mjs`
- `web/dist/` — production build
- `docs/PHASE3_REPORT.md`

## Files modified

- `server/app.py` — serves `web/dist` at `/`, `/index.html`, `/manifest.webmanifest`, `/sw.js`, `/assets/*`, `/icons/*`; `/Scam_Dojo.html` stays as legacy fallback.
- `server/Dockerfile` — copies `web/dist`.
- `README.md` — build and PWA instructions.
- `/scratch/output/scam-dojo/` and `scam-dojo.zip`.

## Implemented

- All 15 screens as React components: Splash, Consent, Language, Mic check, Home, Briefing, Incoming, Call, Trap card, Quick debrief, Report, Transcript, Learn, Get real help, Settings. Plus Stop, About, Drill and Challenge support.
- New API wiring: scenarios, start call, text/audio turns, trap, hint, end, debrief, pause/resume, reconnect, STT.
- Removed browser judge/stage/scoring engine; server owns those. Browser keeps UI state, localStorage progress, belt calculation, MediaRecorder, captions, device TTS fallback and the small drill refusal check.
- MediaRecorder push-to-talk (30 s cap), mic check, drill recording; typing fallback on call/mic/drill.
- PWA manifest, service worker, icons, install prompt button, offline app-shell cache.
- Loading, reconnecting, paused, 402/429/503 error overlays with Retry, Stop Practice and Get Real Help.
- Neon Tomb-of-the-Mask theme, Elder mode, challenge links, say-it-back drill, share card, Learn, help routes.

## Tests run

- `cd web && npm run build` → **built successfully**.
- `node web/tests/test_phase3.mjs` → **6 PASS, 0 FAIL**:
  1. React shell loads with neon theme, no console errors.
  2. Consent → language → mic → home flow.
  3. Typing fallback → caller reply → hang up → debrief → report (score 100).
  4. Challenge hash banner.
  5. Elder mode class.
  6. Manifest, icons, service worker active, `Page.getInstallabilityErrors` empty, offline shell reload.
- `python3 server/test_server.py` → 9 PASS.
- `python3 server/test_phase1.py` → 9 PASS.
- `python3 server/test_phase2.py` → 11 PASS.
- `node test_part1.js` → no failures, `ERRORS []`.

## Not checked

- Real phone microphone / HTTPS: headless Chromium used a fake audio device. Push-to-talk recorded and posted to `/turns`; the live STT call returned 503 for the fake audio, and the error overlay (Retry / Stop Practice / Get Real Help) appeared as designed.
- Android/desktop install prompt: Chrome reported zero installability errors and the service worker is active; the actual OS install prompt was not clicked in a real device.
- Full offline gameplay: the app shell loads offline; API calls return a 503 JSON error until the server is reachable (server-side scripted fallback remains the offline path).
