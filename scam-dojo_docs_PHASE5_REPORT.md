# Phase 5 report — gameplay, voice and accessibility

## Status

| Feature | Status | Evidence |
|---|---|---|
| Difficulty caller personalities | Implemented (live caller prompt) | `DIFFICULTY_STYLE` + `CALLER_SYSTEM`; test checks Easy/Medium/Hard prompt text |
| Cyber Desk caller identity | Implemented | `caller_switch` at stuck-parcel stage 3; API `caller_identity`; React updates caller name/org |
| Remote-help-app bank scenario | Implemented | `bank_kyc_app` (7 scenarios), app trap, app stage lines; all 11 content files |
| Block the Number action | Implemented | `n_block` in all 11 content files; option shown for investment; `block` scores 15 |
| Complete identity cards | Implemented | every scenario has fake name, bank, OTP and account |
| Hands-free VAD auto-stop | Implemented | Web Audio analyser in `useRecorder`; browser test with speech-then-silence clip |
| 30-second countdown | Implemented | `rec-meter` + `mm:ss` countdown; 30s hard cap |
| Recorded demo backup | Implemented (audio + transcript) | `/demo-backup.wav`, `/demo-backup.txt`, 402/503 overlay button |
| Min 16px body text | Implemented | `#cabinet --base:16px`; browser test |
| Min 48px touch targets | Implemented | `.pxbtn.small` min-height 48px; browser test |
| Screen-reader labels | Implemented | aria-labels on controls; browser test finds labels |
| Captions default | Implemented | `settings.captions: true`; call screen captions present |
| Accessible contrast | Implemented | white-on-dark and black-on-yellow/cyan/lime/green; pink/red/purple buttons changed to black text |
| Reduced motion | Implemented | `body.reduce-motion` + `prefers-reduced-motion` CSS; browser test |

## Notes

- The live caller prompt now changes personality by difficulty. Offline scripted mode keeps the existing stage lines.
- The backup asset is a generated audio clip plus a transcript; a spoken Sarvam TTS recording could not be produced because the key credits were exhausted.
- Server tests: `server/test_phase5.py` (6 tests). Browser tests: `web/tests/test_phase5.mjs`.
