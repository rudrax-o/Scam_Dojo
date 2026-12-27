"""Per-language content files (content/{lang}.json). No silent English fallback."""
from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any, Dict

ROOT = Path(__file__).resolve().parent
CONTENT_DIR = Path(__import__("os").environ.get("SCAM_DOJO_CONTENT", str(ROOT.parent / "content")))
LANGUAGES = ["hi-IN", "bn-IN", "ta-IN", "te-IN", "gu-IN", "kn-IN", "ml-IN", "mr-IN", "pa-IN", "od-IN", "en-IN"]
_cache: Dict[str, Dict[str, Any]] = {}


def load(lang: str) -> Dict[str, Any]:
    if lang not in LANGUAGES:
        raise KeyError(f"Unsupported language: {lang}")
    if lang not in _cache:
        p = CONTENT_DIR / f"{lang}.json"
        if not p.exists():
            raise FileNotFoundError(f"Missing content file for {lang}: {p}")
        data = json.loads(p.read_text(encoding="utf-8"))
        if data.get("lang") != lang:
            raise ValueError(f"Content file {p} says lang={data.get('lang')!r}, expected {lang!r}")
        _cache[lang] = data
    return _cache[lang]


def ui(lang: str, key: str) -> str:
    data = load(lang)
    if key not in data.get("ui", {}):
        raise KeyError(f"Missing translation: {lang} ui.{key}")
    v = data["ui"][key]
    if not isinstance(v, str) or not v.strip():
        raise KeyError(f"Empty translation: {lang} ui.{key}")
    return v


def sign(lang: str, code: str, field: str) -> str:
    data = load(lang)
    try:
        v = data["signs"][code][field]
    except KeyError:
        raise KeyError(f"Missing translation: {lang} signs.{code}.{field}") from None
    if not isinstance(v, str) or not v.strip():
        raise KeyError(f"Empty translation: {lang} signs.{code}.{field}")
    return v


def scenario_text(lang: str, sid: str) -> Dict[str, Any]:
    data = load(lang)
    try:
        return data["scenarios"][sid]
    except KeyError:
        raise KeyError(f"Missing translation: {lang} scenarios.{sid}") from None


def validate(lang: str) -> list[str]:
    """Return a list of missing/empty translation paths for a language."""
    problems: list[str] = []
    try:
        data = load(lang)
    except Exception as exc:  # noqa: BLE001
        return [str(exc)]
    for k, v in (data.get("ui") or {}).items():
        if not isinstance(v, str) or not v.strip():
            problems.append(f"ui.{k}")
    for code, fields in (data.get("signs") or {}).items():
        for f in ("name", "short", "what", "safe", "ex"):
            if not isinstance(fields.get(f), str) or not fields.get(f, "").strip():
                problems.append(f"signs.{code}.{f}")
    for sid, sc in (data.get("scenarios") or {}).items():
        for f in ("title", "goal", "better", "tip", "fallback"):
            if not isinstance(sc.get(f), str) or not sc.get(f, "").strip():
                problems.append(f"scenarios.{sid}.{f}")
        for i, st in enumerate(sc.get("stages") or []):
            for f in ("goal", "line", "hint"):
                if not isinstance(st.get(f), str) or not st.get(f, "").strip():
                    problems.append(f"scenarios.{sid}.stages[{i}].{f}")
        if sc.get("trap"):
            for f in ("title", "quote", "give", "giveLine", "refuseLine"):
                if not isinstance(sc["trap"].get(f), str) or not sc["trap"].get(f, "").strip():
                    problems.append(f"scenarios.{sid}.trap.{f}")
    return problems
