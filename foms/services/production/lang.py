"""생산 화면 영어 보기 — 스위치 · 계정 언어 · 글 바꾸기(설계서 ``docs/specs/2026-12-03-production-english_SPEC.md`` §4-1 · §4-5 · §4-6).

* 스위치 ``FOMS_PRODUCTION_LANG`` — 읽는 곳은 여기 하나(없거나 ``off`` = 꺼짐). 꺼지면 계정 칸이 영어여도 누구든 한글이다.
* 계정 언어 ``users.production_lang`` — ``'en'`` 만 영어. 칸이 비었거나(NULL) ``'ko'`` · 모르는 값이면 한글. 한글은 칸을 비워 둔다
  (두 꼴이 생기지 않게 — 공장 칸 NULL = 1공장과 같은 수).
* :func:`t` — 열쇠는 **한글 글 자체**다. 영어이고 표에 있으면 영어, 아니면 받은 글 그대로(빈칸 · 열쇠 이름이 화면에 뜨는 일이 없다).
  채워 넣는 자리는 이름 붙인 ``{이름}`` — 두 말 다 같은 이름을 채운다. 수에 따라 갈리는 영어는 표 값을 ``(하나, 여럿)`` 두 글로 적고
  자리 ``n`` 으로 고른다(``n == 1`` 이면 하나).
* 한글이면 표를 들여다보지 않는다(받은 글에 자리만 채운다). 표(:mod:`foms.services.production.lang_en`)는 앱이 뜰 때 한 번 모인다.

화면 틀은 이 함수를 템플릿 전역 ``T`` 로 쓰고(``foms/web/production/blueprint.py`` — 그 요청의 언어는 라우트가 묶는다), 화면 스크립트는
:func:`script_words` 가 돌려주는 표를 영어 계정일 때만 ``data-foms-prod-words`` JSON 하나로 받는다. 쿼리 0 — 로그인한 계정 행은
요청마다 이미 읽혀 있다.
"""

from __future__ import annotations

import re
from typing import Any, Optional, Union

from foms.services.feature_flags import env_bool
from foms.services.production.lang_en import SCRIPT, WORDS

SWITCH_ENV = "FOMS_PRODUCTION_LANG"
KO = "ko"
EN = "en"
#: 본인 · 관리자가 고를 수 있는 값(API 는 이 둘만 받는다).
LANGS: tuple[str, ...] = (KO, EN)
#: 이름 붙인 자리 ``{n}`` · ``{md}`` — 영문자 · 숫자 · 밑줄 이름만(한글 글의 다른 중괄호는 건드리지 않는다).
SLOT_RE = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")

Entry = Union[str, tuple[str, str]]


def enabled() -> bool:
    """영어 보기 스위치가 켜졌는지 — 읽는 곳은 여기 하나(환경 변수 ``FOMS_PRODUCTION_LANG``, 없거나 ``off`` = 꺼짐).

    Returns:
        켜졌으면 True.
    """
    return env_bool(SWITCH_ENV, False)


def normalize_lang(value: Any) -> Optional[str]:
    """받은 값 → ``'ko'`` · ``'en'``(앞뒤 빈칸 · 큰 글자 무시). 그 밖은 None(고를 수 없는 값).

    Args:
        value: 폼 · JSON 으로 받은 값.

    Returns:
        ``'ko'`` · ``'en'`` 또는 None.
    """
    text = str(value or "").strip().lower()
    return text if text in LANGS else None


def column_value(lang: str) -> Optional[str]:
    """고른 언어 → 계정 칸에 적을 값 — 영어만 ``'en'``, 한글은 비운다(NULL = 한글).

    Args:
        lang: ``'ko'`` 또는 ``'en'``(:func:`normalize_lang` 뒤).

    Returns:
        ``'en'`` 또는 None.
    """
    return EN if lang == EN else None


def stored_lang(user: Any) -> Optional[str]:
    """계정 칸에 적힌 언어 — ``'en'`` 이면 ``'en'``, 그 밖(비었음 · ``'ko'`` · 모르는 값)은 None(= 한글). 스위치와 무관.

    Args:
        user: 사용자 객체(None 허용) — ``production_lang`` 칸만 읽는다.

    Returns:
        ``'en'`` 또는 None.
    """
    return EN if getattr(user, "production_lang", None) == EN else None


def user_lang(user: Any) -> str:
    """그 계정이 생산 화면을 볼 언어 — 스위치가 켜졌고 계정 칸이 ``'en'`` 일 때만 영어, 그 밖은 한글.

    Args:
        user: 로그인한 사용자(None 허용).

    Returns:
        ``'en'`` 또는 ``'ko'``.
    """
    return EN if enabled() and stored_lang(user) == EN else KO


def _pick(entry: Entry, slots: dict[str, Any]) -> str:
    """표 값 하나 → 글. ``(하나, 여럿)`` 이면 자리 ``n`` 이 1 일 때 하나, 그 밖은 여럿."""
    if isinstance(entry, tuple):
        return entry[0] if slots.get("n") == 1 else entry[1]
    return entry


def fill(text: str, slots: dict[str, Any]) -> str:
    """글의 ``{이름}`` 자리를 채운다. 받은 자리에 없는 이름은 그대로 둔다(빈칸이 되지 않게).

    Args:
        text: 자리를 품은 글.
        slots: 이름 → 값.

    Returns:
        채운 글.
    """
    if not slots:
        return text
    return SLOT_RE.sub(lambda m: str(slots[m.group(1)]) if m.group(1) in slots else m.group(0), text)


def t(text: str, lang: str = KO, **slots: Any) -> str:
    """한글 글 → 그 언어의 글. 영어이고 표에 있으면 영어(수 갈림 포함), 아니면 받은 글 그대로. 자리는 두 말 다 채운다.

    Args:
        text: 한글 글(표 열쇠).
        lang: ``'ko'`` · ``'en'``.
        **slots: 채워 넣을 자리(``n=3`` · ``md='12/3'``).

    Returns:
        화면에 쓸 글.
    """
    if lang == EN:
        entry = WORDS.get(text)
        if entry is not None:
            text = _pick(entry, slots)
    return fill(text, slots)


def inner(text: str, lang: str = KO) -> str:
    """문장 가운데에 들어갈 영어 낱말 — 첫 글자만 작게("Tomorrow" → "tomorrow" · "Install" → "install"). 'D-3' 같은 글과 한글은 그대로.

    Args:
        text: :func:`t` 로 바꾼 낱말.
        lang: ``'ko'`` · ``'en'`` — 한글은 손대지 않는다.

    Returns:
        문장 가운데 꼴.
    """
    if lang != EN or not text[:1].isupper() or text[1:2] in ("-", "") or text[1:2].isupper():
        return text
    return text[:1].lower() + text[1:]


def script_words(lang: str) -> Optional[dict[str, Any]]:
    """화면 스크립트용 영어 표 — 영어일 때만(한글은 None — 화면에 싣지 않는다). 값은 글 또는 ``[하나, 여럿]``.

    Args:
        lang: ``'ko'`` · ``'en'``.

    Returns:
        ``{한글: 영어}`` 또는 None.
    """
    if lang != EN:
        return None
    return {key: list(value) if isinstance(value, tuple) else value for key, value in SCRIPT.items()}


__all__ = ["EN", "KO", "LANGS", "SLOT_RE", "SWITCH_ENV", "column_value", "enabled", "fill", "inner", "normalize_lang",
           "script_words", "stored_lang", "t", "user_lang"]
