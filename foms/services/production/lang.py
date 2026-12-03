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

import html as html_lib
import re
from typing import Any, Optional, Union

from flask import g, has_request_context
from markupsafe import Markup, escape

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


#: 이 요청에 묶은 생산 화면 언어를 두는 요청 칸(flask ``g``) — 화면 라우트(``bind_production_lang``) · PC 도면 목록 API 가 묶고,
#: 틀 전역 ``T`` · ``no_tr`` 들이 읽는다. 묶지 않은 요청 · 요청 밖은 한글.
BOUND_G = "foms_prod_lang"


def bind_lang(lang: str) -> str:
    """이 요청의 생산 화면 언어를 묶고 그대로 돌려준다(:data:`BOUND_G`)."""
    setattr(g, BOUND_G, lang)
    return lang


def bound_lang() -> str:
    """묶인 언어 — 묶지 않은 요청 · 요청 밖은 ``'ko'``."""
    return g.get(BOUND_G, KO) if has_request_context() else KO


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

    스크립트가 그린 카드 · 창 · 안내 글도 같은 표로 바꾸도록(``FomsProdLang.tree`` — 글 조각 통째 바꾸기) 틀 · 파이썬 표(WORDS)까지 합쳐 싣는다.

    Args:
        lang: ``'ko'`` · ``'en'``.

    Returns:
        ``{한글: 영어}`` 또는 None.
    """
    if lang != EN:
        return None
    return {key: list(value) if isinstance(value, tuple) else value for key, value in {**WORDS, **SCRIPT}.items()}


# ── 화면 글 조각 통째 바꾸기(도면 판 · 작업 중 · 내 공정 · 창 — 설계서 §4-2 의 T 를 조각 단위로) ─────────────────────────
# 도면 판 틀(home_parts · overlays · crew · mine)은 기존 시험 27곳이 한글 원문을 글자째 단언해, 글마다 T() 로 감싸면 같은 꼴을 두 번 적어야 했다.
# 그래서 그 틀은 원문을 그대로 두고 그린 HTML 의 글 조각(태그 사이 글 · 읽기 글 칸)을 표로 통째 바꾼다(영어일 때만 — 한글은 받은 HTML 그대로).
# 열쇠는 같은 표(WORDS · SCRIPT) — 꼭 같은 글이면 그대로, 자리 {…} 가 든 열쇠는 자리 종류마다 받는 글(:data:`SLOT_PATTERNS`)로 맞춰 본다.
# 스크립트가 그린 조각은 같은 규칙의 JS(foms-production-stylus-tap.js FomsProdLang.tree)가 바꾼다.
HANGUL_RE = re.compile(r"[가-힣]")
_PART = "(?:재단|엣지|조립|검수)"
#: 공정 이름 줄 한 칸 — 한글 이름, 또는 스크립트가 영어 카드에서 읽어 이은 영어 이름(카드 줄은 줄인 이름 — 답 262)
_ITEM = rf"(?:{_PART}|Cutting|Edging|Assembly|Inspection|Cut|Edge|Asm|Insp)(?:\([^()]*\))?(?: \d+장)?"
#: 자리 이름 → 받는 글. 여기 없는 자리(name · who · at …)는 아무 글. ``parts`` = 공정 이름 줄("엣지 · 조립" · "엣지(박엣지 작업 중) · 조립(담당 미정)" ·
#: "엣지 1장 · 검수 2장"), ``day`` = 날 글("내일 12/4 (금)" · 이미 바뀐 "Tomorrow 12/4 (Fri)" — 스크립트가 카드 글을 읽어 이어 붙인다).
SLOT_PATTERNS: dict[str, str] = {"part": "재단|엣지|조립|검수", "n": r"\d+", "x": r"\d+", "md": r"\d{1,2}/\d{1,2}",
                                 "wd": "[월화수목금토일]", "f": "[12]", "parts": rf"{_ITEM}(?: · {_ITEM})*",
                                 "day": r"(?:\S+ )?\d{1,2}/\d{1,2} \([^()]+\)", "since": r"\S+부터", "nums": r"\d+(?: · \d+)*",
                                 "hm": r"\d{1,2}:\d{2}"}
#: 받은 값도 표로 바꾸는 자리(공정 이름 · 요일 · 상태 낱말).
WORD_SLOTS = ("part", "wd", "word", "state", "rel", "k")
#: 사람이 적은 글이 드는 자리(이름 · 품목 · 사유 · 시각) — 값을 표로 바꾸지 않는다(이름이 '취소' · '기본'이어도 그대로, 설계서 §2-2).
#: 이름 줄 꼬리 "외 n" 과 우리가 이름 대신 넣는 글(:data:`PLACEHOLDER_NAMES`)만 바꾼다. 여기 없는 아무 글 자리(what · why · tab · list …)는
#: 우리 글이라 조각째 찾아 바꾼다.
HUMAN_SLOTS = ("name", "who", "names", "item", "reason", "at", "no")
#: 이름을 모를 때 이름 자리에 넣는 우리 글(parts-modal · part_mark_rules · PC 공정 칸 마우스 글 "재단 완료 · 기록 없음").
PLACEHOLDER_NAMES = ("다른 사람", "그 사람", "기록 없음")
#: 도면 카드 좁은 줄(시공일 줄 · 작은 공정 줄) 전용 열쇠 머리 — 이 머리를 붙인 열쇠가 먼저 맞는다(사장님 답 262 "나 · 공정 이름만 줄임":
#: 재단 = Cut · 내일 = Tom. · 시공일 바뀜 = Changed). 카드 밖 글 · 읽기 글 칸은 보통 열쇠(Cutting · Tomorrow) 그대로. 틀 거르개 ``tr_card``.
CARD_SCOPE = "카드 줄: "
#: 왼쪽 날짜 띠 칸(PC · 폰 — 도면 수 글) 전용 열쇠 머리(사장님 답 264 "숫자는 보이게": 'Drawings 11/14' 가 칸에서 잘려 'Dwg 11/14').
#: 장 머리 · 찾기 묶음 머리는 보통 열쇠(Drawings) 그대로. 서버가 그 칸 글만 이 머리 열쇠로 짓는다(drawing_arrival.arrival_line).
STRIP_SCOPE = "띠 칸: "
#: 위 줄 화면 탭 전용 열쇠 머리(사장님 답 265 "관리자 위 줄 한 줄로" — 불량 탭이 켜져 탭이 늘 때만 'Working' · 'Steps'). 탭 밖 글은 보통 열쇠.
TAB_SCOPE = "탭 줄: "
#: 사람이 적은 글 칸 표지(표준 속성 — 글 조각 바꾸기 · 브라우저 자동 번역이 그 요소 안을 건너뛴다). 영어 화면에만 단다.
RAW_ATTR = ' translate="no"'
_TAG_RE = re.compile(r"(<[^<>]*>)")
_TAG_NAME_RE = re.compile(r"</?([A-Za-z][\w-]*)")
_RAW_OPEN_RE = re.compile(r'^<[A-Za-z][\w-]*\b[^>]*\stranslate="no"')
_VOID_TAGS = frozenset("area base br col embed hr img input link meta source track wbr".split())
_ATTR_RE = re.compile(r'\b(aria-label|title|placeholder|data-tip|data-pp-why|data-pp-block-text|data-pp-block-why|data-pp-pre|data-pp-pre-why|'
                      r'data-pp-hand|data-pp-hand-why)="([^"]*[가-힣][^"]*)"')
#: 이름 줄 꼬리 "외 2" · "외 2명"(mark_crew.name_line · name_sentence — 우리가 정한 글) → "+2". 이름은 그대로.
_NAME_TAIL_RE = re.compile(r" 외[ \xa0](\d+)명?$")
_BRACKET_RE = re.compile(r"\[([^\[\]]+)\]")
_PART_ITEM_RE = re.compile(rf"({_PART})(?:\(([^()]*)\))?(?: (\d+)장)?")
_SENTENCE_RE = re.compile(r"(?<=[.?!])\s+")
#: 아무 글 자리 — 문장 끝('. ' · '? ' · '! ')을 넘지 않는다(두 문장 글을 '도면 {names}' 같은 열쇠 하나가 통째 삼키지 않게).
_FREE = r"(?:(?![.?!]\s).)+?"
_PATTERNS: list[tuple[re.Pattern[str], str, str]] = []
_CACHE: dict[str, Optional[str]] = {}


def _pattern_of(key: str) -> re.Pattern[str]:
    """자리 든 열쇠 → 통째 맞춤 정규식(같은 자리 이름이 두 번이면 두 번째는 같은 글)."""
    out, seen, pos = [], set(), 0
    for m in SLOT_RE.finditer(key):
        out.append(re.escape(key[pos:m.start()]))
        name = m.group(1)
        out.append(f"(?P={name})" if name in seen else f"(?P<{name}>{SLOT_PATTERNS.get(name, _FREE)})")
        seen.add(name)
        pos = m.end()
    out.append(re.escape(key[pos:]))
    return re.compile("".join(out))


def _anchored(key: str) -> bool:
    """조각 맞춤에 쓸 열쇠인가 — 고정 글에 한글이 있거나 받는 글이 정해진 자리(공정 · 수 · 날 · 요일)가 있어야 한다. '{rel} {word}' 처럼 아무 글
    자리만 있는 열쇠(문장 조립용)는 아무 조각에나 맞아 빼다."""
    return bool(HANGUL_RE.search(SLOT_RE.sub("", key))) or any(name in SLOT_PATTERNS for name in SLOT_RE.findall(key))


def _rank(key: str) -> tuple[int, int]:
    """맞춰 볼 차례 — 고정 글이 긴 것 먼저, 같으면 받는 글이 정해진 자리가 많은 것 먼저('{part} 완료'가 '{name} 완료'보다)."""
    return -len(SLOT_RE.sub("", key)), sum(1 for name in SLOT_RE.findall(key) if name not in SLOT_PATTERNS)


def _patterns() -> list[tuple[re.Pattern[str], str, str]]:
    """자리 든 열쇠의 (정규식, 열쇠, 먼저 볼 고정 글) — :func:`_rank` 차례. 처음 부를 때 한 번 만든다."""
    if not _PATTERNS:
        keys = sorted((k for k in {**WORDS, **SCRIPT} if SLOT_RE.search(k) and _anchored(k)), key=_rank)
        _PATTERNS.extend((_pattern_of(k), k, max(SLOT_RE.split(k)[::2], key=len)) for k in keys)
    return _PATTERNS


def _part_item(item: str) -> str:
    """공정 이름 줄 한 칸 — "엣지(박엣지 작업 중)" → "Edging (박엣지 · In progress)" · "엣지 1장" → "Edging 1"."""
    m = _PART_ITEM_RE.fullmatch(item)
    if m is None:
        return item
    head = t(m.group(1), EN) + (f" ({_find(m.group(2), False) or m.group(2)})" if m.group(2) else "")
    return f"{head} {m.group(3)}" if m.group(3) else head


def _slot_value(name: str, value: str) -> Any:
    """맞춘 자리 값 → 영어 글에 넣을 값. 수(n)는 수로(수 갈림), 공정 이름 줄은 칸마다, 사람 글 자리(:data:`HUMAN_SLOTS`)는 이름 줄 꼬리 ·
    대신 넣은 글만, 그 밖(우리 글 자리)은 [단추 이름]과 조각째 바꾼다."""
    if name == "n" and value.isdigit():
        return int(value)
    if name == "parts":
        return " · ".join(_part_item(item) for item in value.split(" · "))
    if name == "day":
        return _find(value, False) or value
    value = _NAME_TAIL_RE.sub(r" +\1", value)
    if name in HUMAN_SLOTS:
        return t(value, EN) if value in PLACEHOLDER_NAMES else value
    value = _BRACKET_RE.sub(lambda m: f"[{_find(m.group(1), False) or m.group(1)}]", value)
    return _find(value) or value


def _find(core: str, split: bool = True) -> Optional[str]:
    """한 조각(앞뒤 빈칸 뺀 글) → 영어. 꼭 같은 열쇠 → 자리 꼴 → (split 이면) 문장마다 · ' · ' 조각마다. 못 찾으면 None.

    문장 · 조각으로 나눠 바꿀 때 표에 없는 조각(사람 이름 · 품목)은 그대로 둔다 — 스크립트가 이어 붙인 알림("엣지 완료했어요 · 내 공정에 담았어요")과
    서버 거절 글(두 문장)을 열쇠 하나씩으로 옮긴다.
    """
    table = {**SCRIPT, **WORDS}
    if core in table:
        return _pick(table[core], {})
    for pattern, key, needle in _patterns():
        if needle not in core:
            continue
        m = pattern.fullmatch(core)
        if m is not None:
            return t(key, EN, **{name: _slot_value(name, value) for name, value in m.groupdict().items()})
    if not split:
        return None
    for parts, glue in ((_SENTENCE_RE.split(core), " "), (core.split(" · "), " · ")):
        if len(parts) > 1:
            done = [_find(part, glue == " ") for part in parts]
            if any(d is not None for d in done):
                return glue.join(d if d is not None else p for d, p in zip(done, parts))
    return None


def _lookup(core: str, scope: str = "") -> Optional[str]:
    """:func:`_find` + 기억(같은 조각은 한 번만 — 카드마다 같은 글이 되풀이된다). 표는 앱이 뜰 때 정해져 기억을 비울 일이 없다.
    ``scope``(예 :data:`CARD_SCOPE`)가 있으면 그 머리를 붙인 열쇠(꼭 같은 · 자리 꼴)를 먼저 보고, 없으면 보통 열쇠."""
    key = scope + core
    if key not in _CACHE:
        if len(_CACHE) > 20000:
            _CACHE.clear()
        _CACHE[key] = (_find_scoped(core, scope) if scope else None) or _find(core)
    return _CACHE[key]


def _find_scoped(core: str, scope: str) -> Optional[str]:
    """좁은 칸 전용 열쇠만(머리 ``scope`` 가 붙은 열쇠 — 꼭 같은 열쇠 → 자리 꼴). 없으면 None(보통 열쇠로 넘긴다)."""
    table, key = {**SCRIPT, **WORDS}, scope + core
    if key in table:
        return _pick(table[key], {})
    for pattern, pkey, _needle in _patterns():
        m = pattern.fullmatch(key) if pkey.startswith(scope) else None
        if m is not None:
            return t(pkey, EN, **{name: _slot_value(name, value) for name, value in m.groupdict().items()})
    return None


def tr_text(text: str, lang: str = KO, scope: str = "") -> str:
    """화면 글 조각 하나 → 영어(앞뒤 빈칸 · 안 꺾이는 빈칸 그대로). 한글 · 한글이 없는 조각 · 표에 없는 조각은 받은 글 그대로.

    Args:
        text: 글 조각(태그 사이 글 · 읽기 글 칸 값).
        lang: ``'ko'`` · ``'en'``.
        scope: 좁은 칸 전용 열쇠 머리(:data:`CARD_SCOPE` — 도면 카드 시공일 줄 · 공정 줄). 없으면 보통 열쇠만.

    Returns:
        바꾼 글.
    """
    if lang != EN:
        return text
    if not HANGUL_RE.search(text):  # 틀이 T() 로 이미 영어로 그린 낱말 — 좁은 칸 전용 꼭 같은 열쇠만('카드 줄: Loading' → 'Load')
        entry = {**SCRIPT, **WORDS}.get(scope + text.strip()) if scope and text.strip() else None
        return text.replace(text.strip(), _pick(entry, {})) if entry is not None else text
    core = text.strip()
    found = _lookup(core.replace(" ", " "), scope)
    if found is None:
        return text
    head, tail = text[:len(text) - len(text.lstrip())], text[len(text.rstrip()):]
    return f"{head}{found}{tail}"


def tr_html(html: str, lang: str = KO, scope: str = "") -> str:
    """그린 HTML 의 글 조각 · 읽기 글 칸(aria-label · title · placeholder · 막힌 까닭 data-pp-why 들)을 표로 통째 바꾼다(영어만).

    ``translate="no"`` 표지(:func:`raw_attr` · :func:`raw_text`)가 달린 요소는 그 안 글 · 칸을 모두 건너뛴다 — 사람이 적은 글(이름 · 품목 ·
    색 · 메모 · 사유)이 표 낱말과 글자가 같아도('취소' · '기본') 그대로다. 글 안의 ``&nbsp;`` 는 빈칸으로 보고 맞춘다. 한글은 받은 HTML 그대로.

    Args:
        html: 그린 HTML.
        lang: ``'ko'`` · ``'en'``.
        scope: 좁은 칸 전용 열쇠 머리(:data:`CARD_SCOPE`) — 태그 사이 글에만(읽기 글 칸은 줄이지 않은 보통 글).

    Returns:
        바꾼 HTML(Markup 이면 Markup).
    """
    if lang != EN:
        return html

    def attr(m: re.Match[str]) -> str:
        raw = html_lib.unescape(m.group(2))
        done = tr_text(raw, EN)
        return f'{m.group(1)}="{str(escape(done)) if done != raw else m.group(2)}"'

    out: list[str] = []
    keep, depth = "", 0  # 표지 단 요소 이름 · 그 안 같은 이름 요소 깊이
    for i, part in enumerate(_TAG_RE.split(str(html))):
        if i % 2 == 0:  # 태그 사이 글
            if not keep and (HANGUL_RE.search(part) or (scope and part.strip())):
                raw = html_lib.unescape(part)
                done = tr_text(raw, EN, scope)
                part = str(escape(done)) if done != raw else part
            out.append(part)
            continue
        m = _TAG_NAME_RE.match(part)
        name = m.group(1).lower() if m else ""
        opens = bool(name) and name not in _VOID_TAGS and not part.startswith("</") and not part.endswith("/>")
        if keep:
            depth += (1 if opens else -1 if part.startswith("</") else 0) if name == keep else 0
            keep = keep if depth else ""
        elif opens and _RAW_OPEN_RE.match(part):
            keep, depth = name, 1
        else:
            part = _ATTR_RE.sub(attr, part)
        out.append(part)
    done_html = "".join(out)
    return Markup(done_html) if isinstance(html, Markup) else done_html


def raw_attr(lang: str = KO, on: Any = True) -> Markup:
    """사람이 적은 글 칸 표지 속성 — 영어면 `` translate="no"``, 한글(또는 on 이 거짓)이면 빈 글(한글 마크업 그대로).

    틀 전역 ``no_tr()`` · ``no_tr(c.item_label)`` 로 쓴다(``<b{{ no_tr() }}>{{ c.customer_name }}</b>``).
    """
    return Markup(RAW_ATTR) if lang == EN and on else Markup("")


def raw_text(value: Any, lang: str = KO) -> Markup:
    """사람이 적은 글 하나를 표지 단 ``<span>`` 으로 — 우리 글과 한 요소에 섞여 속성을 달 수 없는 자리(틀 거르개 ``{{ p.name | no_tr }}``).

    한글이면 이스케이프한 값 그대로(``{{ value }}`` 와 같은 글). 영어면 이름 줄 꼬리 "외 n"(우리가 붙인 글)만 "+n".
    """
    if lang != EN or value is None or value == "":
        return escape(value)
    return Markup(f"<span{RAW_ATTR}>") + escape(_NAME_TAIL_RE.sub(r" +\1", str(value))) + Markup("</span>")


__all__ = ["CARD_SCOPE", "EN", "HANGUL_RE", "HUMAN_SLOTS", "KO", "LANGS", "PLACEHOLDER_NAMES", "RAW_ATTR", "SLOT_PATTERNS", "SLOT_RE", "SWITCH_ENV",
           "WORD_SLOTS", "column_value", "enabled", "fill", "inner", "normalize_lang", "raw_attr", "raw_text", "script_words", "stored_lang", "t",
           "tr_html", "tr_text", "user_lang"]
