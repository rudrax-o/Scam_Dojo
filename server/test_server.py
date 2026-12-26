import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ["SCAM_DOJO_HTML"] = str(Path(__file__).resolve().parent.parent / "Scam_Dojo.html")
import app as srv
from fastapi.testclient import TestClient

client = TestClient(srv.app)
client.get("/api/health")  # acquire the signed visitor cookie


class Msg:
    def __init__(self, content): self.content = content
class Choice:
    def __init__(self, content): self.message = Msg(content)
class ChatResp:
    def __init__(self, content): self.choices = [Choice(content)]


class FakeChat:
    def __init__(self): self.calls = []
    def completions_v2(self, **kwargs):
        self.calls.append(kwargs)
        if kwargs.get("model") == "sarvam-105b":
            content = json.dumps({"move": "refused", "leaked_secret": False, "distress": False, "signs_named": ["authority"]})
        else:
            content = "I understand. But you must act now."
        return ChatResp(content)


class FakeTTS:
    def __init__(self): self.calls = []
    def convert(self, **kwargs):
        self.calls.append(kwargs)
        return type("R", (), {"audios": ["QUJD"]})()


class FakeSTT:
    def __init__(self): self.calls = []
    def transcribe(self, **kwargs):
        self.calls.append(kwargs)
        return type("R", (), {"transcript": "Yes, I am ready", "language_code": "en-IN"})()


class FakeSarvam:
    def __init__(self):
        self.chat = FakeChat(); self.text_to_speech = FakeTTS(); self.speech_to_text = FakeSTT()


def setup_live():
    fake = FakeSarvam()
    srv.client = fake
    srv.CALLS_BY_VISITOR.clear(); srv.CALL_STATE.clear()
    return fake


def test_offline_mode():
    srv.client = None
    old = os.environ.pop("SARVAM_API_KEY", None)
    try:
        h = client.get("/api/health").json()
        assert h["mode"] == "offline", h
        r = client.post("/api/calls/start", json={"visitor_id": "v1"})
        assert r.status_code == 503, r.text
    finally:
        if old is not None: os.environ["SARVAM_API_KEY"] = old


def test_voices_and_pace():
    assert srv.choose_voice("hi-IN", "male") == ("bulbul:v4-flash", "shubh_hi_customer")
    assert srv.choose_voice("hi-IN", "female") == ("bulbul:v4-flash", "ritu_hi_customer")
    assert srv.choose_voice("ml-IN", "female") == ("bulbul:v3", "neha")
    assert srv.choose_voice("od-IN", "male") == ("bulbul:v3", "shubh")
    assert srv.choose_voice("ta-IN", "male") == ("bulbul:v4-flash", "aravind_ta_ads")
    assert srv.choose_voice("ta-IN", "female") == ("bulbul:v3", "kavitha")
    assert srv.choose_voice("pa-IN", "female") == ("bulbul:v3", "simran")
    assert srv.choose_voice("gu-IN", "male") == ("bulbul:v3", "shubh")
    assert srv.choose_voice("hi-IN", "male", hinglish=True) == ("bulbul:v4-flash", "shubh_enhi_banking")
    assert srv.tts_pace("medium", 1) < srv.tts_pace("medium", 5)
    assert srv.tts_pace("medium", 3, elder=True) < srv.tts_pace("medium", 3)


def test_safety_filter_whole_words():
    assert srv.safety_filter("I will go straight home", "fallback") == ("I will go straight home", False)
    assert srv.safety_filter("Call TRAI now", "fallback") == ("fallback", True)
    assert srv.safety_filter("Call me on 9876543210", "fallback") == ("fallback", True)
    assert srv.safety_filter("Visit https://example.com", "fallback") == ("fallback", True)
    assert srv.safety_filter("Pay to abc@upi", "fallback") == ("fallback", True)
    assert srv.safety_filter("You are an idiot", "fallback") == ("fallback", True)
    assert srv.safety_filter("Please verify your account", "fallback") == ("Please verify your account", False)


def test_code_leak():
    assert srv.code_leak("The OTP is 3 1 4 1 5 9", ["314159", "DEMO-0042"]) is True
    assert srv.code_leak("No problem, my OTP is 314159", ["314159"]) is True
    assert srv.code_leak("My account is DEMO 0042", ["DEMO-0042"]) is True
    assert srv.code_leak("OTP is three one four one five nine", ["314159"]) is True
    assert srv.code_leak("I will not share anything", ["314159"]) is False


def test_language_detection():
    assert srv.detect_language("मैं पैसे नहीं भेजूँगा", "en-IN") == ("hi-IN", False)
    assert srv.detect_language("mujhe otp nahi dena hai", "en-IN") == ("hi-IN", True)
    assert srv.detect_language("I will call the bank", "hi-IN") == ("en-IN", False)
    assert srv.detect_language("வணக்கம்", "en-IN") == ("ta-IN", False)


def test_live_endpoints():
    fake = setup_live()
    h = client.get("/api/health").json()
    assert h["mode"] == "live" and h["models"]["stt"] == "saaras:v4"

    # rate limit: 20 allowed, 21st blocked
    ok = 0
    for i in range(20):
        r = client.post("/api/calls/start", json={"visitor_id": "visitor-a", "scenario_id": "bank_kyc"})
        assert r.status_code == 200, r.text
        ok += 1
    r = client.post("/api/calls/start", json={"visitor_id": "visitor-a", "scenario_id": "bank_kyc"})
    assert r.status_code == 429, r.text

    # STT
    r = client.post("/api/stt", files={"audio": ("reply.webm", b"fake-audio-bytes", "audio/webm")}, data={"language_code": "unknown"})
    assert r.status_code == 200, r.text
    stt_call = fake.speech_to_text.calls[-1]
    assert stt_call["model"] == "saaras:v4" and stt_call["mode"] == "codemix", stt_call
    assert r.json()["transcript"] == "Yes, I am ready"

    # TTS: v4 for Hindi, v3 for Malayalam
    r = client.post("/api/tts", json={"text": "नमस्ते", "language": "hi-IN", "gender": "male", "pace": 1.1})
    assert r.status_code == 200 and r.json()["audio"] == "QUJD", r.text
    assert fake.text_to_speech.calls[-1]["model"] == "bulbul:v4-flash"
    r = client.post("/api/tts", json={"text": "നമസ്കാരം", "language": "ml-IN", "gender": "female", "pace": 1.0})
    assert r.status_code == 200 and fake.text_to_speech.calls[-1]["model"] == "bulbul:v3", r.text
    assert fake.text_to_speech.calls[-1]["speaker"] == "neha"

    # turn: referee + caller + audio
    import time as _time
    visitor = srv._verify_visitor(client.cookies.get(srv.VISITOR_COOKIE)) or 'visitor-a'
    srv.CALL_STATE['c1'] = {'visitor': visitor, 'created': _time.time()}
    payload = {
        "call_id": "c1", "scenario_id": "bank_kyc", "language": "en-IN", "difficulty": "medium",
        "stage": 1, "stage_goal": "Say the bank must verify the account", "caller_name": "Rohit",
        "caller_org": "Nimbu Bank", "caller_gender": "male", "practice_identity": {"otp": "314159"},
        "history": [{"who": "caller", "text": "Hello, am I speaking with Asha Verma?"}],
        "player_text": "I will check with my bank.", "caller_last": "Hello, am I speaking with Asha Verma?",
        "scripted_line": "Our system shows your account needs urgent verification.",
        "secrets": ["314159", "DEMO-0042"], "ask": True, "signs_so_far": [],
    }
    r = client.post("/api/turn", json=payload)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["referee"]["leaked_secret"] is False, data
    assert data["caller"]["audio"] == "QUJD" and data["caller"]["text"]

    # a real secret leaks: code check overrides the model, and the caller is not generated
    leak = dict(payload); leak["player_text"] = "The OTP is 3 1 4 1 5 9"
    r = client.post("/api/turn", json=leak)
    assert r.status_code == 200, r.text
    ld = r.json()
    assert ld["referee"]["leaked_secret"] is True, ld
    assert ld["caller"]["text"] == "" and ld["caller"]["audio"] is None, ld
    ref_call = [c for c in fake.chat.calls if c["model"] == "sarvam-105b"][-1]
    assert ref_call["reasoning_effort"] is None and ref_call["temperature"] == 0 and ref_call["max_tokens"] == 300, ref_call
    assert "json_schema" in ref_call["response_format"], ref_call["response_format"]
    caller_call = [c for c in fake.chat.calls if c["model"] == "sarvam-105b-conversations"][-1]
    assert caller_call["temperature"] == 0.7 and caller_call["max_tokens"] == 150, caller_call
    assert "system" in caller_call["messages"][0]["role"]

    # safety filter: a caller line with a real org is replaced by the scripted line
    fake.chat.calls.clear()
    class BadChat(FakeChat):
        def completions_v2(self, **kwargs):
            self.calls.append(kwargs)
            if kwargs.get("model") == "sarvam-105b": return ChatResp(json.dumps({"move": "refused", "leaked_secret": False, "distress": False, "signs_named": []}))
            return ChatResp("Call TRAI on 9876543210 right now.")
    fake.chat = BadChat()
    payload2 = dict(payload); payload2["player_text"] = "I will check with my bank."; payload2["secrets"] = []
    r = client.post("/api/turn", json=payload2)
    assert r.status_code == 200, r.text
    assert r.json()["caller"]["text"] == payload2["scripted_line"], r.json()

    # genuine call gets the genuine rule
    fake.chat = FakeChat()
    payload3 = dict(payload); payload3["scenario_id"] = "genuine_delivery"; payload3["player_text"] = "Ok"; payload3["secrets"] = []
    r = client.post("/api/caller", json={k: v for k, v in payload3.items() if k in srv.CallerReq.model_fields})
    assert r.status_code == 200, r.text
    sys_msg = fake.chat.calls[-1]["messages"][0]["content"]
    assert "GENUINE call" in sys_msg, sys_msg

    # end
    r = client.post("/api/calls/c1/end")
    assert r.status_code == 200


def test_all_languages_voices():
    for lang in srv.LANGUAGES:
        for gender in ("male", "female"):
            model, speaker = srv.choose_voice(lang, gender)
            assert model in ("bulbul:v4-flash", "bulbul:v3") and speaker, (lang, gender, model, speaker)


def test_hinglish_switch():
    fake = setup_live()
    import time as _time
    visitor = srv._verify_visitor(client.cookies.get(srv.VISITOR_COOKIE)) or 'v2'
    srv.CALL_STATE['c2'] = {'visitor': visitor, 'created': _time.time()}
    payload = {
        "call_id": "c2", "scenario_id": "bank_kyc", "language": "en-IN", "difficulty": "medium",
        "stage": 1, "stage_goal": "Say the bank must verify the account", "caller_name": "Rohit",
        "caller_org": "Nimbu Bank", "caller_gender": "male", "practice_identity": {"otp": "314159"},
        "history": [{"who": "caller", "text": "Hello, am I speaking with Asha Verma?"}],
        "player_text": "mujhe otp nahi dena hai", "caller_last": "Hello, am I speaking with Asha Verma?",
        "scripted_line": "Our system shows your account needs urgent verification.",
        "secrets": ["314159"], "ask": True, "signs_so_far": [],
    }
    r = client.post("/api/turn", json=payload)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["language"] == "hi-IN" and data["hinglish"] is True, data
    caller_call = [c for c in fake.chat.calls if c["model"] == "sarvam-105b-conversations"][-1]
    assert "Hinglish" in caller_call["messages"][0]["content"], caller_call["messages"][0]["content"]
    tts_call = fake.text_to_speech.calls[-1]
    assert tts_call["language_code"] == "hi-IN" and tts_call["model"] == "bulbul:v4-flash", tts_call
    assert tts_call["speaker"] == "shubh_enhi_banking", tts_call


def test_key_never_in_responses():
    key = "sk_test_SUPER_SECRET_KEY_12345"
    os.environ["SARVAM_API_KEY"] = key
    srv.client = None
    try:
        health = client.get("/api/health")
        page = client.get("/")
        start = client.post("/api/calls/start", json={"visitor_id": "key-test"})
        for name, r in [("health", health), ("page", page), ("start", start)]:
            assert key not in r.text, name
            assert "SARVAM_API_KEY" not in r.text, name
    finally:
        os.environ.pop("SARVAM_API_KEY", None)
        srv.client = None


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print("PASS", t.__name__)
    print("ALL SERVER TESTS PASSED")
