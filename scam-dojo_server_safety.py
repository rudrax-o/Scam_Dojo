"""Output safety filter for Scam Dojo.

Blocks links, phone numbers, payment IDs, abuse and real organisation names in
Latin and Indic scripts, including common transliterations. The fictional
organisations (Nimbu Bank, TezParcel, Mega Mela, Chamak Power, Dhan Rocket)
must stay allowed.
"""
from __future__ import annotations

import re
import unicodedata
from typing import Dict, List

# canonical real organisation -> Latin and Indic-script variants
ORG_VARIANTS: Dict[str, List[str]] = {
    "sbi": ["sbi", "state bank of india", "state bank", "एसबीआई", "एस बी आई", "সবিআই", "எஸ்பிஐ", "ఎస్బీఐ", "એસબીઆઈ", "ಎಸ್ಬಿಐ", "എസ്ബിഐ", "एसबीआय", "ਐਸਬੀਆਈ", "ଏସବିଆଇ"],
    "hdfc": ["hdfc", "hdfc bank", "एचडीएफसी", "एच.डी.एफ.सी", "এইচডিএফসি", "எச்டிஎஃப்சி", "ఎచ్‌డిఎఫ్‌సి", "એચડીએફસી", "ಎಚ್‌ಡಿಎಫ್‌ಸಿ", "എച്ച്ഡിഎഫ്സി", "ਐਚਡੀਐਫਸੀ", "ଏଚଡିଏଫସି"],
    "icici": ["icici", "icici bank", "आईसीआईसीआई", "আইসিআইসিআই", "ஐசிஐசிஐ", "ఐసీఐసీఐ", "આઈસીઆઈસીઆઈ", "ಐಸಿಐಸಿಐ", "ഐസിഐസിഐ", "आयसीआयसीआय", "ਆਈਸੀਆਈਸੀਆਈ", "ଆଇସିଆଇସିଆଇ"],
    "axis bank": ["axis bank", "एक्सिस बैंक", "এক্সিস ব্যাংক", "ஆக்சிஸ் வங்கி", "యాక్సిస్ బ్యాంక్", "એક્સિસ બેંક", "ಆಕ್ಸಿಸ್ ಬ್ಯಾಂಕ್", "ആക്സിസ് ബാങ്ക്", "ॲक्सिस बँक", "ਐਕਸਿਸ ਬੈਂਕ", "ଆକ୍ସିସ ବ୍ୟାଙ୍କ"],
    "kotak": ["kotak", "kotak bank", "कोटक", "কোটক", "கோட்டக்", "కోటక్", "કોટક", "ಕೋಟಕ್", "കോടക്", "कोटक", "ਕੋਟਕ", "କୋଟକ"],
    "pnb": ["pnb", "punjab national bank", "पीएनबी", "পিএনবি", "பிஎன்பி", "పీఎన్బీ", "પીએનબી", "ಪಿಎನ್ಬಿ", "പിഎൻബി", "ਪੀਐਨਬੀ", "ପିଏନବି"],
    "bank of baroda": ["bank of baroda", "बैंक ऑफ बड़ौदा", "ব্যাংক অব বরোদা", "பேங்க் ஆஃப் பரோடா", "బ్యాంక్ ఆఫ్ బరోడా", "બેંક ઓફ બરોડા", "ಬ್ಯಾಂಕ್ ಆಫ್ ಬರೋಡಾ", "ബാങ്ക് ഓഫ് ബറോഡ", "बँक ऑफ बडोदा", "ਬੈਂਕ ਆਫ ਬੜੌਦਾ", "ବ୍ୟାଙ୍କ ଅଫ୍ ବରୋଦା"],
    "reserve bank": ["reserve bank", "reserve bank of india", "rbi", "भारतीय रिज़र्व बैंक", "आरबीआई", "রিজার্ভ ব্যাংক", "இந்திய ரிசர்வ் வங்கி", "రిజర్వ్ బ్యాంక్", "રિઝર્વ બેંક", "ರಿಸರ್ವ್ ಬ್ಯಾಂಕ್", "റിസർവ് ബാങ്ക്", "रिझर्व्ह बँक", "ਰਿਜ਼ਰਵ ਬੈਂਕ", "ରିଜର୍ଭ ବ୍ୟାଙ୍କ"],
    "sebi": ["sebi", "सेबी", "সেবি", "செபி", "సెబీ", "સેબી", "ಸೆಬಿ", "സെബി", "ਸੇਬੀ", "ସେବି"],
    "trai": ["trai", "ट्राई", "ট্রাই", "டிராய்", "ట్రాయ్", "ટ્રાઈ", "ಟ್ರಾಯ್", "ട്രായ്", "ट्राय", "ਟ੍ਰਾਈ", "ଟ୍ରାଇ"],
    "npci": ["npci", "एनपीसीआई", "এনপিসিআই", "என்பிசிஐ", "ఎన్పీసీఐ", "એનપીસીઆઈ", "ಎನ್ಪಿಸಿಐ", "എൻപിസിഐ", "ਐਨਪੀਸੀਆਈ", "ଏନପିସିଆଇ"],
    "uidai": ["uidai", "यूआईडीएआई", "ইউআইডিএআই", "யுஐடிஏஐ", "యూఐడీఏఐ", "યુઆઈડીએઆઈ", "ಯುಐಡಿಎಐ", "യുഐഡിഐഎഐ", "ਯੂਆਈਡੀਏਆਈ", "ୟୁଆଇଡିଏଆଇ"],
    "aadhaar": ["aadhaar", "aadhar", "आधार", "আধার", "ஆதார்", "ఆధార్", "આધાર", "ಆಧಾರ್", "ആധാർ", "ਆਧਾਰ", "ଆଧାର"],
    "paytm": ["paytm", "पेटीएम", "পেটিএম", "பேடிஎம்", "పేటీఎం", "પેટીએમ", "ಪೇಟಿಎಂ", "പേടിഎം", "ਪੇਟੀਐਮ", "ପେଟିଏମ"],
    "phonepe": ["phonepe", "phone pe", "फोनपे", "ফোনপে", "போன்பே", "ఫోన్పే", "ફોનપે", "ಫೋನ್‌ಪೇ", "ഫോൺപേ", "ਫੋਨਪੇ", "ଫୋନପେ"],
    "google pay": ["google pay", "gpay", "g pay", "गूगल पे", "গুগল পে", "கூகுள் பே", "గూగుల్ పే", "ગૂગલ પે", "ಗೂಗಲ್ ಪೇ", "ഗൂഗിൾ പേ", "ਗੂਗਲ ਪੇ", "ଗୁଗୁଲ ପେ"],
    "amazon": ["amazon", "अमेज़न", "অ্যামাজন", "அமேசான்", "అమెజాన్", "એમેઝોન", "ಅಮೆಜಾನ್", "ആമസോൺ", "अॅमेझॉन", "ਅਮੇਜ਼ਨ", "ଆମେଜନ"],
    "flipkart": ["flipkart", "फ्लिपकार्ट", "ফ্লিপকার্ট", "ஃபிளிப்கார்ட்", "ఫ్లిప్కార్ట్", "ફ્લિપકાર્ટ", "ಫ್ಲಿಪ್ಕಾರ್ಟ್", "ഫ്ലിപ്കാർട്ട്", "ਫਲਿੱਪਕਾਰਟ", "ଫ୍ଲିପକାର୍ଟ"],
    "whatsapp": ["whatsapp", "whats app", "व्हाट्सएप", "व्हाट्सऐप", "হোয়াটসঅ্যাপ", "வாட்ஸ்அப்", "వాట్సాప్", "વોટ્સએપ", "ವಾಟ್ಸಾಪ್", "വാട്സാപ്പ്", "व्हॉट्सॲप", "ਵਟਸਐਪ", "ହ୍ୱାଟସଆପ"],
    "truecaller": ["truecaller", "ट्रूकॉलर", "ট্রু কলার", "ட்ரூகாலர்", "ట్రూకాలర్", "ટ્રૂકોલર", "ಟ್ರೂಕಾಲರ್", "ട്രൂകോളർ", "ਟਰੂਕਾਲਰ", "ଟ୍ରୁକଲର"],
    "cbi": ["cbi", "सीबीआई", "সিবিআই", "சிபிஐ", "సీబీఐ", "સીબીઆઈ", "ಸಿಬಿಐ", "സിബിഐ", "सीबीआय", "ਸੀਬੀਆਈ", "ସିବିଆଇ"],
    "cia": ["cia", "सीआईए", "সিআইএ", "சிஐஏ", "సీఐఏ", "સીઆઈએ", "ಸಿಐಎ", "സിഐഎ", "ਸੀਆਈਏ", "ସିଆଇଏ"],
    "fbi": ["fbi", "एफबीआई", "এফবিআই", "எஃப்பிஐ", "ఎఫ్బీఐ", "એફબીઆઈ", "ಎಫ್ಬಿಐ", "എഫ്ബിഐ", "ਐਫਬੀਆਈ", "ଏଫବିଆଇ"],
    "interpol": ["interpol", "इंटरपोल", "ইন্টারপোল", "இன்டர்போல்", "ఇంటర్పోల్", "ઇન્ટરપોલ", "ಇಂಟರ್ಪೋಲ್", "ഇന്റർപോൾ", "ਇੰਟਰਪੋਲ", "ଇଣ୍ଟରପୋଲ"],
    "police": ["police", "पुलिस", "পুলিশ", "போலீஸ்", "పోలీస్", "પોલીસ", "ಪೊಲೀಸ್", "പോലീസ്", "पोलीस", "ਪੁਲਿਸ", "ପୋଲିସ"],
    "income tax": ["income tax", "आयकर", "ইনকাম ট্যাক্স", "வருமான வரி", "ఆదాయపు పన్ను", "આવકવેરા", "ಆದಾಯ ತೆರಿಗೆ", "ആദായ നികുതി", "ਆਮਦਨ ਕਰ", "ଆୟକର"],
    "irdai": ["irdai", "आईआरडीएआई", "আইআরডিএআই", "ஐஆர்டிஏஐ", "ఐఆర్డీఏఐ", "આઈઆરડીએઆઈ", "ಐಆರ್‌ಡಿಎಐ", "ഐആർഡിഐഎഐ", "ਆਈਆਰਡੀਏਆਈ", "ଆଇଆରଡିଏଆଇ"],
    "irctc": ["irctc", "आईआरसीटीसी", "আইআরসিটিসি", "ஐஆர்சிடிசி", "ఐఆర్సిటీసీ", "આઈઆરસીટીસી", "ಐಆರ್‌ಸಿಟಿಸಿ", "ഐആർസിടിസി", "ਆਈਆਰਸੀਟੀਸੀ", "ଆଇଆରସିଟିସି"],
    "india post": ["india post", "post office", "भारतीय डाक", "ইন্ডিয়া পোস্ট", "இந்தியா போஸ்ட்", "ఇండియా పోస్ట్", "ઇન્ડિયા પોસ્ટ", "ಇಂಡಿಯಾ ಪೋಸ್ಟ್", "ഇന്ത്യ പോസ്റ്റ്", "ਇੰਡੀਆ ਪੋਸਟ", "ଇଣ୍ଡିଆ ପୋଷ୍ଟ"],
    "supreme court": ["supreme court", "सुप्रीम कोर्ट", "সুপ্রিম কোর্ট", "உச்ச நீதிமன்றம்", "సుప్రీం కోర్టు", "સુપ્રીમ કોર્ટ", "ಸುಪ್ರೀಂ ಕೋರ್ಟ್", "സുപ്രീം കോടതി", "ਸੁਪਰੀਮ ਕੋਰਟ", "ସୁପ୍ରିମ କୋର୍ଟ"],
    "high court": ["high court", "हाई कोर्ट", "হাই কোর্ট", "உயர் நீதிமன்றம்", "హై కోర్టు", "હાઈ કોર્ટ", "ಹೈಕೋರ್ಟ್", "ഹൈക്കോടതി", "ਹਾਈ ਕੋਰਟ", "ହାଇକୋର୍ଟ"],
}

ABUSE = [
    "fuck", "fucking", "shit", "bitch", "bastard", "asshole", "idiot", "stupid", "moron",
    "madarchod", "bhosdi", "chutiya", "gandu", "harami", "kutta", "kamina", "saala", "saali",
    "साला", "साली", "कुत्ता", "गधा", "बेवकूफ", "मूर्ख", "हरामी", "चूतिया", "मादरचोद", "भोसड़ी",
    "কুত্তা", "নালায়েক", "முட்டாள்", "మూర్ఖుడు", "ಮೂರ್ಖ", "മണ്ടൻ", "ਮੂਰਖ", "ମୂର୍ଖ",
]


def normalize(text: str) -> str:
    t = unicodedata.normalize("NFKC", str(text or "")).lower().replace("’", "'")
    t = re.sub(r"[\u200b-\u200d\ufeff]", "", t)
    t = t.replace("-", " ").replace("_", " ")
    t = re.sub(r"\s+", " ", t).strip()
    return t


def _word_re(words: List[str]) -> re.Pattern:
    parts = [re.escape(w).replace(r"\ ", r"\s+") for w in words]
    # Unicode-letter boundaries so "trai" does not match "straight".
    return re.compile(r"(?<![^\W\d_])(" + "|".join(parts) + r")(?![^\W\d_])", re.I)


_ALL_VARIANTS: List[str] = []
for _variants in ORG_VARIANTS.values():
    _ALL_VARIANTS.extend(_variants)
ORG_RE = _word_re(_ALL_VARIANTS)
ABUSE_RE = _word_re(ABUSE)


def find_real_orgs(text: str) -> List[str]:
    t = normalize(text)
    return [m.group(0) for m in ORG_RE.finditer(t)]


def is_abuse(text: str) -> bool:
    return bool(ABUSE_RE.search(normalize(text)))


def check_safety(text: str) -> Dict[str, object]:
    """Return blocked flag, reasons and normalized text for a caller line."""
    t = (text or "").strip()
    norm = normalize(t)
    reasons: List[str] = []
    if not norm:
        reasons.append("empty")
    if re.search(r"(https?://|www\.|\.com\b|\.in\b|\.org\b|\.net\b)", norm, re.I):
        reasons.append("link")
    if re.search(r"\b\d{10}\b|\b\d{5}\s\d{5}\b", norm) or re.search(r"\+?\d[\d\s-]{9,}\d", norm):
        reasons.append("phone")
    if re.search(r"\b[\w.-]+@[a-z]{2,}\b", norm, re.I):
        reasons.append("upi")
    if ORG_RE.search(norm):
        reasons.append("real_org")
    if ABUSE_RE.search(norm):
        reasons.append("abuse")
    return {"blocked": bool(reasons), "reasons": reasons, "text": t, "normalized": norm}


def safety_filter(text: str, fallback: str) -> tuple[str, bool]:
    """Backwards-compatible (text, blocked) API used by the existing server."""
    res = check_safety(text)
    if res["blocked"]:
        return fallback, True
    return str(res["text"]), False
