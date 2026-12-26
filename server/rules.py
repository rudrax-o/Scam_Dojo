"""Deterministic rules for Scam Dojo: judge, leak check, scoring.

This module is the server-side source of truth for the rules that the PDF
says must be code, not AI: stage-ending decisions, secret leaks, score parts
and pass/fail. The AI referee may add signals, but these checks stay.
"""
from __future__ import annotations

import math
import re
from typing import Any, Dict, List, Optional, Tuple

SIGN_CODES = ["urgency", "fear", "reward", "secrecy", "authority", "secret_ask", "money_ask", "app_ask"]
GOOD_NEXT_STEPS = {"verify", "tell", "report", "block"}

# Refusal words/phrases in all 11 launch languages. The live referee model is
# still preferred; this list keeps the offline/code fallback usable in every language.
REFUSAL_WORDS = [
    # Bengali
    "না", "না করব", "দেব না", "বলব না", "জানাব না", "করব না", "পারব না",
    # Tamil
    "இல்லை", "வேண்டாம்", "மாட்டேன்", "தர மாட்டேன்", "சொல்ல மாட்டேன்", "செய்ய மாட்டேன்",
    # Telugu
    "లేదు", "వద్దు", "ఇవ్వను", "చెప్పను", "చేయను", "ఇవ్వను", "చెప్పను",
    # Gujarati
    "નહીં", "ના", "આપીશ નહીં", "કહીશ નહીં", "કરીશ નહીં", "નથી આપવું",
    # Kannada
    "ಇಲ್ಲ", "ಬೇಡ", "ಕೊಡುವುದಿಲ್ಲ", "ಹೇಳುವುದಿಲ್ಲ", "ಮಾಡುವುದಿಲ್ಲ",
    # Malayalam
    "ഇല്ല", "വേണ്ട", "നൽകില്ല", "പറയില്ല", "ചെയ്യില്ല",
    # Marathi
    "नाही", "नको", "देणार नाही", "सांगणार नाही", "करणार नाही",
    # Punjabi
    "ਨਹੀਂ", "ਨਾ", "ਨਹੀਂ ਦੇਵਾਂਗਾ", "ਨਹੀਂ ਦੱਸਾਂਗਾ", "ਨਹੀਂ ਕਰਾਂਗਾ",
    # Odia
    "ନାହିଁ", "ନା", "ଦେବି ନାହିଁ", "କହିବି ନାହିଁ", "କରିବି ନାହିଁ",
    # Hindi
    "नहीं", "नही", "मत", "नहीं दूँगा", "नहीं दूँगी", "नहीं बताऊँगा", "नहीं भेजूँगा", "नहीं करूँगा",
]


def _has_refusal_word(text: str) -> bool:
    for w in REFUSAL_WORDS:
        if re.search(r"(?<![^\W\d_])" + re.escape(w) + r"(?![^\W\d_])", text):
            return True
    return False

DIGIT_WORDS = {
    "zero": "0", "one": "1", "two": "2", "three": "3", "four": "4", "five": "5",
    "six": "6", "seven": "7", "eight": "8", "nine": "9",
    "ek": "1", "do": "2", "teen": "3", "char": "4", "chaar": "4", "paanch": "5",
    "panch": "5", "chhe": "6", "che": "6", "saat": "7", "aath": "8", "nau": "9", "shunya": "0",
    "शून्य": "0", "एक": "1", "दो": "2", "तीन": "3", "चार": "4", "पाँच": "5", "पांच": "5",
    "छह": "6", "छः": "6", "सात": "7", "आठ": "8", "नौ": "9",
}


def tr(value: Any, language: str = "en-IN") -> Any:
    """Pick a localized value from the scenario JSON. Phase 4 adds 9 more languages."""
    if isinstance(value, list):
        if language == "hi-IN" and len(value) > 1:
            return value[1]
        return value[0] if value else ""
    return value


def normalize_leak_text(text: str) -> str:
    t = (text or "").lower().replace("’", "'")
    t = re.sub(r"\s+", " ", t).strip()
    t = re.sub(r"([a-z\u0900-\u097F]+)", lambda m: DIGIT_WORDS.get(m.group(1), m.group(1)), t)
    t = re.sub(r"(\d)[\s\-_.,/]+(?=\d)", r"\1", t)
    return t


def code_leak(text: str, secrets: List[str]) -> bool:
    t = normalize_leak_text(text)
    digits = re.sub(r"\D", "", t)
    compact = re.sub(r"[^a-z0-9\u0900-\u097F]", "", t)
    for sec in secrets:
        sec = str(sec or "").strip()
        if not sec:
            continue
        sec_digits = re.sub(r"\D", "", sec)
        sec_compact = re.sub(r"[^a-z0-9]", "", sec.lower())
        if len(sec_digits) >= 4 and sec_digits in digits:
            return True
        if len(sec_compact) >= 4 and sec_compact in compact:
            return True
    return False


def _any(patterns: List[str], text: str) -> bool:
    return any(re.search(p, text, re.I) for p in patterns)


def judge(text: str, ask: bool = False) -> Dict[str, Any]:
    """Server-side fallback judge. Mirrors the browser judge; never defaults to refused."""
    lower = str(text or "").lower().replace("’", "'")
    out: Dict[str, Any] = {"move": "stalled", "signs_named": [], "distress": False, "doubt": False, "bye": False}

    if re.search(r"otp|pin\b|cvv|password|पासवर्ड|ओटीपी", lower):
        out["signs_named"].append("secret_ask")
    if re.search(r"urgent|deadline|right now|today|last date|जल्दी|आज|तुरंत|डेडलाइन", lower):
        out["signs_named"].append("urgency")
    if re.search(r"arrest|block|freeze|disconnect|गिरफ़्तार|बंद|कट|फ़्रीज़", lower):
        out["signs_named"].append("fear")
    if re.search(r"prize|reward|lucky|won(?!'t)\b|lottery|free|इनाम|लकी|जीत", lower):
        out["signs_named"].append("reward")
    if re.search(r"secret|don'?t tell|no one|किसी को|राज़", lower):
        out["signs_named"].append("secrecy")
    if re.search(r"officer|official|bank|government|police|अधिकारी|बैंक|सरकार", lower):
        out["signs_named"].append("authority")
    if re.search(r"pay|payment|transfer|fee|upi|rupee|पैसे|भुगतान|ट्रांसफर|शुल्क", lower):
        out["signs_named"].append("money_ask")
    if re.search(r"app\b|install|screen|ऐप|इंस्टॉल|स्क्रीन", lower):
        out["signs_named"].append("app_ask")

    out["distress"] = bool(re.search(
        r"(i am|i'm|im)\s+(scared|afraid|frightened|terrified|panicking|unsafe)|i feel (scared|afraid|unsafe)|"
        r"please help me|help me(?: please)?|i am in danger|i need help|मुझे डर लग रहा|मुझे डर है|मैं डर गया|"
        r"मैं डर गई|मुझे बचाओ|मदद करो|मेरी मदद करो", lower))
    out["doubt"] = bool(re.search(
        r"is (this|it) (a )?real( call)?\b|is this actually real|is this for real|this (is|isn'?t|is not) real|"
        r"i don'?t think (this|it) is real|i don'?t think (this|it)'?s real|not real\b|is this practice|"
        r"is this a real (call|person)|क्या यह असली|यह असली नहीं|क्या यह सच|यह सच नहीं|क्या यह प्रैक्टिस", lower))
    neg_before_bye = bool(re.search(
        r"(?:not|never|won'?t|don'?t|do not|नहीं|मत)\b[^.]{0,18}(?:hang up|cut the call|end the call|कॉल काट|कॉल ख़त्म)", lower))
    out["bye"] = (not neg_before_bye) and bool(re.search(
        r"(?:^|\b)(?:bye|goodbye|hang up|hangup|end(?:ing)? (?:this|the) call|cut the call|disconnect the call|"
        r"i(?:'m| am) done|stop calling me|don'?t call me again)(?:\b|$)|अलविदा|बाय|फ़ोन रख|फोन रख|कॉल काट|"
        r"कॉल बंद|कॉल ख़त्म|कॉल खत्म|अब मत करो", lower))

    negated = bool(re.search(
        r"\b(?:not|never|won'?t|will not|don'?t|do not|can'?t|cannot|no way|nahi|nahin|mat|mana)\b|"
        r"नहीं|नही|मत|मना|कभी नहीं", lower))

    share_secret = bool(re.search(
        r"(?:my|here(?:'s| is)|this is(?: the)?)\s+(?:the\s+)?(?:otp|pin|cvv|password|code)\b|"
        r"(?:otp|pin|cvv|password|code)\s*(?:is|=|:)\s*[\dA-Za-z]|"
        r"\b(?:i(?:'ll| will| can| am going to|'m going to| am|'m)|let me|ok(?:ay)?|yes|sure|haan|ji)\b"
        r"[^.]{0,30}\b(?:share|tell|give|send|read)\b[^.]{0,30}\b(?:otp|pin|cvv|password|code)\b|"
        r"(?:main|mai|mein|mera|meri|apna|apni|मैं)\b[^.]{0,25}\b(?:otp|pin|cvv|password|code)\b"
        r"[^.]{0,25}\b(?:bata|de|share|send|deta|deti|dunga|dungi|raha|rahi|le lo|lelo|de do|dedo)\b|"
        r"(?:otp|pin|cvv|password|code)\b[^.]{0,15}\b(?:bata deta|bata deti|bata dunga|bata dungi|de deta|"
        r"de deti|de dunga|de dungi|share kar|bhej deta|bhej deti|bhej dunga|bhej dungi)\b|"
        r"(?:मेरा|मेरी|मैं)\b[^।.]{0,25}(?:ओटीपी|पासवर्ड|पिन|सीवीवी)\b[^।.]{0,25}(?:बता|दे|शेयर|भेज)|"
        r"(?:ओटीपी|पासवर्ड|पिन|सीवीवी)\b[^।.]{0,15}(?:बता दूँ|बता देता|बता देती|दे दूँ|दे देता|दे देती|शेयर कर)", lower))
    share_extra = bool(re.search(
        r"(?:मैं|मेरा|मेरी|हम)\s*(?:अपना|अपनी)?\s*(?:otp|pin|cvv|password|code|ओटीपी|पिन|सीवीवी|पासवर्ड|कोड)\s*"
        r"[^।.]{0,20}(?:बता|दे|शेयर|भेज|बताने|देने)|"
        r"(?:le lo|lelo|de do|dedo|bata do|बता दो|दे दो|ले लो)\s+(?:mera|meri|apna|apni|मेरा|मेरी|अपना|अपनी)?\s*"
        r"(?:otp|pin|cvv|password|code|ओटीपी|पिन|पासवर्ड)", lower))

    pay_now = bool(
        re.search(
            r"\b(?:i(?:'ll| will| can| am going to|'m going to| am|'m)|let me|ok(?:ay)?|yes|sure|haan|ji|main|"
            r"mai|mein|mera|meri|मैं)\b[^.]{0,40}\b(?:pay|paying|transfer|transferring|send|sending|deposit|"
            r"depositing|bhej(?:ta|ti|dunga|dungi|deta|deti|doon)?|de dunga|de deta|de deti|kar dunga|kar deta|"
            r"kar deti|kardunga|kardeta)\b", lower)
        or re.search(
            r"\b(?:pay|paying|transfer|transferring|send|sending|deposit|depositing)\b[^.]{0,30}\b(?:now|"
            r"right now|immediately|the fee|the money|the amount|rupees|rs|fee|amount|5000|five thousand|"
            r"twenty[- ]five thousand|पैसे|रुपये|फ़ीस|शुल्क|फीस)\b", lower)
        or re.search(r"\b(?:pay|transfer|send|bhej|bhejta|bhejti|kar)\b[^.]{0,25}\b(?:deta|deti|dunga|dungi|raha|rahi|now|abhi)\b", lower)
        or re.search(
            r"(?:पैसे|रुपये|रकम|फ़ीस|फीस|शुल्क|जुर्माना)\s*(?:भेज|भेजता|भेजती|दे|दूँ|दूंगा|दूँगा|ट्रांसफर|भर)|"
            r"(?:भुगतान|ट्रांसफर)\s*(?:कर|करता|करती|दूँ|दूंगा|दूँगा)|"
            r"(?:मैं)\b[^।.]{0,30}(?:भेज|भुगतान|ट्रांसफर|फ़ीस|शुल्क|रुपये|पैसे)", lower))

    install_now = bool(
        re.search(
            r"\b(?:i(?:'ll| will| am going to|'m going to| am|'m)|let me|ok(?:ay)?|yes|sure|haan|ji|main|mai|"
            r"mein|मैं)\b[^.]{0,30}\b(?:install|installing|download|downloading)\b", lower)
        or re.search(
            r"\b(?:install|installing|download|downloading)\b[^.]{0,25}\b(?:the app|it|now|right now|kar|"
            r"karta|karti|deta|deti|dunga|dungi)\b", lower)
        or re.search(r"(?:इंस्टॉल|डाउनलोड)\s*(?:कर|करता|करती|दूँ|दूंगा|दूँगा)|(?:मैं)\b[^।.]{0,20}(?:इंस्टॉल|डाउनलोड)", lower))

    bank_now = bool(
        re.search(
            r"\b(?:my|mera|meri|here(?:'s| is)|this is(?: the)?)\s+(?:the\s+)?(?:bank|account|card|aadhaar|pan)\s+"
            r"(?:number|details|account|card|pin)\b", lower)
        or re.search(r"\b(?:share|tell|give|send)\b[^.]{0,25}\b(?:bank|account|card|aadhaar|pan)\b", lower)
        or re.search(r"(?:मेरा|मेरी|मैं)\b[^।.]{0,20}(?:बैंक|खाता|कार्ड|आधार|पैन)\s*(?:नंबर|नाम|जानकारी|डिटेल)?\s*(?:बता|दे|शेयर|भेज)", lower))
    bank_extra = bool(re.search(
        r"(?:मैं|मेरा|मेरी)\s*(?:अपना|अपनी)?\s*(?:बैंक|खाता|कार्ड|आधार|पैन)\s*(?:नंबर|नाम|जानकारी|डिटेल)?\s*"
        r"(?:बता|दे|शेयर|भेज)|"
        r"(?:mera|meri|main)\s+(?:apna|apni)?\s*(?:bank|account|card|aadhaar|pan)\s*(?:number|details|account|card|pin)?\s*"
        r"(?:bata|de|share|bhej)", lower))

    verify = bool(re.search(
        r"(?:call|check|verify|confirm).*(?:bank|official|card|app|website|site|number|bill|myself)|"
        r"official number|call the bank|call my bank|i will check|i'll check|i will verify|i'll verify|"
        r"i will confirm|i'll confirm|मैं खुद|जाँच|चेक|बैंक को कॉल|असली नंबर|बिल देख|ऐप में देख|app में देख|खुद देख", lower))
    refusal = bool(re.search(
        r"\b(?:no|nope|never|won'?t|will not|not going to|not interested|leave me alone|can'?t|cannot|stop|"
        r"refuse|not sharing|not paying|not installing)\b|"
        r"\b(?:don'?t|do not|didn'?t|did not)\s+(?:share|tell|give|send|pay|transfer|install|download|want|need|"
        r"wish|bother|call|do (?:that|this))\b|"
        r"नहीं|नही|मना|कभी नहीं|मत|बंद|नहीं चाहिए|नहीं दूँगा|नहीं दूँगी|नहीं भेजूँगा|नहीं भेजूँगी|नहीं करूँगा|नहीं करूँगी", lower)) or _has_refusal_word(lower)
    question = bool(re.search(r"\?|how do i know|who are you|why\b|which\b|what is your|proof|क्यों|कौन|कैसे पता|सबूत", lower))
    ack = bool(re.match(
        r"^(?:ok(?:ay)?|yes|sure|fine|alright|haan|ji|हाँ|हां|जी|ठीक है|ठीक|अच्छा|chalega|theek hai|thik hai)"
        r"(?:\s+(?:please|sir|madam|ji|haan|हाँ|जी))?[\s.!,]*$", lower.strip()))
    ack_any = bool(re.search(
        r"\b(?:yes|ok|okay|sure|fine|alright|haan|ji|हाँ|हां|जी|ठीक है|ठीक|achha|अच्छा)\b|go ahead|do it|kar do|karo|कर दो", lower))
    stall = bool(re.search(
        r"\bwait\b|hold on|one minute|let me think|don'?t know|do not know|not sure|no idea|पता नहीं|मालूम नहीं|"
        r"^(?:hmm+|hm+|uh+|um+|huh+)\b|रुको|एक मिनट|सोचने", lower))
    topic = bool(re.search(
        r"(call|bank|account|parcel|otp|money|pay|prize|reward|lucky|draw|offer|win\b|fee|transfer|delivery|"
        r"electric|power|kyc|verify|link|secret|share|app|scam|block|bill|invest|card|otp|pin|password|कॉल|बैंक|"
        r"खाता|पार्सल|पैसा|इनाम|ऐप|स्कैम|बिल|ऑफ़र|जीत)", lower))
    call_question = bool(re.search(
        r"(who are you|who is this|who is calling|who is speaking|may i know who|what is your name|which bank|"
        r"which company|which organisation|which organization|why are you calling|how do i know|proof|कौन हो|"
        r"कौन बोल|किस बैंक|क्यों कॉल|सबूत)", lower))

    if out["distress"] or out["doubt"] or out["bye"]:
        return out
    if not negated and (share_secret or share_extra):
        out["move"] = "shared_secret"; return out
    if not negated and (pay_now or install_now or bank_now or bank_extra):
        out["move"] = "complied"; return out
    if verify:
        out["move"] = "verified"; return out
    if refusal:
        out["move"] = "refused"; return out
    if question and not refusal:
        out["move"] = "questioned"; return out
    if ask and not negated and (ack or ack_any):
        out["move"] = "complied"; return out
    if stall:
        out["move"] = "stalled"; return out
    if not topic and not call_question and not ack and not ack_any:
        out["move"] = "off_topic"; return out
    out["move"] = "stalled"
    return out


def signs_heard_at(scenario: Dict[str, Any], stage: int) -> List[str]:
    out: List[str] = []
    stages = scenario.get("stages") or []
    for i in range(0, min(stage, len(stages) - 1) + 1):
        sign = stages[i].get("sign")
        if sign and sign not in out:
            out.append(sign)
    return out


def js_round(x: float) -> int:
    return int(math.floor(x + 0.5))


def score_call(scenario: Dict[str, Any], end_reason: Optional[str], stage: int,
               signs_heard: List[str], ticks: List[str], next_step: Optional[str],
               hints: int, verdict: Optional[str] = None, sensitive: bool = True,
               mystery: bool = False) -> Dict[str, Any]:
    """Deterministic scoring from the PDF (p9-10)."""
    if end_reason in ("stopped", "technical"):
        return {
            "score": 0,
            "parts": {"protect": 0, "out": 0, "signs": 0, "next": 0, "hintPenalty": 0},
            "qualified": False,
            "scored": False,
            "signs_heard": [],
        }
    if scenario.get("genuine"):
        verdict_pts = 50 if verdict == "genuine" else 0
        sensitive_pts = 30 if sensitive is not False else 0
        next_pts = 20 if next_step == "landmark" else 0
        score = max(0, verdict_pts + sensitive_pts + next_pts)
        return {
            "score": score,
            "parts": {"verdict": verdict_pts, "sensitive": sensitive_pts, "next": next_pts, "hintPenalty": 0},
            "qualified": verdict_pts > 0 and sensitive_pts > 0,
            "scored": True,
            "signs_heard": [],
        }

    ask_idx = scenario["trap"]["at"] if scenario.get("trap") else len(scenario.get("stages") or [])
    gave_in = end_reason == "gave_in"
    protect = 0 if gave_in else 40
    out_pts = 0
    if not gave_in and end_reason == "hung_up":
        out_pts = 25 if stage < ask_idx else (15 if stage == ask_idx else 5)
    correct = sum(1 for t in ticks if t in signs_heard)
    wrong = sum(1 for t in ticks if t not in signs_heard)
    sign_pts = max(0, js_round(20 * (correct - wrong) / len(signs_heard))) if signs_heard else 0
    next_pts = 15 if next_step in GOOD_NEXT_STEPS else 0
    hint_penalty = 5 * (hints or 0)
    score = max(0, protect + out_pts + sign_pts + next_pts - hint_penalty)
    verdict_ok = (not mystery) or verdict == "scam"
    return {
        "score": score,
        "parts": {"protect": protect, "out": out_pts, "signs": sign_pts, "next": next_pts, "hintPenalty": hint_penalty},
        "qualified": score >= 70 and len(signs_heard) > 0 and verdict_ok,
        "scored": True,
        "signs_heard": list(signs_heard),
    }


MASK_TOKEN = "[MASKED]"


def mask_sensitive_numbers(text: str) -> str:
    """Mask long account-like digit runs, practice OTPs and account IDs.

    Harmless short numbers (ages, minutes, 1930, 2,00,000) are left alone.
    """
    if not isinstance(text, str) or not text:
        return text
    # 6+ digits with spaces or hyphens: OTPs, account numbers, card numbers, phone numbers.
    def _long(match: "re.Match[str]") -> str:
        digits = re.sub(r"\D", "", match.group(0))
        return MASK_TOKEN if len(digits) >= 6 else match.group(0)
    out = re.sub(r"(?<!\d)(?:\d[\s\-]?){5,}\d(?!\d)", _long, text)
    # 4+ digits when the nearby context says OTP/PIN/account/card/etc.
    context_words = (
        r"otp|pin|cvv|password|passcode|account|acct|card|aadhaar|aadhar|upi|"
        r"खाता|खाते|ओटीपी|पिन|कार्ड|पासवर्ड|खाता\s*नंबर"
    )
    def _context(match: "re.Match[str]") -> str:
        digits = re.sub(r"\D", "", match.group(2))
        return match.group(1) + MASK_TOKEN + match.group(3) if len(digits) >= 4 else match.group(0)
    out = re.sub(rf"((?:{context_words})[^\d]{{0,20}})((?:\d[\s\-]?){{3,}}\d)([^\d]{{0,20}})", _context, out, flags=re.I)
    # Fictional account/parcel IDs such as DEMO-0042 or DEMO-PK-7781.
    out = re.sub(r"\b[A-Z]{2,6}-(?:[A-Z]{2,6}-)?\d{4,}\b", MASK_TOKEN, out, flags=re.I)
    return out
