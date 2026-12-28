"""손으로 적은 제품명을 제품군 · 시리즈 코드로 바꾼다.

판정하는 차례가 곧 규칙이라 차례를 바꾸면 답이 달라진다. 제품군은 NFC 로 맞추고 빈칸을 지우고
소문자로 바꾼 글에서 치수와 맨 끝 괄호를 뺀 몸통을 보고 정한다. 괄호 안 메모가 제품군을 바꾸지
않게 하려는 것이다. 시리즈 표는 회사마다 달라 회사 설정에서 읽는다.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Any

from foms.core.company import current_company

__all__ = ["FAMILIES", "FAMILY_CODES", "family", "series", "series_codes", "series_list"]

#: 제품군 (코드, 화면 이름). 이 차례가 화면에 보이는 차례다.
FAMILIES: tuple[tuple[str, str], ...] = (
    ("NOMOLD_SWING", "무몰딩 여닫이"),
    ("MOLD_SWING", "몰딩 여닫이"),
    ("SWING", "여닫이 붙박이장(기본)"),
    ("SLIDING", "슬라이딩 붙박이장"),
    ("KITCHEN", "부엌가구"),
    ("REFRIG", "냉장고장"),
    ("REFRIG_REFORM", "냉장고장 리폼"),
    ("TV_WALL", "TV월플렉스"),
    ("HOMECAFE", "홈카페·홈바장"),
    ("SHOE", "신발장·현관장"),
    ("HANGER", "시스템행거"),
    ("STORAGE", "수납장·책장·기타 맞춤장"),
    ("DOOR", "도어·공틀"),
    ("EXTRA", "철거·부대비용"),
    ("PLACEHOLDER", "미입력"),
    ("OTHER", "기타"),
)
FAMILY_CODES: tuple[str, ...] = tuple(code for code, _ in FAMILIES)

#: 어느 시리즈 이름도 없는 기본 제품. 시리즈 목록의 맨 끝에 붙는다.
_SERIES_BASIC = "BASIC"
_SERIES_BASIC_LABEL = "기본"

#: 옷장 낱말. 하나라도 있으면 수납장으로 보지 않는다.
_WARDROBE_WORDS = ("붙박이", "여닫이", "적층장", "침대", "자녀방", "드레스룸", "옷장", "벽박이")
_STORAGE_WORDS = (
    "수납", "파우더", "화장대", "책장", "미드웨이", "시스템", "베란다장", "선반", "팬트리", "펜트리",
    "틈새장", "장식장", "서랍", "상부장", "하부장", "책상", "사선장", "하프장", "복도장", "다용도",
    "유리도어장", "벤치", "체스트",
)
#: 비용 낱말. "붙박이장 철거" 처럼 제품 낱말이 같이 있어도 부대비용이라 제품보다 먼저 본다.
_FEE_WORDS = (
    "철거", "배송", "운반", "양중", "출장", "설치비", "폐기", "추가금", "할인",
    "권역", "운임", "도로비", "공임", "부자재", "이전설치", "이전시공", "해체시공", "재시공", "보양",
)
#: 고유한 낱말로 알아보는 제품군. 위에서부터 본다.
_NAMED_WORDS = (
    ("KITCHEN", ("부엌", "주방", "상하부장", "아일랜드", "싱크")),
    ("SHOE", ("신발장", "현관")),
    ("HOMECAFE", ("홈카페", "홈바")),
    ("TV_WALL", ("tv월", "월플렉스")),
    ("HANGER", ("행거",)),
)
_SLIDING_WORDS = ("슬라이딩", "미닫이", "슬라이드")

_WHITESPACE_RE = re.compile(r"\s+")
#: 치수(숫자+단위). 뒤에 영문자가 이어지면 모델명이라 단위로 보지 않는다.
_SIZE_RE = re.compile(r"\d+(\.\d+)?(cm|mm|m)(?![a-z])")
_TRAILING_PAREN_RE = re.compile(r"\([^()]*\)$")
#: "외", "외 3건" 처럼 품목 대신 적어 둔 글(빈칸을 지운 뒤라 붙어 있다).
_PLACEHOLDER_OTHERS_RE = re.compile(r"외\d*(건)?")
#: "…장" 으로 끝나거나 "장외" · "장3" 처럼 이어지는 이름.
_CABINET_SUFFIX_RE = re.compile(r"장(외|\d|$)")


def series_list() -> tuple[tuple[str, str], ...]:
    """지금 회사의 시리즈 (코드, 화면 이름). 화면에 보이는 차례이며 기본이 맨 끝이다."""
    rules = current_company().series_rules
    named = tuple((code, label) for code, label, _words in rules)
    return named + ((_SERIES_BASIC, _SERIES_BASIC_LABEL),)


def series_codes() -> tuple[str, ...]:
    """지금 회사의 시리즈 코드."""
    return tuple(code for code, _label in series_list())


def __getattr__(name: str) -> tuple[str, ...]:
    """``SERIES_CODES`` 는 모듈을 읽을 때 굳히지 않고 지금 회사의 표에서 만든다."""
    if name == "SERIES_CODES":
        return series_codes()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def _normalized(name: Any) -> str:
    """NFC 로 맞추고 빈칸을 모두 지우고 소문자로 바꾼 제품명."""
    return _WHITESPACE_RE.sub("", unicodedata.normalize("NFC", str(name or ""))).lower()


def _body(full: str) -> str:
    """치수와 맨 끝 괄호를 뺀 몸통."""
    return _TRAILING_PAREN_RE.sub("", _SIZE_RE.sub("", full))


def _has(text: str, words: tuple[str, ...]) -> bool:
    """낱말이 하나라도 들어 있는가."""
    return any(word in text for word in words)


def _is_door(body: str) -> bool:
    """도어 · 공틀인가. "투도어 붙박이장" 처럼 옷장 이름에도 흔해 좁게 본다."""
    if "공틀" in body:
        return True
    if "도어" not in body:
        return False
    return (_has(body, ("교체", "설치", "도어+", "도어2장"))
            or body.endswith("도어") or body.startswith("도어"))


def _blank_or_fee(full: str, body: str) -> str | None:
    """품목이 아닌 자리 채움 글이거나 비용 품목이면 그 코드."""
    if not full or "발주방등록전" in full or _PLACEHOLDER_OTHERS_RE.fullmatch(full):
        return "PLACEHOLDER"
    return "EXTRA" if _has(body, _FEE_WORDS) else None


def _named_family(full: str, body: str) -> str | None:
    """고유한 낱말이 있는 제품군."""
    if "냉장고" in body:
        # 리폼 표시는 대개 맨 끝 괄호에 있어 몸통에는 없다. 그래서 이름 전체에서 찾는다.
        return "REFRIG_REFORM" if "리폼" in full else "REFRIG"
    for code, words in _NAMED_WORDS:
        if _has(body, words):
            return code
    return "DOOR" if _is_door(body) else None


def _wardrobe_family(body: str) -> str | None:
    """수납장 · 슬라이딩 · 몰딩 · 여닫이를 가린다."""
    # "시스템 붙박이장" 은 옷장이다. 옷장 낱말이 없고 '슬라이딩' 으로 끝나지 않을 때만 수납장이다.
    if (not _has(body, _WARDROBE_WORDS) and _has(body, _STORAGE_WORDS)
            and not body.endswith("슬라이딩")):
        return "STORAGE"
    if _has(body, _SLIDING_WORDS):
        return "SLIDING"
    # '무몰딩' 안에 '몰딩' 이 들어 있어 무몰딩을 먼저 본다.
    if "무몰딩" in body:
        return "NOMOLD_SWING"
    if "몰딩" in body:
        return "MOLD_SWING"
    return "SWING" if _has(body, _WARDROBE_WORDS) else None


def _leftover_family(body: str) -> str:
    """앞에서 정해지지 않은 이름."""
    if "추가" in body:
        return "EXTRA"
    models = current_company().sliding_model_names
    if any(re.match(re.escape(model) + r"\d", body) for model in models):
        return "SLIDING"
    return "SWING" if _CABINET_SUFFIX_RE.search(body) else "OTHER"


def family(name: Any) -> str:
    """제품명의 제품군 코드(:data:`FAMILY_CODES` 가운데 하나)."""
    full = _normalized(name)
    body = _body(full)
    return (_blank_or_fee(full, body) or _named_family(full, body)
            or _wardrobe_family(body) or _leftover_family(body))


def series(name: Any) -> str:
    """제품명의 시리즈 코드. 표의 위에서부터 보아 처음 맞는 것을 고른다.

    제품군과 달리 빈칸과 대소문자를 그대로 두고 찾는다. 'LED' 만 대소문자를 가리지 않는다.
    """
    raw = unicodedata.normalize("NFC", str(name or ""))
    upper = raw.upper()
    for code, _label, words in current_company().series_rules:
        if any((word in upper) if word == "LED" else (word in raw) for word in words):
            return code
    return _SERIES_BASIC
