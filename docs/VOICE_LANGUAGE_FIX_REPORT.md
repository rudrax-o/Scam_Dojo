# Scam Dojo — 11-Language Voice Fix Report

## Root cause
1. Language-selection greetings and offline scripted caller lines used `window.speechSynthesis` (`deviceSpeak`). The test/desktop browser exposed only English and Hindi voices, so the other nine languages were silent even though the app selected the right language and content.
2. Offline scripted calls returned `audio: null`; the frontend fell back to device speech, which has the same missing-voice problem.
3. Language/voice mappings were duplicated across `LANGUAGES`, `LANGUAGE_NAMES`, `VOICE_V4`, `VOICE_V3`, `VOICE_HINGLISH` and `ODIA_CONFIG`; some language/gender combinations used v3 fallbacks without one central contract.
4. `game._fresh_line()` used an English fallback for every non-Hindi language.

## Fixes
- Central `LANGUAGE_CONFIG` in `server/app.py` (language name, TTS model, male/female speaker, STT/realtime codes); `choose_voice`, `tts`, `call_caller`, `api_create_call` and `api_tts` use it and reject unsupported languages instead of silently falling back.
- Explicit valid speaker/model per language and gender; v4 personas for hi, en, bn, ta male, te, gu female, kn, mr, pa male; v3 for ta female, gu male, ml, od, pa female.
- Pre-recorded greeting audio for all 11 languages in `web/public/audio/greet/<lang>.mp3`; `selectLang` plays it before any device-speech fallback.
- Pre-recorded offline caller audio for every unique scripted line in all 11 languages (`web/public/audio/offline/<lang>/<hash>.mp3`, `server/offline_audio.json`). Offline API responses now return base64 audio; frontend plays it and keeps captions in sync.
- Localized `waiting` line for all 11 languages; `game._fresh_line` no longer falls back to English.
- Language tiles now show `OFFLINE DEMO` until live verification; live is not claimed.
- Updated misleading `lang_note_offline` / `lang_note_live` strings in all 11 languages.
- Server mounts `/audio` static assets; `/api/health` reports `live_verified: false`.

## Tests
- `server/test_voice_languages.py` 3 PASS: voice config for all 11, greeting + offline opening/turn audio for all 11, unsupported language rejection.
- `web/tests/test_phase8_languages.mjs` PASS: all 11 tiles play their own `/audio/greet/<lang>.mp3` and show OFFLINE DEMO.
- All existing server/browser suites and production build pass.

## Live Sarvam
Live TTS/STT verification remains **BLOCKED** by 402 credits. Voice mappings are explicitly configured for all 11 languages, but live audio was not verified.
