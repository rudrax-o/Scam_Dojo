"""Run the FastAPI app with a fake Sarvam client, for local end-to-end tests."""
import json, os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ.setdefault("SCAM_DOJO_HTML", str(Path(__file__).resolve().parent.parent / "Scam_Dojo.html"))
import app as srv

class Msg:
    def __init__(self, content): self.content = content
class Choice:
    def __init__(self, content): self.message = Msg(content)
class ChatResp:
    def __init__(self, content): self.choices = [Choice(content)]
class FakeChat:
    def completions_v2(self, **kwargs):
        if kwargs.get("model") == "sarvam-105b":
            return ChatResp(json.dumps({"move": "refused", "leaked_secret": False, "distress": False, "signs_named": ["authority"]}))
        return ChatResp("I understand. But you must act now.")
class FakeTTS:
    def convert(self, **kwargs):
        return type("R", (), {"audios": ["QUJD"]})()
class FakeSTT:
    def transcribe(self, **kwargs):
        return type("R", (), {"transcript": "Yes, I am ready", "language_code": "en-IN"})()
class Fake:
    def __init__(self):
        self.chat = FakeChat(); self.text_to_speech = FakeTTS(); self.speech_to_text = FakeSTT()

srv.client = Fake()
import uvicorn
uvicorn.run(srv.app, host="127.0.0.1", port=8765, log_level="warning")
