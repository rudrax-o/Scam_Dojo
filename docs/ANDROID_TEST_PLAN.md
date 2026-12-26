# Scam Dojo — Android Performance and Reliability Test Plan

Status: **plan created; physical-device tests NOT RUN.** Simulated browser results are reported separately and are not a substitute for a real device.

## Devices
- Low-cost Android phone: 2–4 GB RAM, Android 10–13, Chrome.
- Mid-range Android phone as a control.
- Test both a modern 4G/Wi-Fi connection and a throttled 3G/slow connection.

## Test matrix
| Area | Procedure | Pass criterion | Actual result |
|---|---|---|---|
| Microphone permission | First visit; allow, then deny; revisit | Clear prompt; blocked state says “Type your reply instead” | NOT RUN |
| Recording reliability | Hold-to-talk, tap-to-start/stop and VAD auto-stop | Recording starts, stops and sends reliably; 30 s cap works | NOT RUN |
| TTS playback | Caller lines and report read-aloud | Audio plays, captions stay in sync, no autoplay block after user tap | NOT RUN |
| Background/resume | Start call, send app to background, return | “Call paused”; resume works within 30 minutes | NOT RUN |
| PWA install | Chrome menu → Install app | Installs to home screen; opens standalone | NOT RUN |
| Offline demo | Enable airplane mode after first load | Offline shell and offline demo work; no live AI claim | NOT RUN |
| Low internet | Throttle to slow 3G; run a call | Timeout/weak-line retry appears; no duplicate turn | NOT RUN |
| Battery | 15-minute call session; Android battery stats | Record percentage/hour and any wake-lock use | NOT RUN |
| Memory | Android Studio profiler / Chrome remote debugging | No crash; record peak memory and JS heap | NOT RUN |
| Multilingual playback | Play demo backup in each of 11 languages | Audio, captions and transcript match the selected language | NOT RUN |

## Simulated results already observed (not device results)
- Headless Chromium at 320, 390 and 430 px: no horizontal overflow.
- Browser tests pass for PWA installability, offline shell, VAD auto-stop, error states, sounds and accessibility.
- These are **simulated browser checks**, not physical Android measurements.

## Measurement notes
- Record device model, Android version, Chrome version and network type.
- For battery, use Android Settings → Battery usage and note start/end percentage.
- For memory, use Chrome DevTools remote debugging or Android Studio Profiler.
- Report actual results separately from the simulated checks above.

## Device testing checklist
- [ ] PWA installs from Chrome menu and opens standalone.
- [ ] Microphone permission allow/deny/retry flows work.
- [ ] Push-to-talk, tap-to-start/stop and VAD auto-stop work.
- [ ] 30-second countdown and send at 30 seconds work.
- [ ] Caller audio and report read-aloud play after user tap.
- [ ] Background/resume shows “Call paused” and resumes within 30 minutes.
- [ ] Airplane mode/offline demo and offline shell work.
- [ ] 11-language UI and demo backup audio/captions play.
- [ ] No horizontal overflow at 320/360/390/430 px.
- [ ] Battery and memory recorded for a 15-minute session.
- [ ] No crash, no stuck recording, no duplicate turn.

Actual device results: **NOT RUN** — requires physical Android device(s). Simulated Chromium results are separate and not a substitute.
