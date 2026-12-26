"""Phase 8: all 11 languages have voice config, greeting audio and offline caller audio."""
import base64
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ["SCAM_DOJO_HTML"] = str(Path(__file__).resolve().parent.parent / "Scam_Dojo.html")
from fastapi.testclient import TestClient
import app as srv
import game

client = TestClient(srv.app)
client.get("/api/health")


def _reset():
    srv.client = None
    srv.CALLS_BY_VISITOR.clear()
    srv.CALL_STATE.clear()
    srv.IP_REQUESTS.clear()
    srv.VISITOR_REQUESTS.clear()
    game.CALLS.clear()


def _is_mp3(b64: str) -> bool:
    raw = base64.b64decode(b64)
    return len(raw) > 1000 and (raw[:3] == b"ID3" or raw[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2"))


def test_every_language_voice_configuration():
    for lang in srv.LANGUAGES:
        for gender in ("male", "female"):
            model, speaker = srv.choose_voice(lang, gender)
            assert (model, speaker) == srv.LANGUAGE_CONFIG[lang]["tts"][gender]
            assert model in (srv.MODEL_TTS_V4, srv.MODEL_TTS_V3)
            if model == srv.MODEL_TTS_V4:
                assert "_" in speaker
            else:
                assert speaker in {"shubh", "neha", "ritu", "simran", "kavitha"}
        assert srv.LANGUAGE_CONFIG[lang]["name"] in srv.LANGUAGE_NAMES.values()


def test_every_language_has_greeting_and_offline_audio():
    _reset()
    root = Path(__file__).resolve().parent.parent
    manifest = json.loads((root / "server" / "offline_audio.json").read_text(encoding="utf-8"))
    for lang in srv.LANGUAGES:
        greet = root / "web" / "public" / "audio" / "greet" / f"{lang}.mp3"
        assert greet.exists() and greet.stat().st_size > 1000, lang
        assert lang in manifest and len(manifest[lang]) > 50, lang
        r = client.get(f"/audio/greet/{lang}.mp3")
        assert r.status_code == 200, (lang, r.status_code)
        r = client.post("/api/calls", json={"scenario_id": "bank_kyc", "language": lang, "difficulty": "easy", "visitor_id": "voice"})
        assert r.status_code == 200, (lang, r.text)
        d = r.json()
        assert d["language"] == lang, (lang, d["language"])
        assert _is_mp3(d["opening"]["audio"]), (lang, "opening audio missing")
        cid = d["call_id"]
        better = json.loads((root / "content" / f"{lang}.json").read_text(encoding="utf-8"))["scenarios"]["bank_kyc"]["better"]
        r = client.post(f"/api/calls/{cid}/turns", json={"text": better})
        assert r.status_code == 200, (lang, r.text)
        d = r.json()
        if d.get("caller"):
            assert _is_mp3(d["caller"]["audio"]), (lang, "turn audio missing")


def test_unsupported_language_is_rejected():
    _reset()
    r = client.post("/api/calls", json={"scenario_id": "bank_kyc", "language": "xx-IN", "difficulty": "easy", "visitor_id": "bad"})
    assert r.status_code == 400, r.text
    try:
        srv.choose_voice("xx-IN", "male")
        raise AssertionError("unsupported language accepted")
    except ValueError:
        pass


if __name__ == "__main__":
    for t in (test_every_language_voice_configuration, test_every_language_has_greeting_and_offline_audio, test_unsupported_language_is_rejected):
        t(); print("PASS", t.__name__)
    print("ALL VOICE LANGUAGE TESTS PASSED")
