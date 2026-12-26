"""Phase 7: masking, privacy-preserving usage events."""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ["SCAM_DOJO_HTML"] = str(Path(__file__).resolve().parent.parent / "Scam_Dojo.html")
from fastapi.testclient import TestClient
import app as srv
import game
import rules

client = TestClient(srv.app)
client.get("/api/health")  # acquire the signed visitor cookie


def _reset():
    game.CALLS.clear()
    srv.CALLS_BY_VISITOR.clear()
    game.clear_usage_events()


def test_mask_sensitive_number_formats():
    cases = {
        "123456": "[MASKED]",
        "1234 5678 9012 3456": "[MASKED]",
        "123-456-7890": "[MASKED]",
        "DEMO-0042": "[MASKED]",
        "DEMO-PK-7781": "[MASKED]",
        "OTP 314159": "OTP [MASKED]",
        "account 1234": "account [MASKED]",
    }
    for raw, expected in cases.items():
        assert rules.mask_sensitive_numbers(raw) == expected, (raw, rules.mask_sensitive_numbers(raw))
    for harmless in ("2,00,000", "1930", "5000", "10 minutes", "30 seconds", "2.5", "16 kHz", "12345"):
        assert rules.mask_sensitive_numbers(harmless) == harmless, harmless


def test_api_masks_transcript_and_history():
    _reset()
    r = client.post("/api/calls", json={"scenario_id": "bank_kyc", "language": "en-IN", "difficulty": "easy", "visitor_id": "phase7-mask"})
    assert r.status_code == 200, r.text
    cid = r.json()["call_id"]
    raw = "My account number is 1234 5678 9012 and OTP 314159"
    r = client.post(f"/api/calls/{cid}/turns", json={"text": raw})
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["masked"] is True
    assert "1234 5678 9012" not in json.dumps(data, ensure_ascii=False)
    assert "314159" not in json.dumps(data, ensure_ascii=False)
    assert "[MASKED]" in data["transcript"]
    hist = client.get(f"/api/calls/{cid}").json()
    blob = json.dumps(hist, ensure_ascii=False)
    assert "1234 5678 9012" not in blob and "314159" not in blob
    assert any("[MASKED]" in (t.get("text") or "") for t in hist["turns"])


def test_usage_events_and_no_sensitive_data():
    _reset()
    r = client.post("/api/calls", json={"scenario_id": "bank_kyc", "language": "en-IN", "difficulty": "easy", "visitor_id": "phase7-events"})
    assert r.status_code == 200, r.text
    cid = r.json()["call_id"]
    r = client.post(f"/api/calls/{cid}/turns", json={"text": "No, I will not share my OTP. My number is 9876543210."})
    assert r.status_code == 200, r.text
    r = client.post(f"/api/calls/{cid}/end", json={"reason": "hang_up"})
    assert r.status_code == 200, r.text
    r = client.post(f"/api/calls/{cid}/debrief", json={"ticks": [], "next": "verify"})
    assert r.status_code == 200, r.text
    client.post("/api/events", json={"event": "replay", "call_id": cid, "scenario_id": "bank_kyc"})
    client.post("/api/events", json={"event": "help_opened", "call_id": cid, "scenario_id": "bank_kyc"})
    events = game.get_usage_events()
    names = {e["event"] for e in events}
    for expected in ("call_started", "turn_finished", "call_ended", "report_viewed", "replay", "help_opened"):
        assert expected in names, (expected, names)
    assert any(e["event"] == "turn_finished" and all(k in e for k in ("ms_stt", "ms_llm", "ms_tts")) for e in events)
    blob = json.dumps(events, ensure_ascii=False)
    for secret in ("9876543210", "314159", "1234 5678 9012", "No, I will not share"):
        assert secret not in blob, secret
    assert "visitor" not in blob.lower()


def test_error_event_is_logged_without_text():
    _reset()
    class E(Exception):
        status_code = 402
    try:
        srv._sarvam_error(E())
    except Exception:
        pass
    events = game.get_usage_events()
    assert any(e["event"] == "error_occurred" and e.get("status") == 402 for e in events), events


def test_trap_selected_event_and_no_secret():
    _reset()
    r = client.post("/api/calls", json={"scenario_id": "bank_kyc", "language": "en-IN", "difficulty": "easy", "visitor_id": "phase7-trap"})
    assert r.status_code == 200, r.text
    cid = r.json()["call_id"]
    for _ in range(3):
        r = client.post(f"/api/calls/{cid}/turns", json={"text": "No, I will not share my OTP."})
        assert r.status_code == 200, r.text
    r = client.post(f"/api/calls/{cid}/trap", json={"choice": "refuse"})
    assert r.status_code == 200, r.text
    events = game.get_usage_events()
    assert any(e["event"] == "trap_selected" and e.get("choice") == "refuse" for e in events), events
    assert "314159" not in json.dumps(events, ensure_ascii=False)


def test_multilingual_demo_backup_assets_and_routes():
    root = Path(__file__).resolve().parent.parent
    for lang in ("hi-IN", "bn-IN", "ta-IN", "te-IN", "gu-IN", "kn-IN", "ml-IN", "mr-IN", "pa-IN", "od-IN", "en-IN"):
        wav = root / "web" / "public" / f"demo-backup-{lang}.wav"
        txt = root / "web" / "public" / f"demo-backup-{lang}.txt"
        vtt = root / "web" / "public" / f"demo-backup-{lang}.vtt"
        assert wav.exists() and wav.stat().st_size > 100000, lang
        assert txt.exists() and len(txt.read_text(encoding="utf-8")) > 50, lang
        assert vtt.exists() and vtt.read_text(encoding="utf-8").startswith("WEBVTT"), lang
        r = client.get(f"/demo-backup/{lang}.wav")
        assert r.status_code == 200, (lang, r.status_code)
        r = client.get(f"/demo-backup/{lang}.txt")
        assert r.status_code == 200, (lang, r.status_code)
        r = client.get(f"/demo-backup/{lang}.vtt")
        assert r.status_code == 200, (lang, r.status_code)


if __name__ == "__main__":
    for t in (test_mask_sensitive_number_formats, test_api_masks_transcript_and_history,
              test_usage_events_and_no_sensitive_data, test_error_event_is_logged_without_text,
              test_trap_selected_event_and_no_secret, test_multilingual_demo_backup_assets_and_routes):
        t(); print("PASS", t.__name__)
    print("ALL PHASE 7 TESTS PASSED")
