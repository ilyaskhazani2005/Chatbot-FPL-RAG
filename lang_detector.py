"""Détection rapide de la langue (FR / AR / EN) pour le chatbot FPL."""
from __future__ import annotations

import logging
import re
from typing import TypedDict

from lingua import Language, LanguageDetectorBuilder

log = logging.getLogger("fpl.lang")


class LangInfo(TypedDict):
    code: str
    name: str


LANG_INFO: dict[Language, LangInfo] = {
    Language.FRENCH: {"code": "FR", "name": "Français"},
    Language.ARABIC: {"code": "AR", "name": "العربية"},
    Language.ENGLISH: {"code": "EN", "name": "English"},
}
DEFAULT_LANG: LangInfo = LANG_INFO[Language.FRENCH]

ARABIC_RE = re.compile(r"[؀-ۿݐ-ݿࢠ-ࣿ]")
LATIN_RE = re.compile(r"[A-Za-zÀ-ÿ]")

_detector = (
    LanguageDetectorBuilder.from_languages(*LANG_INFO.keys())
    .with_preloaded_language_models()
    .build()
)


def _copy(info: LangInfo) -> LangInfo:
    return {"code": info["code"], "name": info["name"]}


def detect_language(text: str) -> LangInfo:
    """Retourne ``{"code": "FR"|"AR"|"EN", "name": "..."}``. Ne lève jamais d'exception."""
    cleaned = (text or "").strip()
    if not cleaned:
        return _copy(DEFAULT_LANG)

    arabic_chars = len(ARABIC_RE.findall(cleaned))
    if arabic_chars:
        latin_chars = len(LATIN_RE.findall(cleaned))
        if arabic_chars >= latin_chars:
            return _copy(LANG_INFO[Language.ARABIC])

    try:
        detected = _detector.detect_language_of(cleaned)
    except Exception as exc:  # noqa: BLE001 - la détection ne doit jamais casser une requête
        log.warning("Détection de langue impossible : %s", exc)
        detected = None

    if detected is not None and detected in LANG_INFO:
        return _copy(LANG_INFO[detected])
    return _copy(DEFAULT_LANG)


detect_language("bonjour")
