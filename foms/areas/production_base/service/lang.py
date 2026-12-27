"""생산 화면을 영어로 볼지 정하고, 화면 글을 영어 표로 바꾼다."""

from __future__ import annotations

import html as html_lib
import math
import re
from typing import Any, Optional, Union

from markupsafe import Markup, escape

from foms.areas.production_base.service.lang_en import SCRIPT, WORDS
from foms.core.memo import TimedMemo
from foms.services.feature_flags import env_bool

SWITCH_ENV = "FOMS_PRODUCTION_LANG"
KO = "ko"
EN = "en"

#: 본인이나 관리자가 고를 수 있는 언어.
LANGS: tuple[str, ...] = (KO, EN)

#: 값을 채워 넣는 자리 ``{n}`` · ``{md}``. 영문자 · 숫자 · 밑줄 이름만 자리로 보아, 글 속 다른 중괄호는 건드리지 않는다.
SLOT_RE = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")
Entry = Union[str, tuple[str, str]]


def enabled() -> bool:
    """영어 보기 스위치(환경 변수 ``FOMS_PRODUCTION_LANG``)가 켜졌는지. 없거나 ``off`` 면 꺼짐이다."""
    return env_bool(SWITCH_ENV, False)


def normalize_lang(value: Any) -> Optional[str]:
    """받은 값을 ``'ko'`` · ``'en'`` 으로. 앞뒤 빈칸과 대소문자는 무시하고, 고를 수 없는 값은 None."""
    text = str(value or "").strip().lower()
    return text if text in LANGS else None


def column_value(lang: str) -> Optional[str]:
    """계정 칸에 적을 값. 영어만 ``'en'`` 으로 적고 한글은 비운다."""
    return EN if lang == EN else None


def stored_lang(user: Any) -> Optional[str]:
    """계정 칸에 적힌 언어. ``'en'`` 이 아니면 None(한글)이다. 스위치는 보지 않는다."""
    return EN if getattr(user, "production_lang", None) == EN else None


def user_lang(user: Any) -> str:
    """그 계정이 생산 화면을 볼 언어. 스위치가 켜졌고 계정 칸이 ``'en'`` 일 때만 영어다."""
    return EN if enabled() and stored_lang(user) == EN else KO


#: 이 요청의 생산 화면 언어를 넣어 두는 flask ``g`` 칸. 넣지 않은 요청과 요청 밖에서는 한글이다.
BOUND_G = "foms_prod_lang"


def bind_lang(box: Any, lang: str) -> str:
    """flask ``g`` 에 이 요청의 생산 화면 언어를 넣고 그대로 돌려준다."""
    setattr(box, BOUND_G, lang)
    return lang


def bound_lang(box: Any) -> str:
    """flask ``g`` 에 넣어 둔 언어. 없으면 ``'ko'``."""
    return getattr(box, BOUND_G, KO)


def _pick(entry: Entry, slots: dict[str, Any]) -> str:
    """표의 값에서 쓸 글을 고른다. ``(하나, 여럿)`` 이면 ``n`` 이 1 일 때만 앞의 글이다."""
    if isinstance(entry, tuple):
        return entry[0] if slots.get("n") == 1 else entry[1]
    return entry


def fill(text: str, slots: dict[str, Any]) -> str:
    """글의 ``{이름}`` 자리를 채운다. 값을 받지 못한 자리는 빈칸이 되지 않게 그대로 둔다."""
    if not slots:
        return text
    return SLOT_RE.sub(lambda m: str(slots[m.group(1)]) if m.group(1) in slots else m.group(0), text)


def t(text: str, lang: str = KO, **slots: Any) -> str:
    """한글 글을 ``lang`` 의 글로 바꾸고 자리를 채운다. 영어 표에 없으면 받은 글 그대로다."""
    if lang == EN:
        entry = WORDS.get(text)
        if entry is not None:
            text = _pick(entry, slots)
    return fill(text, slots)


def inner(text: str, lang: str = KO) -> str:
    """문장 가운데에 넣을 영어 낱말로 — 첫 글자만 소문자로 바꾼다("Tomorrow" → "tomorrow"). 'D-3' 같은 글과 한글은 그대로 둔다."""
    if lang != EN or not text[:1].isupper() or text[1:2] in ("-", "") or text[1:2].isupper():
        return text
    return text[:1].lower() + text[1:]


def script_words(lang: str) -> Optional[dict[str, Any]]:
    """화면 스크립트에 싣는 ``{한글: 영어}`` 표. 한글 화면이면 None.

    스크립트가 그린 글도 서버와 같은 표로 바꿔야 하므로 파이썬 쪽 표(WORDS)까지 합쳐 싣는다.
    """
    if lang != EN:
        return None
    return {key: list(value) if isinstance(value, tuple) else value for key, value in {**WORDS, **SCRIPT}.items()}


# 화면 글을 조각째 바꾸는 부분. 템플릿은 한글로 그리고, 그린 HTML 의 글 조각(태그 사이 글과 읽기 글 칸)을 표에서 찾아 영어로 바꾼다.
# 똑같은 글이 표에 있으면 그것을 쓰고, 자리 {…} 가 든 열쇠는 자리마다 정한 꼴(SLOT_PATTERNS)로 맞춰 본다.
# 스크립트가 그린 글은 같은 규칙의 foms-production-lang.js(FomsProdLang.tree)가 바꾼다.
HANGUL_RE = re.compile(r"[가-힣]")
_PART = "(?:재단|엣지|조립|검수)"

#: 공정 이름 줄의 한 칸. 스크립트가 이미 영어인 카드에서 읽어 이은 이름(줄인 이름 포함)도 받는다.
_ITEM = rf"(?:{_PART}|Cutting|Edging|Assembly|Inspection|Cut|Edge|Asm|Insp)(?:\([^()]*\))?(?: \d+장)?"

#: 자리 이름 → 맞춰 볼 꼴. 여기 없는 자리는 아무 글이나 받는다. ``parts`` 는 공정 이름 줄("엣지 1장 · 검수 2장"),
#: ``day`` 는 날 글이고 이미 영어로 바뀐 것도 받는다.
SLOT_PATTERNS: dict[str, str] = {"part": "재단|엣지|조립|검수", "n": r"\d+", "x": r"\d+", "md": r"\d{1,2}/\d{1,2}",
                                 "wd": "[월화수목금토일]", "f": "[12]", "parts": rf"{_ITEM}(?: · {_ITEM})*",
                                 "day": r"(?:\S+ )?\d{1,2}/\d{1,2} \([^()]+\)", "since": r"\S+부터", "nums": r"\d+(?: · \d+)*",
                                 "hm": r"\d{1,2}:\d{2}"}

#: 받은 값도 표로 바꾸는 자리(공정 이름 · 요일 · 상태 낱말).
WORD_SLOTS = ("part", "wd", "word", "state", "rel", "k")

#: 사람이 적은 글이 드는 자리. 이름이 '취소'나 '기본'이어도 번역하지 않는다.
#: 이름 뒤의 "외 n"과 이름 대신 넣은 글(:data:`PLACEHOLDER_NAMES`)만 바꾼다. 여기 없는 자리는 우리가 쓴 글이라 표에서 찾는다.
HUMAN_SLOTS = ("name", "who", "names", "item", "reason", "at", "no")

#: 이름을 모를 때 이름 자리에 넣는 글.
PLACEHOLDER_NAMES = ("다른 사람", "그 사람", "기록 없음")

#: 도면 카드의 좁은 줄에만 쓰는 열쇠의 머리글. 이 머리글이 붙은 열쇠를 먼저 찾아 줄인 낱말(재단 = Cut)을 쓴다.
#: 카드 밖에서는 보통 열쇠(Cutting)를 쓴다. 템플릿 거르개는 ``tr_card`` 다.
CARD_SCOPE = "카드 줄: "

#: 왼쪽 날짜 띠의 도면 수에만 쓰는 열쇠의 머리글. 칸이 좁아 숫자가 잘리지 않도록 'Dwg 11/14' 로 줄인다.
STRIP_SCOPE = "띠 칸: "

#: 위쪽 화면 탭에만 쓰는 열쇠의 머리글. 탭이 늘어도 한 줄에 들어가게 줄인 낱말을 쓴다.
TAB_SCOPE = "탭 줄: "

#: 사람이 적은 글에 다는 표지. 우리 번역과 브라우저 자동 번역이 그 요소 안을 건너뛴다. 영어 화면에만 단다.
RAW_ATTR = ' translate="no"'
_TAG_RE = re.compile(r"(<[^<>]*>)")
_TAG_NAME_RE = re.compile(r"</?([A-Za-z][\w-]*)")
_RAW_OPEN_RE = re.compile(r'^<[A-Za-z][\w-]*\b[^>]*\stranslate="no"')
_VOID_TAGS = frozenset("area base br col embed hr img input link meta source track wbr".split())

_ATTR_RE = re.compile(r'\b(aria-label|title|placeholder|data-tip|data-pp-why|data-pp-block-text|data-pp-block-why|data-pp-pre|data-pp-pre-why|'
                      r'data-pp-hand|data-pp-hand-why)="([^"]*[가-힣][^"]*)"')

#: 이름 줄 뒤의 "외 2" · "외 2명". 영어에서는 "+2" 로 바꾼다.
_NAME_TAIL_RE = re.compile(r" 외[ \xa0](\d+)명?$")
_BRACKET_RE = re.compile(r"\[([^\[\]]+)\]")
_PART_ITEM_RE = re.compile(rf"({_PART})(?:\(([^()]*)\))?(?: (\d+)장)?")
_SENTENCE_RE = re.compile(r"(?<=[.?!])\s+")

#: 아무 글이나 받는 자리. 문장 끝을 넘지 않게 해서, 두 문장을 열쇠 하나가 통째로 삼키지 않는다.
_FREE = r"(?:(?![.?!]\s).)+?"
#: 이미 찾은 글. 표는 앱이 뜰 때 정해지므로 시간으로는 버리지 않고, 수가 넘칠 때 오래된 것부터 버린다.
_FOUND = TimedMemo(math.inf, 20000)


def _pattern_of(key: str) -> re.Pattern[str]:
    """자리가 든 열쇠를 글 전체에 맞춰 볼 정규식으로. 같은 자리가 두 번 나오면 두 번째는 같은 글이어야 한다."""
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
    """글 조각에 맞춰 볼 만한 열쇠인지. 고정된 한글이나 꼴이 정해진 자리가 있어야 한다.

    '{rel} {word}' 처럼 아무 글이나 받는 자리뿐인 열쇠는 어떤 조각에도 맞아 버리므로 뺀다.
    """
    return bool(HANGUL_RE.search(SLOT_RE.sub("", key))) or any(name in SLOT_PATTERNS for name in SLOT_RE.findall(key))


def _rank(key: str) -> tuple[int, int]:
    """맞춰 볼 차례. 고정된 글이 긴 열쇠, 그다음 꼴이 정해진 자리가 많은 열쇠를 먼저 본다('{name} 완료'보다 '{part} 완료')."""
    return -len(SLOT_RE.sub("", key)), sum(1 for name in SLOT_RE.findall(key) if name not in SLOT_PATTERNS)


def _build_patterns() -> tuple[tuple[re.Pattern[str], str, str], ...]:
    """자리가 든 열쇠들의 (정규식, 열쇠, 먼저 볼 고정 글)을 :func:`_rank` 차례로."""
    keys = sorted((k for k in {**WORDS, **SCRIPT} if SLOT_RE.search(k) and _anchored(k)), key=_rank)
    return tuple((_pattern_of(k), k, max(SLOT_RE.split(k)[::2], key=len)) for k in keys)


_PATTERNS = _build_patterns()


def _part_item(item: str) -> str:
    """공정 이름 줄의 한 칸을 영어로("엣지 1장" → "Edging 1")."""
    m = _PART_ITEM_RE.fullmatch(item)
    if m is None:
        return item
    head = t(m.group(1), EN) + (f" ({_find(m.group(2), False) or m.group(2)})" if m.group(2) else "")
    return f"{head} {m.group(3)}" if m.group(3) else head


def _slot_value(name: str, value: str) -> Any:
    """자리에 맞은 값을 영어 글에 넣을 값으로 바꾼다. ``n`` 은 단수 · 복수를 가리도록 수로 바꾼다.

    사람이 적은 글 자리(:data:`HUMAN_SLOTS`)는 뒤에 붙인 "외 n"과 이름 대신 넣은 글만 바꾼다.
    """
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
    """글 조각을 영어로. 똑같은 열쇠 → 자리가 든 열쇠 → (``split`` 이면) 문장과 ' · ' 로 나눈 조각 차례로 찾고, 없으면 None.

    나눠 찾을 때 표에 없는 조각은 사람 이름이나 품목일 수 있어 그대로 둔다.
    """
    table = {**SCRIPT, **WORDS}
    if core in table:
        return _pick(table[core], {})
    for pattern, key, needle in _PATTERNS:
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
    """:func:`_find` 의 결과를 기억해 둔다. ``scope`` 가 있으면 그 머리글이 붙은 열쇠를 먼저 찾고, 없으면 보통 열쇠로 찾는다."""
    key = scope + core
    return _FOUND.get_or_compute(key, lambda: (_find_scoped(core, scope) if scope else None) or _find(core))


def _find_scoped(core: str, scope: str) -> Optional[str]:
    """좁은 칸 전용 열쇠에서만 찾는다. 없으면 None."""
    table, key = {**SCRIPT, **WORDS}, scope + core
    if key in table:
        return _pick(table[key], {})
    for pattern, pkey, _needle in _PATTERNS:
        m = pattern.fullmatch(key) if pkey.startswith(scope) else None
        if m is not None:
            return t(pkey, EN, **{name: _slot_value(name, value) for name, value in m.groupdict().items()})
    return None


def tr_text(text: str, lang: str = KO, scope: str = "") -> str:
    """화면 글 조각 하나를 영어로. 앞뒤 빈칸은 그대로 두고, 표에 없으면 받은 글을 돌려준다.

    ``scope`` 는 좁은 칸 전용 열쇠의 머리글(예: :data:`CARD_SCOPE`)이다.
    """
    if lang != EN:
        return text
    if not HANGUL_RE.search(text):  # 템플릿이 이미 영어로 그린 낱말은 좁은 칸 전용 열쇠만 본다('Loading' → 'Load')
        entry = {**SCRIPT, **WORDS}.get(scope + text.strip()) if scope and text.strip() else None
        return text.replace(text.strip(), _pick(entry, {})) if entry is not None else text
    core = text.strip()
    found = _lookup(core.replace(" ", " "), scope)
    if found is None:
        return text
    head, tail = text[:len(text) - len(text.lstrip())], text[len(text.rstrip()):]
    return f"{head}{found}{tail}"


def tr_html(html: str, lang: str = KO, scope: str = "") -> str:
    """그린 HTML 의 태그 사이 글과 읽기 글 칸(aria-label · title · placeholder 등)을 영어로 바꾼다. 한글이면 그대로 돌려준다.

    ``translate="no"`` 가 달린 요소 안은 건너뛴다. 사람이 적은 이름이나 메모가 표의 낱말과 같아도 바뀌지 않게 한다.
    ``scope`` 는 태그 사이 글에만 쓴다.
    """
    if lang != EN:
        return html

    def attr(m: re.Match[str]) -> str:
        raw = html_lib.unescape(m.group(2))
        done = tr_text(raw, EN)
        return f'{m.group(1)}="{str(escape(done)) if done != raw else m.group(2)}"'

    out: list[str] = []
    keep, depth = "", 0  # 표지가 달린 요소 이름과, 그 안에 겹친 같은 이름 요소의 깊이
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
    """사람이 적은 글의 요소에 다는 속성. 영어면 `` translate="no"``, 한글이거나 ``on`` 이 거짓이면 빈 글.

    템플릿에서는 ``<b{{ no_tr() }}>{{ c.customer_name }}</b>`` 처럼 쓴다.
    """
    return Markup(RAW_ATTR) if lang == EN and on else Markup("")


def raw_text(value: Any, lang: str = KO) -> Markup:
    """사람이 적은 글을 번역하지 않는 ``<span>`` 으로 감싼다. 우리 글과 한 요소에 섞여 속성을 달 수 없는 자리에 쓴다.

    한글이면 이스케이프한 값 그대로다. 영어면 이름 뒤의 "외 n"만 "+n" 으로 바꾼다.
    """
    if lang != EN or value is None or value == "":
        return escape(value)
    return Markup(f"<span{RAW_ATTR}>") + escape(_NAME_TAIL_RE.sub(r" +\1", str(value))) + Markup("</span>")
