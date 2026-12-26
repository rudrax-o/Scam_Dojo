"""Two clearly separated verification modes for Scam Dojo.

Usage:
  python3 server/verify_live.py --mode offline
  SARVAM_API_KEY=... python3 server/verify_live.py --mode live

The live mode never prints the key. If the account has no credits, it reports
the verification as BLOCKED instead of pretending it passed.
"""
import argparse
import os
import sys
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PROJECT = ROOT.parent


def offline_check():
    print("MODE: OFFLINE DEMO")
    print("Sarvam calls: disabled")
    try:
        sys.path.insert(0, str(ROOT))
        import app as srv
        import game
        print("health.mode:", "live" if srv.is_live() else "offline")
        print("scenarios:", len(game.SCENARIOS))
        print("languages:", len(srv.LANGUAGES))
        print("RESULT: OFFLINE MODE VERIFIED (no live AI claim)")
    except Exception as exc:  # noqa: BLE001
        print("RESULT: OFFLINE CHECK FAILED:", type(exc).__name__, str(exc)[:200])
        return 1
    return 0


def _short_wav(src: Path, dst: Path, seconds: float = 4.0) -> Path:
    with wave.open(str(src), "rb") as r:
        params = r.getparams()
        frames = r.readframes(min(r.getnframes(), int(params.framerate * seconds)))
    with wave.open(str(dst), "wb") as w:
        w.setparams(params)
        w.writeframes(frames)
    return dst


def live_check():
    print("MODE: LIVE SARVAM")
    key = (os.environ.get("SARVAM_API_KEY") or "").strip()
    if not key:
        print("RESULT: BLOCKED — SARVAM_API_KEY is not set")
        return 2
    try:
        from sarvamai import SarvamAI
    except Exception as exc:  # noqa: BLE001
        print("RESULT: BLOCKED — sarvamai SDK unavailable:", type(exc).__name__)
        return 2
    c = SarvamAI(api_subscription_key=key)
    results = {}
    blocked = False
    def record(name, fn):
        nonlocal blocked
        try:
            out = fn()
            results[name] = "PASS"
            print(name + ": PASS")
            return out
        except Exception as exc:  # noqa: BLE001
            status = getattr(exc, "status_code", None) or getattr(exc, "status", None)
            if status == 402 or "402" in str(exc) or "insufficient_quota" in str(exc):
                blocked = True
                results[name] = "BLOCKED (402 no credits)"
                print(name + ": BLOCKED (402 no credits)")
            else:
                results[name] = "FAIL " + type(exc).__name__ + " " + str(exc)[:160]
                print(name + ": FAIL", type(exc).__name__, str(exc)[:160])
    # Auth + caller/referee/Sensei model smoke.
    def chat_smoke(model, max_tokens=20):
        r = c.chat.completions_v2(model=model, messages=[{"role": "user", "content": "Reply with OK."}], temperature=0, max_tokens=max_tokens)
        return r
    record("auth_chat_sarvam_105b", lambda: chat_smoke("sarvam-105b"))
    record("caller_sarvam_105b_conversations", lambda: chat_smoke("sarvam-105b-conversations"))
    def json_smoke(model, prompt):
        r = c.chat.completions_v2(model=model, messages=[{"role": "user", "content": prompt}], temperature=0, max_tokens=200)
        assert getattr(r, "choices", None)
        return r
    record("referee_sarvam_105b", lambda: json_smoke("sarvam-105b", 'Return JSON: {"move":"refused","leaked_secret":false,"distress":false,"signs_named":[]}'))
    record("sensei_sarvam_105b", lambda: json_smoke("sarvam-105b", 'Return JSON with headline, best_moment, risky_moment, better_reply, tip.'))
    # TTS: all 11 supported configurations via the app voice map (v4, with v3 for Odia/Malayalam/Gujarati/Punjabi/Tamil).
    try:
        sys.path.insert(0, str(ROOT))
        import app as srv
        for lang in srv.LANGUAGES:
            model, speaker = srv.choose_voice(lang, "male")
            def tts_smoke(model=model, lang=lang, speaker=speaker):
                r = c.text_to_speech.convert(text="This is a practice call.", language_code=lang, speaker=speaker, model=model, output_audio_codec="mp3")
                assert getattr(r, "audios", None)
                return r
            record(f"tts_{lang}_{model}_{speaker}", tts_smoke)
    except Exception as exc:  # noqa: BLE001
        print("tts_language_configurations: FAIL", type(exc).__name__, str(exc)[:160])
    # STT with a short spoken segment from the backup recording.
    src = PROJECT / "web" / "public" / "demo-backup.wav"
    if src.exists():
        short = _short_wav(src, PROJECT / "web" / "tests" / "_live_stt_probe.wav")
        data = short.read_bytes()
        def stt_smoke():
            r = c.speech_to_text.transcribe(file=("probe.wav", data, "audio/wav"), model="saaras:v4", mode="codemix", language_code="en-IN", keyterms=["OTP", "KYC", "UPI"])
            assert getattr(r, "transcript", "")
            return r
        record("stt_saaras_v4", stt_smoke)
    else:
        print("stt_saaras_v4: SKIPPED (no demo-backup.wav)")
    if blocked:
        print("RESULT: LIVE VERIFICATION BLOCKED — Sarvam credits unavailable; no live claims made")
        return 2
    if any(v != "PASS" for v in results.values()):
        print("RESULT: LIVE VERIFICATION FAILED")
        return 1
    print("RESULT: LIVE VERIFICATION PASSED")
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["offline", "live"], required=True)
    args = ap.parse_args()
    raise SystemExit(offline_check() if args.mode == "offline" else live_check())
