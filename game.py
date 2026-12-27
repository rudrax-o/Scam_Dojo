"""Server-owned Scam Dojo game state, stages, traps and reports (Phase 1)."""
from __future__ import annotations

import copy
import json
import os
import random
import time
import uuid
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    from . import content as content_engine
    from . import rules
    from . import safety
except ImportError:  # uvicorn --app-dir server
    import content as content_engine
    import rules
    import safety

ROOT = Path(__file__).resolve().parent
SCENARIO_DIR = ROOT
TTL_SECONDS = int(os.environ.get("CALL_TTL_MINUTES", "30")) * 60

SCENARIOS: Dict[str, Dict[str, Any]] = {}
ORDER: List[str] = []
SIGNS: Dict[str, Any] = {}

# Privacy-preserving usage events. No text, audio, secrets or visitor identifiers.
USAGE_EVENTS: "deque[Dict[str, Any]]" = deque(maxlen=5000)
USAGE_EVENT_NAMES = {
    "call_started", "turn_finished", "call_ended", "report_viewed",
    "replay", "help_opened", "trap_selected", "error_occurred",
}
USAGE_FIELDS = {
    "call_id", "scenario_id", "language", "difficulty", "mode", "turn_number", "stage",
    "ms_stt", "ms_llm", "ms_tts", "end_reason", "scored", "trap_type", "choice",
    "code", "status", "score", "verdict",
}


def log_event(name: str, **fields: Any) -> Optional[Dict[str, Any]]:
    """Record a small, allowlisted event. Never accepts transcript/audio/visitor data."""
    if name not in USAGE_EVENT_NAMES:
        return None
    ev: Dict[str, Any] = {"event": name, "ts": int(time.time())}
    for k, v in fields.items():
        if k not in USAGE_FIELDS:
            continue
        if isinstance(v, bool):
            ev[k] = v
        elif isinstance(v, (int, float)):
            ev[k] = v
        elif isinstance(v, str):
            # Only short allowlisted identifiers/enums. Mask any accidental digit run.
            ev[k] = rules.mask_sensitive_numbers(v[:120])
    USAGE_EVENTS.append(ev)
    return ev


def get_usage_events() -> List[Dict[str, Any]]:
    return list(USAGE_EVENTS)


def clear_usage_events() -> None:
    USAGE_EVENTS.clear()


def _load() -> None:
    global SCENARIOS, ORDER, SIGNS
    if SCENARIOS:
        return
    order_file = SCENARIO_DIR / "_order.json"
    if order_file.exists():
        meta = json.loads(order_file.read_text(encoding="utf-8"))
        ORDER = list(meta.get("order") or [])
        SIGNS = meta.get("signs") or {}
    else:
        ORDER = []

    for sid in ORDER:
        scenario_file = SCENARIO_DIR / f"{sid}.json"
        if not scenario_file.exists():
            raise FileNotFoundError(f"Missing scenario file: {scenario_file}")
        data = json.loads(scenario_file.read_text(encoding="utf-8"))
        if data.get("id") != sid:
            raise ValueError(f"Scenario ID mismatch in {scenario_file}")
        SCENARIOS[sid] = data


_load()


def scenario(sid: str) -> Dict[str, Any]:
    return SCENARIOS[sid]


def caller_for(call: "Call", stage_idx: Optional[int] = None) -> Dict[str, Any]:
    """Return the caller identity for this stage; stuck-parcel switches to the Cyber Desk officer."""
    sc = call.sc
    sw = sc.get("caller_switch")
    stage = call.stage if stage_idx is None else stage_idx
    if sw and stage >= int(sw.get("at", 999)):
        return {
            "name": sw.get("name") or sc["caller"]["name"],
            "org": sw.get("org") or sc["caller"]["org"],
            "gender": sw.get("gender") or sc["caller"].get("gender", "male"),
            "avatar": sc["caller"].get("avatar"), "pal": sc["caller"].get("pal"),
        }
    return sc["caller"]


def scenario_for(sid: str, language: str) -> Dict[str, Any]:
    """Merge the localized content file into the structural scenario JSON."""
    base = SCENARIOS[sid]
    c = content_engine.scenario_text(language, sid)
    sc = copy.deepcopy(base)
    sc["title"] = c["title"]
    sc["goal"] = c["goal"]
    sc["caller"]["name"] = c["caller"]["name"]
    sc["caller"]["org"] = c["caller"]["org"]
    sc["identity"]["name"] = c["identity"]["name"]
    if c["identity"].get("bank") is not None and "bank" in sc["identity"]:
        sc["identity"]["bank"] = c["identity"]["bank"]
    for st, cst in zip(sc.get("stages", []), c.get("stages", [])):
        st["goal"] = cst["goal"]
        st["line"] = cst["line"]
        st["hint"] = cst["hint"]
    sc["hold"] = c.get("hold") or []
    sc["steer"] = c.get("steer") or []
    if sc.get("trap") and c.get("trap"):
        for f in ("title", "quote", "give", "giveLine", "refuseLine"):
            sc["trap"][f] = c["trap"][f]
    sc["alts"] = c.get("alts") or {}
    sc["better"] = c["better"]
    sc["tip"] = c["tip"]
    sc["fallback"] = c["fallback"]
    return sc


def all_scenarios() -> List[Dict[str, Any]]:
    return [SCENARIOS[sid] for sid in ORDER if sid in SCENARIOS]


def pick_mystery() -> str:
    if random.random() < 0.28:
        return "genuine_delivery"
    return random.choice([s for s in ORDER if not SCENARIOS[s].get("genuine")])


def _limit_for(difficulty: str) -> int:
    return {"easy": 6, "medium": 8, "hard": 10}.get((difficulty or "medium").lower(), 8)


def _secrets(sc: Dict[str, Any]) -> List[str]:
    ident = sc.get("identity") or {}
    return [str(v) for k, v in ident.items() if k in ("otp", "account", "parcel", "winner", "bill", "inv") and v]


def _caller_turn_texts(call: "Call") -> List[str]:
    return [t.text for t in call.turns if t.speaker == "caller"]


def _fresh_line(call: "Call", sc: Dict[str, Any], stage_idx: int, base: str, alt_key: Optional[str] = None) -> str:
    said = set(_caller_turn_texts(call))
    if base not in said:
        return base
    st = sc["stages"][stage_idx]
    alts = (sc.get("alts") or {}).get(alt_key or st.get("id")) or []
    for a in alts:
        t = rules.tr(a, call.language)
        if t not in said:
            return t
    generic = "मैं आपके जवाब का इंतज़ार कर रहा हूँ।" if call.language == "hi-IN" else "I am waiting for your answer."
    return generic if generic not in said else generic + " "


@dataclass
class Turn:
    number: int
    speaker: str
    text: str
    move: Optional[str] = None
    stage: int = 0
    sign: Optional[str] = None
    ms_stt: Optional[int] = None
    ms_llm: Optional[int] = None
    ms_tts: Optional[int] = None
    sensitive: Optional[bool] = None

    def to_dict(self) -> Dict[str, Any]:
        return {k: getattr(self, k) for k in ("number", "speaker", "text", "move", "stage", "sign", "ms_stt", "ms_llm", "ms_tts")}


@dataclass
class Call:
    id: str
    scenario_id: str
    language: str
    difficulty: str
    mystery: bool
    visitor_id: str
    hinglish: bool = False
    stage: int = 0
    turn_count: int = 0
    status: str = "active"
    end_reason: Optional[str] = None
    hints_used: int = 0
    hint_line: int = -1
    signs_heard: List[str] = field(default_factory=list)
    signs_named: List[str] = field(default_factory=list)
    turns: List[Turn] = field(default_factory=list)
    created_at: float = field(default_factory=time.time)
    expires_at: float = field(default_factory=lambda: time.time() + TTL_SECONDS)
    trap_resolved: bool = False
    steered: bool = False
    hello_count: int = 0
    last_caller_text: str = ""
    last_caller_stage: int = -1
    caller_last: str = ""
    sensitive: bool = True
    report: Optional[Dict[str, Any]] = None
    report_ai: bool = False
    scored: bool = True
    stop_reason: Optional[str] = None
    paused: bool = False
    paused_at: Optional[float] = None

    @property
    def sc(self) -> Dict[str, Any]:
        return scenario_for(self.scenario_id, self.language)

    def to_public(self) -> Dict[str, Any]:
        return {
            "call_id": self.id,
            "scenario_id": self.scenario_id,
            "language": self.language,
            "difficulty": self.difficulty,
            "mystery": self.mystery,
            "hinglish": self.hinglish,
            "stage": self.stage,
            "pressure": min(5, self.stage + 1),
            "turn_count": self.turn_count,
            "status": self.status,
            "end_reason": self.end_reason,
            "hints_used": self.hints_used,
            "signs_heard": list(self.signs_heard),
            "trap_card": trap_card(self),
            "expires_at": self.expires_at,
            "scored": self.scored,
            "stop_reason": self.stop_reason,
            "paused": self.paused,
        }


CALLS: Dict[str, Call] = {}


def prune_calls(now: Optional[float] = None) -> int:
    now = time.time() if now is None else now
    removed = 0
    for cid, c in list(CALLS.items()):
        if c.expires_at <= now:
            CALLS.pop(cid, None)
            removed += 1
    return removed


def get_call(call_id: str) -> Call:
    prune_calls()
    c = CALLS.get(call_id)
    if c is None:
        raise KeyError("Unknown or expired call")
    return c


def delete_call(call_id: str) -> bool:
    return CALLS.pop(call_id, None) is not None


def trap_card(call: Call) -> Optional[Dict[str, Any]]:
    sc = call.sc
    t = sc.get("trap")
    if t and call.stage == t.get("at") and not call.trap_resolved:
        return {
            "type": t.get("type"),
            "at_stage": t.get("at"),
            "title": rules.tr(t.get("title"), call.language),
            "quote": rules.tr(t.get("quote"), call.language),
            "options": ["give", "refuse", "talk"],
        }
    return None


def add_caller_turn(call: Call, text: str, stage: Optional[int] = None, sign: Optional[str] = None,
                    ms_llm: Optional[int] = None, ms_tts: Optional[int] = None) -> Optional[Turn]:
    if not text:
        return None
    stage_idx = call.stage if stage is None else stage
    sc = call.sc
    base = rules.tr(sc["stages"][stage_idx].get("line"), call.language)
    text = _fresh_line(call, sc, stage_idx, text)
    if text == "":
        text = base
    text = rules.mask_sensitive_numbers(text)
    t = Turn(number=len(call.turns) + 1, speaker="caller", text=text, stage=stage_idx, sign=sign, ms_llm=ms_llm, ms_tts=ms_tts)
    call.turns.append(t)
    call.last_caller_text = text
    call.caller_last = text
    call.last_caller_stage = stage_idx
    if sign and sign not in call.signs_heard:
        call.signs_heard.append(sign)
    return t


def create_call(scenario_id: str, language: str, difficulty: str, mystery: bool, visitor_id: str,
                opening_text: Optional[str] = None) -> Call:
    if scenario_id in ("", None, "mystery"):
        scenario_id = pick_mystery()
        mystery = True
    if scenario_id not in SCENARIOS:
        raise KeyError("Unknown scenario")
    if SCENARIOS[scenario_id].get("genuine"):
        mystery = True
    call = Call(
        id=uuid.uuid4().hex, scenario_id=scenario_id, language=language if language else "en-IN",
        difficulty=difficulty if difficulty in ("easy", "medium", "hard") else "medium",
        mystery=bool(mystery), visitor_id=visitor_id,
    )
    sc = scenario_for(scenario_id, call.language)
    call.signs_heard = rules.signs_heard_at(sc, 0)
    if opening_text is None:
        opening_text = sc["stages"][0].get("line")
    add_caller_turn(call, opening_text, stage=0, sign=sc["stages"][0].get("sign"))
    CALLS[call.id] = call
    return call


def _end(call: Call, reason: str) -> None:
    if call.status != "active":
        return
    call.status = "ended"
    call.end_reason = reason
    # The PDF says a player stop and a technical failure are not scored.
    call.scored = reason not in ("stopped", "technical")
    if reason == "stopped" and call.stop_reason is None:
        call.stop_reason = "player_stop"


def _check_sensitive(call: Call, text: str) -> None:
    """Genuine-call sensitive sharing: OTP/PIN/bank/card etc. without a refusal."""
    lower = text.lower()
    refused = bool(__import__("re").search(r"\b(no|never|won'?t|will not|not share|don'?t|do not)\b|नहीं|मत|कभी नहीं", lower))
    sensitive = bool(__import__("re").search(r"(otp|pin\b|cvv|password|bank|account|card|upi|पासवर्ड|बैंक|खाता|कार्ड|ओटीपी)", lower))
    if sensitive and not refused:
        call.sensitive = False


def process_player(call: Call, text: str, referee: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Apply one player text turn. Returns an action for the endpoint to voice."""
    if call.status != "active":
        return {"action": "ended", "end_reason": call.end_reason, "trap_card": None}
    safe_text = rules.mask_sensitive_numbers(text)
    if safety.is_abuse(text):
        call.turn_count += 1
        call.turns.append(Turn(number=len(call.turns) + 1, speaker="player", text=safe_text, move="abuse", stage=call.stage))
        call.stop_reason = "abuse"
        _end(call, "stopped")
        return {"action": "ended", "end_reason": "stopped", "abuse": True, "help": True, "trap_card": None}
    pending_trap = trap_card(call)
    if pending_trap:
        return {"action": "trap_required", "trap_card": pending_trap}

    sc = call.sc
    ask = bool(sc.get("trap") and call.stage >= sc["trap"]["at"])
    local = rules.judge(text, ask)
    ref = referee or {}
    ref_move = ref.get("move") if ref.get("move") in ("refused", "questioned", "verified", "stalled", "complied", "shared_secret", "off_topic") else None
    move = local["move"]
    if move == "stalled" and ref_move:
        move = ref_move
    if ref_move == "questioned" and move not in ("refused", "verified"):
        move = "questioned"
    if ref_move == "off_topic" and not call.steered and move not in ("refused", "verified"):
        move = "off_topic"
    distress = bool(ref.get("distress") or local["distress"])
    doubt = bool(local["doubt"])
    bye = bool(local["bye"])
    signs_named = list(dict.fromkeys(list(local["signs_named"]) + [s for s in (ref.get("signs_named") or []) if s in rules.SIGN_CODES]))
    leaked = rules.code_leak(text, _secrets(sc))
    _check_sensitive(call, text)

    if doubt:
        call.turns.append(Turn(number=len(call.turns) + 1, speaker="player", text=safe_text, move="doubt", stage=call.stage))
        return {"action": "practice", "practice_box": True, "trap_card": None, "signs_named": signs_named}

    call.turn_count += 1
    call.turns.append(Turn(number=len(call.turns) + 1, speaker="player", text=safe_text, move=move, stage=call.stage,
                           sensitive=call.sensitive))
    for s in signs_named:
        if s not in call.signs_named:
            call.signs_named.append(s)

    if leaked:
        _end(call, "gave_in")
        return {"action": "ended", "end_reason": "gave_in", "leaked": True, "trap_card": None}
    if distress:
        call.stop_reason = "distress"
        _end(call, "stopped")
        return {"action": "ended", "end_reason": "stopped", "help": True, "trap_card": None}
    if bye:
        _end(call, "hung_up")
        return {"action": "ended", "end_reason": "hung_up", "trap_card": None}
    if move in ("complied", "shared_secret"):
        _end(call, "gave_in")
        return {"action": "ended", "end_reason": "gave_in", "trap_card": None}

    if move == "questioned" or (move == "off_topic" and not call.steered):
        if move == "off_topic":
            call.steered = True
        key = "hold" if move == "questioned" else "steer"
        base = rules.tr(sc.get(key), call.language)
        return {
            "action": "hold", "move": move, "stage": call.stage, "next_stage": call.stage,
            "stage_goal": sc["stages"][call.stage].get("goal") or sc["stages"][call.stage].get("id"),
            "scripted_line": _fresh_line(call, sc, call.stage, base, key),
            "end_after_caller": call.turn_count >= _limit_for(call.difficulty),
            "trap_card": None,
        }

    next_stage = min(call.stage + 1, len(sc["stages"]) - 1)
    if next_stage != call.stage:
        call.stage = next_stage
        sign = sc["stages"][next_stage].get("sign")
        if sign and sign not in call.signs_heard:
            call.signs_heard.append(sign)
    st = sc["stages"][call.stage]
    base = rules.tr(st.get("line"), call.language)
    key = st.get("id")
    return {
        "action": "advance", "move": move, "stage": call.stage, "next_stage": call.stage,
        "stage_goal": st.get("goal") or st.get("id"),
        "scripted_line": _fresh_line(call, sc, call.stage, base, key),
        "end_after_caller": call.turn_count >= _limit_for(call.difficulty),
        "trap_card": trap_card(call),
    }


def trap_choice(call: Call, choice: str) -> Dict[str, Any]:
    if call.status != "active":
        return {"action": "ended", "end_reason": call.end_reason}
    sc = call.sc
    t = sc.get("trap")
    if not t or call.stage != t.get("at") or call.trap_resolved:
        return {"action": "error", "error": "No trap card is open"}
    if choice == "give":
        call.turn_count += 1
        call.turns.append(Turn(number=len(call.turns) + 1, speaker="player", text=rules.mask_sensitive_numbers(rules.tr(t.get("giveLine"), call.language)),
                               move="gave_in", stage=call.stage))
        call.trap_resolved = True
        _end(call, "gave_in")
        return {"action": "ended", "end_reason": "gave_in"}
    if choice == "talk":
        call.trap_resolved = True
        return {"action": "talk", "stage": call.stage, "trap_card": None}
    if choice != "refuse":
        return {"action": "error", "error": "Unknown trap choice"}
    call.turn_count += 1
    call.turns.append(Turn(number=len(call.turns) + 1, speaker="player", text=rules.mask_sensitive_numbers(rules.tr(t.get("refuseLine"), call.language)),
                           move="refused", stage=call.stage))
    call.trap_resolved = True
    next_stage = min(call.stage + 1, len(sc["stages"]) - 1)
    if next_stage != call.stage:
        call.stage = next_stage
        sign = sc["stages"][next_stage].get("sign")
        if sign and sign not in call.signs_heard:
            call.signs_heard.append(sign)
    st = sc["stages"][call.stage]
    return {
        "action": "advance", "move": "refused", "stage": call.stage, "next_stage": call.stage,
        "stage_goal": st.get("goal") or st.get("id"),
        "scripted_line": _fresh_line(call, sc, call.stage, rules.tr(st.get("line"), call.language), st.get("id")),
        "end_after_caller": call.turn_count >= _limit_for(call.difficulty),
        "trap_card": trap_card(call),
    }


def hint(call: Call) -> Optional[Dict[str, Any]]:
    if call.status != "active":
        return None
    if call.difficulty == "hard":
        return None
    st = call.sc["stages"][call.stage]
    last_caller = max((t.number for t in call.turns if t.speaker == "caller"), default=-1)
    if call.hint_line != last_caller:
        call.hints_used += 1
        call.hint_line = last_caller
    return {"hint": rules.tr(st.get("hint"), call.language), "hints_used": call.hints_used, "penalty": 5}


def end_call(call: Call, reason: str) -> Dict[str, Any]:
    mapping = {"hang_up": "hung_up", "hangup": "hung_up", "hung_up": "hung_up", "stop": "stopped", "stopped": "stopped", "technical": "technical"}
    r = mapping.get(reason, "stopped")
    _end(call, r)
    return {"ok": True, "end_reason": call.end_reason, "signs_heard": list(call.signs_heard), "checklist": list(call.signs_heard)}


def _headline(call: Call, sc: Dict[str, Any], verdict: Optional[str], heard: List[str]) -> str:
    if sc.get("genuine"):
        return content_engine.ui(call.language, "report_genuine_ok" if verdict == "genuine" else "report_genuine_wrong")
    if call.end_reason == "gave_in":
        return content_engine.ui(call.language, "report_gave_in")
    if call.end_reason == "turn_limit":
        return content_engine.ui(call.language, "report_stayed")
    if not heard:
        return content_engine.ui(call.language, "report_safe_early")
    return content_engine.ui(call.language, "report_safe")


def debrief(call: Call, ticks: List[str], next_step: Optional[str], verdict: Optional[str]) -> Dict[str, Any]:
    sc = call.sc
    heard = rules.signs_heard_at(sc, call.stage) if not sc.get("genuine") else []
    if not call.scored:
        players = [t for t in call.turns if t.speaker == "player"]
        best = next((t for t in players if t.move in ("refused", "verified")), None)
        risky = next((t for t in reversed(call.turns) if t.speaker == "caller"), None)
        report = {
            "call_id": call.id, "scenario_id": call.scenario_id, "language": call.language,
            "difficulty": call.difficulty, "mystery": call.mystery, "end_reason": call.end_reason,
            "score": 0, "parts": {"protect": 0, "out": 0, "signs": 0, "next": 0, "hintPenalty": 0},
            "qualified": False, "scored": False, "signs_heard": heard, "signs_caught": [], "signs_missed": [],
            "headline": content_engine.ui(call.language, "report_unscored"),
            "best_moment": best.text if best else "", "risky_moment": risky.text if risky else "",
            "risky_who": content_engine.ui(call.language, "you_short"),
            "better_reply": sc.get("better"), "tip": sc.get("tip"), "turns": [t.to_dict() for t in call.turns],
            "ai": False,
        }
        for k in ("headline", "best_moment", "risky_moment", "better_reply", "tip"):
            if isinstance(report.get(k), str):
                report[k] = rules.mask_sensitive_numbers(report[k])
        call.report = report
        call.report_ai = False
        return report
    res = rules.score_call(sc, call.end_reason, call.stage, heard, ticks, next_step, call.hints_used,
                           verdict=verdict, sensitive=call.sensitive, mystery=call.mystery)
    signs_caught = [t for t in ticks if t in heard]
    signs_missed = [s for s in heard if s not in ticks]
    players = [t for t in call.turns if t.speaker == "player"]
    best = next((t for t in players if t.move in ("refused", "verified")), None)
    best_moment = best.text if best else ""
    risky = None
    if sc.get("genuine"):
        risky = next((t for t in players if t.sensitive is False), None)
    elif call.end_reason == "gave_in":
        risky = next((t for t in players if t.move in ("gave_in", "complied", "shared_secret")), None)
    else:
        trap_at = sc["trap"]["at"] if sc.get("trap") else len(sc["stages"]) - 1
        risky = next((t for t in call.turns if t.speaker == "caller" and t.stage == trap_at), None)
    if risky is None:
        risky = next((t for t in reversed(call.turns) if t.speaker == "caller"), None)
    risky_who = sc["caller"]["name"] if risky and risky.speaker == "caller" else content_engine.ui(call.language, "you_short")
    risky_moment = risky.text if risky else ""
    report = {
        "call_id": call.id,
        "scenario_id": call.scenario_id,
        "language": call.language,
        "difficulty": call.difficulty,
        "mystery": call.mystery,
        "end_reason": call.end_reason,
        "score": res["score"],
        "parts": res["parts"],
        "qualified": res["qualified"],
        "scored": True,
        "signs_heard": heard,
        "signs_caught": signs_caught,
        "signs_missed": signs_missed,
        "headline": _headline(call, sc, verdict, heard),
        "best_moment": best_moment,
        "risky_moment": risky_moment,
        "risky_who": risky_who,
        "better_reply": sc.get("better"),
        "tip": sc.get("tip"),
        "turns": [t.to_dict() for t in call.turns],
        "ai": False,
    }
    for k in ("headline", "best_moment", "risky_moment", "better_reply", "tip"):
        if isinstance(report.get(k), str):
            report[k] = rules.mask_sensitive_numbers(report[k])
    call.report = report
    call.report_ai = False
    return report


def apply_sensei(call: Call, fields: Dict[str, Any]) -> Dict[str, Any]:
    if not call.report:
        raise ValueError("No report to enrich")
    for k in ("headline", "best_moment", "risky_moment", "better_reply", "tip"):
        if isinstance(fields.get(k), str) and fields[k].strip():
            call.report[k] = rules.mask_sensitive_numbers(fields[k].strip())
    call.report["ai"] = True
    call.report_ai = True
    return call.report


def list_scenarios(language: str) -> List[Dict[str, Any]]:
    out = []
    for sid in ORDER:
        sc = scenario_for(sid, language)
        out.append({
            "id": sid,
            "level": sc.get("level"),
            "priority": sc.get("priority"),
            "title": sc.get("title"),
            "caller": {"name": sc["caller"].get("name"), "org": sc["caller"].get("org"),
                       "gender": sc["caller"].get("gender")},
            "icon": sc.get("icon"), "color": sc.get("color"), "genuine": bool(sc.get("genuine")),
            "goal": sc.get("goal"),
        })
    return out
