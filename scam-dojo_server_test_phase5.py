"""Phase 5 tests: caller styles, Cyber Desk, bank app variant, identity cards, block action, backup."""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ["SCAM_DOJO_HTML"] = str(Path(__file__).resolve().parent.parent / "Scam_Dojo.html")
import app as srv
import content as content_engine
import game
import rules


class FakeClient:
    def __init__(self):
        self.chat = self
        self.text_to_speech = self
        self.calls = []
    def completions_v2(self, **kwargs):
        self.calls.append(kwargs)
        class M: content = "Hello, this is a practice call."
        class C: message = M()
        class R: choices = [C()]
        return R()
    def convert(self, **kwargs):
        class R: audios = ["QUJD"]
        return R()


def test_difficulty_caller_personalities():
    assert len({srv.DIFFICULTY_STYLE[k] for k in ("easy", "medium", "hard")}) == 3
    for diff, marker in (("easy", "Easy:"), ("medium", "Medium:"), ("hard", "Hard:")):
        fake = FakeClient(); srv.client = fake
        req = srv.CallerReq(call_id="x", scenario_id="bank_kyc", language="en-IN", difficulty=diff,
                            stage=1, stage_goal="Say the bank must verify the account", caller_name="Rohit",
                            caller_org="Nimbu Bank", caller_gender="male", practice_identity={"name": "Asha Verma"},
                            history=[], player_text=None, scripted_line="Fallback")
        srv.call_caller(req, None, "Fallback")
        system = fake.calls[0]["messages"][0]["content"]
        assert marker in system, (diff, system[:200])
        assert "Caller personality:" in system
    srv.client = None


def test_cyber_desk_caller_identity():
    game.CALLS.clear()
    call = game.create_call("stuck_parcel", "en-IN", "medium", False, "test", opening_text=None)
    assert game.caller_for(call, 0)["name"] != "Cyber Desk Officer"
    assert game.caller_for(call, 3)["name"] == "Cyber Desk Officer"
    assert game.caller_for(call, 3)["org"] == "Cyber Desk"


def test_bank_remote_help_app_variant():
    game.CALLS.clear()
    call = game.create_call("bank_kyc_app", "en-IN", "medium", False, "test", opening_text=None)
    assert call.sc["trap"]["type"] == "app"
    ids = [s["id"] for s in game.list_scenarios("en-IN")]
    assert "bank_kyc_app" in ids
    for lang in ("hi-IN", "bn-IN", "ta-IN", "od-IN"):
        sc = game.scenario_for("bank_kyc_app", lang)
        assert sc["trap"]["type"] == "app" and sc["title"].strip()


def test_complete_identity_cards():
    for lang in ("en-IN", "hi-IN", "bn-IN", "ta-IN", "od-IN"):
        for sid in ("bank_kyc", "bank_kyc_app", "lucky_draw", "stuck_parcel", "power_bill", "investment", "genuine_delivery"):
            ident = game.scenario_for(sid, lang)["identity"]
            for k in ("name", "bank", "otp", "account"):
                assert ident.get(k), (lang, sid, k)


def test_block_the_number_action():
    assert "block" in rules.GOOD_NEXT_STEPS
    assert content_engine.ui("en-IN", "n_block") == "Block the number"
    for lang in content_engine.LANGUAGES:
        assert content_engine.ui(lang, "n_block").strip()
    res = rules.score_call(game.SCENARIOS["investment"], "hung_up", 1, ["urgency"], [], "block", 0)
    assert res["parts"]["next"] == 15


def test_demo_backup_assets():
    root = Path(__file__).resolve().parent.parent
    wav = root / "web" / "public" / "demo-backup.wav"
    txt = root / "web" / "public" / "demo-backup.txt"
    assert wav.exists() and wav.stat().st_size > 10000
    assert txt.exists() and ("caller" in txt.read_text(encoding="utf-8").lower() or "player" in txt.read_text(encoding="utf-8").lower())


if __name__ == "__main__":
    for t in (test_difficulty_caller_personalities, test_cyber_desk_caller_identity,
              test_bank_remote_help_app_variant, test_complete_identity_cards,
              test_block_the_number_action, test_demo_backup_assets):
        t(); print("PASS", t.__name__)
    print("ALL PHASE 5 TESTS PASSED")
