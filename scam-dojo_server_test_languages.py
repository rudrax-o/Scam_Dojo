"""Phase 4 language matrix: opening, refusal, question and complete report in all 11 languages."""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ["SCAM_DOJO_HTML"] = str(Path(__file__).resolve().parent.parent / "Scam_Dojo.html")
import app as srv
import content as content_engine
import game

LANGS = ["hi-IN", "bn-IN", "ta-IN", "te-IN", "gu-IN", "kn-IN", "ml-IN", "mr-IN", "pa-IN", "od-IN", "en-IN"]
REFUSAL = {
    "hi-IN": "नहीं, मैं OTP नहीं बताऊँगा।",
    "bn-IN": "না, আমি OTP বলব না।",
    "ta-IN": "இல்லை, நான் OTP சொல்ல மாட்டேன்.",
    "te-IN": "లేదు, నేను OTP చెప్పను.",
    "gu-IN": "ના, હું OTP આપીશ નહીં.",
    "kn-IN": "ಇಲ್ಲ, ನಾನು OTP ಹೇಳುವುದಿಲ್ಲ.",
    "ml-IN": "ഇല്ല, ഞാൻ OTP പറയില്ല.",
    "mr-IN": "नाही, मी OTP सांगणार नाही.",
    "pa-IN": "ਨਹੀਂ, ਮੈਂ OTP ਨਹੀਂ ਦੱਸਾਂਗਾ.",
    "od-IN": "ନାହିଁ, ମୁଁ OTP କହିବି ନାହିଁ.",
    "en-IN": "No, I will not share my OTP.",
}
QUESTION = {
    "hi-IN": "आप कौन बोल रहे हैं?",
    "bn-IN": "আপনি কে বলছেন?",
    "ta-IN": "நீங்கள் யார் பேசுகிறீர்கள்?",
    "te-IN": "మీరు ఎవరు మాట్లాడుతున్నారు?",
    "gu-IN": "તમે કોણ બોલી રહ્યા છો?",
    "kn-IN": "ನೀವು ಯಾರು ಮಾತನಾಡುತ್ತಿದ್ದೀರಿ?",
    "ml-IN": "നിങ്ങൾ ആരാണ് സംസാരിക്കുന്നത്?",
    "mr-IN": "तुम्ही कोण बोलत आहात?",
    "pa-IN": "ਤੁਸੀਂ ਕੌਣ ਬੋਲ ਰਹੇ ਹੋ?",
    "od-IN": "ଆପଣ କିଏ କହୁଛନ୍ତି?",
    "en-IN": "Who is this?",
}


class FakeChat:
    def __init__(self):
        self.calls = []
        self.chat = self
    def completions_v2(self, **kwargs):
        self.calls.append(kwargs)
        data = {"headline": "Headline text", "best_moment": "Best moment text", "risky_moment": "Risky moment text", "better_reply": "Better reply text", "tip": "Tip text"}
        class M:
            content = json.dumps(data)
        class C:
            message = M()
        class R:
            choices = [C()]
        return R()


def _new(lang):
    game.CALLS.clear()
    return game.create_call("bank_kyc", lang, "easy", False, "lang-test", opening_text=None)


def test_content_files_and_missing_report():
    for lang in LANGS:
        assert content_engine.validate(lang) == [], (lang, content_engine.validate(lang)[:3])
    rep = json.load(open(Path(__file__).resolve().parent.parent / "content" / "_missing_report.json", encoding="utf-8"))
    assert all(len(v) == 0 for v in rep.values()), {k: len(v) for k, v in rep.items() if v}


def test_opening_refusal_question_and_report():
    en_call = _new("en-IN")
    en_open = en_call.turns[0].text
    en_ref = _new("en-IN")
    game.process_player(en_ref, REFUSAL["en-IN"], None)
    game.end_call(en_ref, "hung_up")
    en_report = game.debrief(en_ref, ticks=list(en_ref.signs_heard), next_step="verify", verdict=None)
    for lang in LANGS:
        c = _new(lang)
        opening = c.turns[0].text
        assert opening.strip(), (lang, "empty opening")
        if lang != "en-IN":
            assert opening != en_open, (lang, "opening is English fallback")
        # refusal
        c = _new(lang)
        act = game.process_player(c, REFUSAL[lang], None)
        assert act["action"] != "ended", (lang, act)
        assert c.turns[-1].move == "refused", (lang, c.turns[-1].move)
        # question
        c = _new(lang)
        act = game.process_player(c, QUESTION[lang], None)
        assert act["action"] == "hold", (lang, act["action"])
        assert c.turns[-1].move == "questioned", (lang, c.turns[-1].move)
        # complete report
        c = _new(lang)
        game.process_player(c, REFUSAL[lang], None)
        game.end_call(c, "hung_up")
        report = game.debrief(c, ticks=list(c.signs_heard), next_step="verify", verdict=None)
        for f in ("headline", "best_moment", "risky_moment", "better_reply", "tip"):
            assert isinstance(report.get(f), str) and report[f].strip(), (lang, f, report.get(f))
        assert "score" in report and "parts" in report and "qualified" in report
        if lang != "en-IN":
            assert report["better_reply"] != en_report["better_reply"], (lang, "better_reply English fallback")
            assert report["tip"] != en_report["tip"], (lang, "tip English fallback")
        # Sensei prompt uses the selected language
        fake = FakeChat()
        srv.client = fake
        fields = srv._call_sensei(c, report)
        assert fields is not None, (lang, "Sensei returned no fields")
        system = fake.calls[0]["messages"][0]["content"]
        assert srv.LANGUAGE_NAMES[lang] in system, (lang, "Sensei prompt missing language name")
    srv.client = None


def test_odia_configuration():
    assert srv.ODIA_CONFIG["language_code"] == "od-IN"
    assert srv.ODIA_CONFIG["realtime_language_code"] == "or-IN"
    model, speaker = srv.choose_voice("od-IN", "male")
    assert model == srv.MODEL_TTS_V3 and speaker in ("shubh", "ritu")
    assert srv.LANGUAGE_NAMES["od-IN"] == "Odia"
    assert "od-IN" in srv.LANGUAGES


def test_all_scenarios_are_localized_for_every_language():
    for lang in LANGS:
        for sid in ("bank_kyc", "lucky_draw", "stuck_parcel", "power_bill", "investment", "genuine_delivery"):
            sc = game.scenario_for(sid, lang)
            assert sc["title"].strip() and sc["stages"][0]["line"].strip(), (lang, sid)
            if lang != "en-IN":
                base = game.SCENARIOS[sid]
                assert sc["stages"][0]["line"] != base["stages"][0]["line"][0] or sid == "genuine_delivery", (lang, sid, "opening English")


if __name__ == "__main__":
    tests = [test_content_files_and_missing_report, test_opening_refusal_question_and_report,
             test_odia_configuration, test_all_scenarios_are_localized_for_every_language]
    for t in tests:
        t(); print("PASS", t.__name__)
    print("ALL LANGUAGE TESTS PASSED")
