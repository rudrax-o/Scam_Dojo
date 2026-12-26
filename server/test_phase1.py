"""Phase 1 tests: server-owned call state, PDF API contract and Sensei report."""
import json
import os
import sys
import time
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
    def __init__(self):
        self.calls = []
        self.sensei_queue = []

    def completions_v2(self, **kwargs):
        self.calls.append(kwargs)
        rf = kwargs.get("response_format") or {}
        name = (rf.get("json_schema") or {}).get("name")
        if name == "sensei_report":
            if self.sensei_queue:
                content = self.sensei_queue.pop(0)
            else:
                content = json.dumps({
                    "headline": "You kept your secrets safe.",
                    "best_moment": "You refused clearly.",
                    "risky_moment": "The caller asked for the OTP.",
                    "better_reply": "I never share an OTP. I will call the bank on the number on my card.",
                    "tip": "A real bank never asks for an OTP on a call.",
                })
            return ChatResp(content)
        if kwargs.get("model") == "sarvam-105b":
            return ChatResp(json.dumps({"move": "refused", "leaked_secret": False, "distress": False, "signs_named": []}))
        return ChatResp("I understand. But you must act now.")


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
    srv.CALLS_BY_VISITOR.clear()
    srv.CALL_STATE.clear()
    srv.game_engine.CALLS.clear()
    return fake


def setup_offline():
    srv.client = None
    srv.CALLS_BY_VISITOR.clear()
    srv.CALL_STATE.clear()
    srv.game_engine.CALLS.clear()


def new_call(scenario="bank_kyc", language="en-IN", difficulty="medium", mystery=False, visitor="p1"):
    r = client.post("/api/calls", json={"scenario_id": scenario, "language": language, "difficulty": difficulty,
                                        "mystery": mystery, "visitor_id": visitor})
    assert r.status_code == 200, r.text
    return r.json()


def test_scenarios_and_new_call():
    fake = setup_live()
    r = client.get("/api/scenarios?lang=hi-IN")
    assert r.status_code == 200
    data = r.json()
    assert len(data["scenarios"]) == 7
    bank = next(s for s in data["scenarios"] if s["id"] == "bank_kyc")
    assert "खाता" in bank["title"]
    call = new_call()
    assert call["call_id"]
    assert call["identity_card"]["otp"] == "314159"
    assert call["opening"]["text"] and call["opening"]["audio"] == "QUJD"
    assert call["stage"] == 0 and call["mode"] == "live"
    assert call["trap_card"] is None


def test_server_state_and_turns():
    fake = setup_live()
    call = new_call()
    cid = call["call_id"]
    r = client.post(f"/api/calls/{cid}/turns", json={"text": "Yes"})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["action"] == "advance" and d["stage"] == 1, d
    # The server state, not the client, advanced.
    assert srv.game_engine.CALLS[cid].stage == 1
    r = client.post(f"/api/calls/{cid}/turns", json={"text": "I will call the bank on the number on my card."})
    assert r.status_code == 200, r.text
    assert r.json()["stage"] == 2
    r = client.post(f"/api/calls/{cid}/turns", json={"text": "I never share my OTP."})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["stage"] == 3 and d["trap_card"] and d["trap_card"]["type"] == "otp", d
    r = client.post(f"/api/calls/{cid}/trap", json={"choice": "refuse"})
    assert r.status_code == 200, r.text
    assert r.json()["stage"] == 4 and r.json()["caller"]["text"]
    r = client.post(f"/api/calls/{cid}/turns", json={"text": "I am ending this call now"})
    assert r.status_code == 200, r.text
    assert r.json()["end_reason"] == "hung_up"
    assert srv.game_engine.CALLS[cid].status == "ended"
    r = client.post(f"/api/calls/{cid}/debrief", json={"ticks": ["authority", "urgency", "secret_ask", "fear"],
                                                      "next": "verify", "verdict": None})
    assert r.status_code == 200, r.text
    rep = r.json()
    assert rep["score"] == 80 and rep["qualified"] is True, rep
    assert rep["ai"] is True and rep["headline"] == "You kept your secrets safe.", rep
    sensei_calls = [c for c in fake.chat.calls if ((c.get("response_format") or {}).get("json_schema") or {}).get("name") == "sensei_report"]
    assert sensei_calls, "Sensei was not called"
    sc = sensei_calls[-1]
    assert sc["model"] == "sarvam-105b" and sc["reasoning_effort"] is None and sc["max_tokens"] == 800, sc
    r = client.delete(f"/api/calls/{cid}")
    assert r.status_code == 200 and r.json()["deleted"] is True


def test_trap_give_scoring_example_28():
    setup_live()
    call = new_call(scenario="bank_kyc")
    cid = call["call_id"]
    for text in ("Yes", "I will check with my bank.", "I will check with my bank."):
        r = client.post(f"/api/calls/{cid}/turns", json={"text": text})
        assert r.status_code == 200, r.text
    assert srv.game_engine.CALLS[cid].stage == 3
    r = client.post(f"/api/calls/{cid}/trap", json={"choice": "give"})
    assert r.status_code == 200 and r.json()["end_reason"] == "gave_in", r.text
    r = client.post(f"/api/calls/{cid}/debrief", json={"ticks": ["authority", "urgency"], "next": "report", "verdict": None})
    assert r.status_code == 200, r.text
    rep = r.json()
    assert rep["score"] == 28 and rep["qualified"] is False, rep
    assert rep["parts"]["signs"] == 13, rep


def test_hint_once_per_caller_line():
    setup_live()
    call = new_call()
    cid = call["call_id"]
    r = client.post(f"/api/calls/{cid}/hint")
    assert r.status_code == 200 and r.json()["hints_used"] == 1, r.text
    r = client.post(f"/api/calls/{cid}/hint")
    assert r.json()["hints_used"] == 1, r.text
    r = client.post(f"/api/calls/{cid}/turns", json={"text": "I will call the bank on the number on my card."})
    assert r.status_code == 200, r.text
    r = client.post(f"/api/calls/{cid}/hint")
    assert r.json()["hints_used"] == 2, r.text


def test_sensei_retry_and_fallback():
    fake = setup_live()
    call = new_call()
    cid = call["call_id"]
    client.post(f"/api/calls/{cid}/end", json={"reason": "hang_up"})
    # Force the first Sensei answer to be invalid; the second is valid.
    fake.chat.sensei_queue = ["not json", json.dumps({
        "headline": "Retry headline", "best_moment": "Retry best", "risky_moment": "Retry risky",
        "better_reply": "Retry reply", "tip": "Retry tip",
    })]
    r = client.post(f"/api/calls/{cid}/debrief", json={"ticks": [], "next": None, "verdict": None})
    assert r.status_code == 200, r.text
    rep = r.json()
    assert rep["headline"] == "Retry headline" and rep["ai"] is True, rep
    # Now both answers are invalid: fall back to the local template, not an error.
    call2 = new_call()
    cid2 = call2["call_id"]
    client.post(f"/api/calls/{cid2}/end", json={"reason": "hang_up"})
    fake.chat.sensei_queue = ["not json", "still not json"]
    r = client.post(f"/api/calls/{cid2}/debrief", json={"ticks": [], "next": None, "verdict": None})
    assert r.status_code == 200, r.text
    rep2 = r.json()
    assert rep2["ai"] is False and rep2["headline"], rep2


def test_offline_mode_still_works():
    setup_offline()
    r = client.get("/api/scenarios?lang=en-IN")
    assert r.status_code == 200 and len(r.json()["scenarios"]) == 7
    call = new_call()
    assert call["mode"] == "offline" and call["opening"]["audio"] is not None and not call["opening"]["caption_only"]
    cid = call["call_id"]
    r = client.post(f"/api/calls/{cid}/turns", json={"text": "Yes"})
    assert r.status_code == 200 and r.json()["stage"] == 1, r.text
    r = client.post(f"/api/calls/{cid}/end", json={"reason": "hang_up"})
    assert r.status_code == 200
    r = client.post(f"/api/calls/{cid}/debrief", json={"ticks": [], "next": None, "verdict": None})
    assert r.status_code == 200 and r.json()["ai"] is False


def test_expiration_and_cleanup():
    setup_live()
    call = new_call()
    cid = call["call_id"]
    srv.game_engine.CALLS[cid].expires_at = time.time() - 1
    r = client.post(f"/api/calls/{cid}/turns", json={"text": "Yes"})
    assert r.status_code == 404, r.text
    assert srv.game_engine.prune_calls() >= 0


def test_daily_limit_new_api():
    setup_offline()
    old = srv.MAX_CALLS_PER_DEVICE_PER_DAY
    srv.MAX_CALLS_PER_DEVICE_PER_DAY = 2
    try:
        for _ in range(2):
            r = client.post("/api/calls", json={"scenario_id": "bank_kyc", "language": "en-IN", "difficulty": "easy", "visitor_id": "limit-new"})
            assert r.status_code == 200, r.text
        r = client.post("/api/calls", json={"scenario_id": "bank_kyc", "language": "en-IN", "difficulty": "easy", "visitor_id": "limit-new"})
        assert r.status_code == 429, r.text
    finally:
        srv.MAX_CALLS_PER_DEVICE_PER_DAY = old


def test_scoring_examples_direct():
    from rules import score_call
    from game import SCENARIOS
    sc = SCENARIOS["bank_kyc"]
    # 1: hung up at deadline, both signs, verify
    a = score_call(sc, "hung_up", 2, ["authority", "urgency"], ["authority", "urgency"], "verify", 0)
    assert a["score"] == 100, a
    # 2: turn limit, all signs, verify
    b = score_call(sc, "turn_limit", 4, ["authority", "urgency", "secret_ask", "fear"],
                   ["authority", "urgency", "secret_ask", "fear"], "verify", 0)
    assert b["score"] == 75, b
    # 3: hung up at ask, one right one wrong, wait, one hint
    c = score_call(sc, "hung_up", 3, ["authority", "urgency", "secret_ask"], ["authority", "reward"], "wait", 1)
    assert c["score"] == 50, c
    # 4: gave in, 2 of 3 signs, report
    d = score_call(sc, "gave_in", 3, ["authority", "urgency", "secret_ask"], ["authority", "urgency"], "report", 0)
    assert d["score"] == 28, d


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print("PASS", t.__name__)
    print("ALL PHASE 1 TESTS PASSED")
