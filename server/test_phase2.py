"""Phase 2 tests: multiscript safety, regeneration, abuse, technical endings, errors, resume."""
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ["SCAM_DOJO_HTML"] = str(Path(__file__).resolve().parent.parent / "Scam_Dojo.html")
import app as srv
import safety as safety_mod
from fastapi.testclient import TestClient

client = TestClient(srv.app)
client.get("/api/health")  # acquire the signed visitor cookie


class ProviderError(Exception):
    def __init__(self, status_code, message="provider error"):
        super().__init__(message)
        self.status_code = status_code


class Msg:
    def __init__(self, content): self.content = content
class Choice:
    def __init__(self, content): self.message = Msg(content)
class ChatResp:
    def __init__(self, content): self.choices = [Choice(content)]


class FakeChat:
    def __init__(self):
        self.calls = []
        self.queue = []
        self.default = "I understand. Please stay on the line."

    def completions_v2(self, **kwargs):
        self.calls.append(kwargs)
        rf = kwargs.get("response_format") or {}
        name = (rf.get("json_schema") or {}).get("name")
        if self.queue:
            item = self.queue.pop(0)
            if isinstance(item, Exception):
                raise item
            if callable(item):
                return item(kwargs)
            return ChatResp(item)
        if name == "referee_result":
            return ChatResp(json.dumps({"move": "refused", "leaked_secret": False, "distress": False, "signs_named": []}))
        if name == "sensei_report":
            return ChatResp(json.dumps({
                "headline": "You kept your secrets safe.", "best_moment": "You refused clearly.",
                "risky_moment": "The caller asked for the OTP.", "better_reply": "I never share an OTP.",
                "tip": "A real bank never asks for an OTP on a call.",
            }))
        return ChatResp(self.default)


class FakeTTS:
    def __init__(self):
        self.calls = []
        self.fail_status = None

    def convert(self, **kwargs):
        self.calls.append(kwargs)
        if self.fail_status:
            raise ProviderError(self.fail_status)
        return type("R", (), {"audios": ["QUJD"]})()


class FakeSTT:
    def convert(self, **kwargs):
        return None
    def transcribe(self, **kwargs):
        return type("R", (), {"transcript": "Yes, I am ready", "language_code": "en-IN"})()


class FakeSarvam:
    def __init__(self):
        self.chat = FakeChat(); self.text_to_speech = FakeTTS(); self.speech_to_text = FakeSTT()


def setup_live():
    fake = FakeSarvam()
    srv.client = fake
    srv.CALLS_BY_VISITOR.clear()
    srv.CALL_STATE.clear()
    srv.game_engine.CALLS.clear()
    return fake


def new_call(scenario="bank_kyc", visitor="p2"):
    r = client.post("/api/calls", json={"scenario_id": scenario, "language": "en-IN",
                                        "difficulty": "medium", "visitor_id": visitor})
    assert r.status_code == 200, r.text
    return r.json()


def caller_req(player_text=None, scripted="Scripted safe line."):
    return srv.CallerReq(
        call_id="test", scenario_id="bank_kyc", language="en-IN", difficulty="medium", stage=0,
        stage_goal="Greet and confirm the name", caller_name="Rohit", caller_org="Nimbu Bank",
        caller_gender="male", practice_identity={"name": "Asha Verma", "otp": "314159"},
        history=[], player_text=player_text, scripted_line=scripted, trap_type="otp",
        hinglish=False, elder=False, stage_sign=None, mystery=False,
    )


def test_multiscript_org_detection():
    blocked = [
        "Call TRAI now", "Call SBI now", "This is the police", "Call पुलिस now",
        "पेटीएम पर पैसे भेजो", "எஸ்பிஐ கிளை", "পুলিশ থেকে বলছি", "आधार नंबर दीजिए",
        "Visit https://example.com", "Call 9876543210", "Pay to abc@upi", "You are an idiot",
    ]
    for text in blocked:
        safe, was_blocked = srv.safety_filter(text, "FALLBACK")
        assert was_blocked and safe == "FALLBACK", (text, safe, was_blocked)
    safe_texts = ["I will go straight home", "Nimbu Bank needs verification", "TezParcel delivery",
                  "Mega Mela lucky draw", "Chamak Power bill", "Dhan Rocket returns", "Please verify your account", "The x axis is horizontal", "வேண்டாம்"]
    for text in safe_texts:
        safe, was_blocked = srv.safety_filter(text, "FALLBACK")
        assert not was_blocked and safe == text, (text, safe, was_blocked)
    reasons = safety_mod.check_safety("Call पुलिस on 9876543210 or https://x.com")["reasons"]
    assert "real_org" in reasons and "phone" in reasons and "link" in reasons, reasons


def test_abuse_detection():
    assert safety_mod.is_abuse("You are an idiot")
    assert safety_mod.is_abuse("तुम बेवकूफ हो")
    assert not safety_mod.is_abuse("I will call the bank on the official number")


def test_regenerate_unsafe_caller_once():
    fake = setup_live()
    fake.chat.queue = ["Call SBI on 9876543210 right now.", "Just tell me the six-digit OTP."]
    res = srv.call_caller(caller_req(), None, "Scripted safe line.")
    assert res["text"] == "Just tell me the six-digit OTP.", res
    assert res["regenerated"] is True and res["safety_blocked"] is False, res
    assert res["rejected_reasons"], res
    assert len(fake.chat.calls) == 2, len(fake.chat.calls)


def test_regenerate_fails_then_safe_fallback():
    fake = setup_live()
    fake.chat.queue = ["Call SBI on 9876543210 right now.", "Visit https://fake.example and pay abc@upi."]
    res = srv.call_caller(caller_req(), None, "Scripted safe line.")
    assert res["text"] == "Scripted safe line.", res
    assert res["regenerated"] is True and res["safety_blocked"] is True, res
    assert len(fake.chat.calls) == 2, len(fake.chat.calls)


def test_abusive_player_ends_call():
    setup_live()
    call = new_call(visitor="abuse")
    cid = call["call_id"]
    r = client.post(f"/api/calls/{cid}/turns", json={"text": "You are an idiot"})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["action"] == "ended" and d["end_reason"] == "stopped", d
    assert d["abuse"] is True and d["caller"] is None, d
    assert srv.game_engine.CALLS[cid].stop_reason == "abuse"
    r = client.post(f"/api/calls/{cid}/debrief", json={"ticks": [], "next": None, "verdict": None})
    assert r.status_code == 200, r.text
    rep = r.json()
    assert rep["scored"] is False and rep["score"] == 0 and rep["qualified"] is False, rep


def test_technical_failure_not_scored():
    setup_live()
    call = new_call(visitor="technical")
    cid = call["call_id"]
    r = client.post(f"/api/calls/{cid}/end", json={"reason": "technical"})
    assert r.status_code == 200 and r.json()["end_reason"] == "technical", r.text
    r = client.post(f"/api/calls/{cid}/debrief", json={"ticks": ["authority"], "next": "verify", "verdict": None})
    assert r.status_code == 200, r.text
    rep = r.json()
    assert rep["scored"] is False and rep["score"] == 0 and rep["qualified"] is False, rep
    assert rep["ai"] is False, rep


def test_http_402_429_503_mapping_and_headers():
    for status, expected in [(402, 402), (429, 429), (503, 503)]:
        exc = srv._sarvam_error(ProviderError(status))
        assert exc.status_code == expected, (status, exc.status_code)
        assert "X-Scam-Dojo-Error" in (exc.headers or {}), exc.headers
    # Endpoint-level checks through /api/tts
    fake = setup_live()
    for status in (402, 429, 503):
        fake.text_to_speech.fail_status = status
        r = client.post("/api/tts", json={"text": "Hello", "language": "en-IN", "gender": "male"})
        assert r.status_code == status, (status, r.status_code, r.text)
        assert r.headers.get("X-Scam-Dojo-Stop-Available") == "1", r.headers
        assert r.headers.get("X-Scam-Dojo-Help-Available") == "1", r.headers
        if status in (429, 503):
            assert r.headers.get("Retry-After") == "2", r.headers
        if status in (402, 503):
            assert r.headers.get("X-Scam-Dojo-Backup") == "1", r.headers
    # 429 from the caller chat is surfaced, not swallowed.
    fake = setup_live()
    fake.chat.queue = [ProviderError(429)]
    r = client.post("/api/calls", json={"scenario_id": "bank_kyc", "language": "en-IN", "difficulty": "medium", "visitor_id": "err429"})
    assert r.status_code == 429, r.text
    assert r.headers.get("Retry-After") == "2", r.headers


def test_resume_pause_and_expiry():
    setup_live()
    call = new_call(visitor="resume")
    cid = call["call_id"]
    r = client.post(f"/api/calls/{cid}/turns", json={"text": "Yes"})
    assert r.status_code == 200, r.text
    r = client.get(f"/api/calls/{cid}")
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["resumable"] is True and d["stage"] == 1 and len(d["turns"]) >= 2, d
    assert 0 < d["seconds_left"] <= 1800, d
    r = client.post(f"/api/calls/{cid}/pause")
    assert r.status_code == 200 and r.json()["paused"] is True, r.text
    r = client.post(f"/api/calls/{cid}/turns", json={"text": "I will call the bank."})
    assert r.status_code == 409, r.text
    r = client.post(f"/api/calls/{cid}/resume")
    assert r.status_code == 200 and r.json()["paused"] is False, r.text
    r = client.post(f"/api/calls/{cid}/turns", json={"text": "I will call the bank."})
    assert r.status_code == 200, r.text
    srv.game_engine.CALLS[cid].expires_at = time.time() - 1
    r = client.get(f"/api/calls/{cid}")
    assert r.status_code == 404, r.text


def test_caption_only_on_tts_failure():
    fake = setup_live()
    fake.text_to_speech.fail_status = 503
    call = new_call(visitor="caption")
    assert call["opening"]["audio"] is None and call["opening"]["caption_only"] is True, call["opening"]
    cid = call["call_id"]
    r = client.post(f"/api/calls/{cid}/turns", json={"text": "Yes"})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["caller"]["text"] and d["caller"]["audio"] is None, d
    assert d["caller"]["caption_only"] is True, d["caller"]
    assert d["status"] == "active", d
    # A caption-only call can still be ended and scored.
    client.post(f"/api/calls/{cid}/end", json={"reason": "hang_up"})
    r = client.post(f"/api/calls/{cid}/debrief", json={"ticks": ["authority"], "next": "verify", "verdict": None})
    assert r.status_code == 200 and r.json()["scored"] is True, r.text


def test_referee_leaked_secret_preserved():
    fake = setup_live()
    fake.chat.queue = [json.dumps({"move": "stalled", "leaked_secret": True, "distress": False, "signs_named": []})]
    req = srv.TurnReq(
        call_id="x", scenario_id="bank_kyc", language="en-IN", difficulty="medium", stage=3,
        stage_goal="Ask for OTP", caller_name="Rohit", caller_org="Nimbu Bank", caller_gender="male",
        practice_identity={"otp": "314159"}, history=[], player_text="Yes", scripted_line="",
        trap_type="otp", hinglish=False, elder=False, stage_sign="secret_ask", mystery=False,
        caller_last="Tell me the OTP", ask=True, secrets=["314159"], signs_so_far=["authority"],
    )
    out = srv.call_referee(req)
    assert out and out["leaked_secret"] is False, out  # code check is authoritative
    fake.chat.queue = [json.dumps({"move": "shared_secret", "leaked_secret": True, "distress": False, "signs_named": ["secret_ask"]})]
    req.player_text = "The OTP is 314159"
    out = srv.call_referee(req)
    assert out and out["leaked_secret"] is True, out


def test_stop_and_help_available_on_errors():
    r = client.get("/api/health")
    assert r.headers.get("X-Scam-Dojo-Stop-Available") == "1"
    assert r.headers.get("X-Scam-Dojo-Help-Available") == "1"
    assert r.json()["actions"] == {"stop": True, "help": True}
    r = client.get("/api/calls/does-not-exist")
    assert r.status_code == 404
    assert r.headers.get("X-Scam-Dojo-Stop-Available") == "1"
    assert r.headers.get("X-Scam-Dojo-Help-Available") == "1"


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print("PASS", t.__name__)
    print("ALL PHASE 2 TESTS PASSED")
