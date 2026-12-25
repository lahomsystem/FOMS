"""네이버 옵션 글에서 상품 이름과 치수를 읽어 낸다."""

from __future__ import annotations

import re
from typing import Any, Optional

#: 추가 상품이 어느 본품에도 딸리지 않고 주문 전체에 함께 쓰인다는 표시.
ASSIGN_COMMON = "COMMON"


def clean_text(value: Any) -> str:
    return str(value or "").strip()


#: 고객이 고른 폭이 적힌 옵션 키. 상품명보다 이 값을 먼저 쓴다. 상품명에는 실제로 주문한 폭과 다른
#: 길이가 적혀 있기도 하다(상품명은 ``240cm`` 인데 옵션은 ``사이즈: 330`` 인 주문이 있다).
SIZE_OPTION_KEYS = ("사이즈", "싸이즈", "규격", "폭", "size")

#: 값이 제품명인 옵션 키. 이 키의 값만 제품명으로 다듬는다. ``사이즈`` 나 ``서랍`` 의 값
#: (``1800mm 이하`` · ``1단(소)``)까지 다듬으면 필요한 글자가 잘려 나간다.
PRODUCT_NAME_KEYS = frozenset({"제품", "제품명", "상품", "상품명", "품목"})

#: 옵션 키마다 그 값을 넣을 주문 칸. 여기에 없는 키의 값은 복사만 할 수 있다.
#:
#: 사이즈 값은 W 칸이 아니라 제품명 칸에 넣는다. 고객이 고른 모듈 하나의 폭이라 주문의 총폭
#: (모듈 폭 × 수량 + 길이추가)과 다르기 때문이다. W 칸에는 화면이 계산한 총폭만 넣는다.
#: 사이즈 값은 :func:`main_product_name` 으로 다듬지 않는다. ``150（무몰딩）`` 의 괄호는 제품 사양이라
#: 지우면 안 된다. ``제품`` 키가 함께 있으면 그 값이 먼저 나오므로 한꺼번에 넣을 때는 제품 값을 쓴다.
COPY_TARGET_BY_KEY: dict[str, str] = {
    **{key: "product_name" for key in PRODUCT_NAME_KEYS},
    **{key: "product_name" for key in SIZE_OPTION_KEYS},
    "컬러": "color", "색상": "color", "색깔": "color", "color": "color",
    "손잡이": "handle", "핸들": "handle", "handle": "handle",
}

#: 제품명 뒤에 붙는 규격 토큰(``30cm``\ ·``2400mm``\ ·``2.4m``)부터 끝까지 — 여기서부터는
#: 제품명이 아니라 규격·부가 설명이다.
_PRODUCT_SPEC_TAIL_RE = re.compile(r"\s*\d+(?:\.\d+)?\s*(?:mm|cm|m)\b.*$", re.I)

#: 꼬리 괄호 설명(``（풀오토댐퍼 포함）``\ ·``(푸쉬)``) — 전각·반각 모두.
_TRAILING_PAREN_RE = re.compile(r"\s*[（(][^（()）]*[)）]\s*$")


def main_product_name(value: str) -> str:
    """옵션 ``제품`` 값에서 메인 제품명만 남긴다.

    ``"보테가 슬라이딩 30cm （풀오토댐퍼 포함）"`` → ``"보테가 슬라이딩"``,
    ``"로라 무몰딩 여닫이 30cm"`` → ``"로라 무몰딩 여닫이"``. 규격 토큰부터 뒤를 자르고,
    남은 꼬리 괄호 설명도 지운다. 다 깎여 빈 값이 되면 원문을 그대로 돌려준다 —
    칩이 사라지느니 원문이 낫다.

    Args:
        value: 옵션 한 조각의 값(키를 뗀 뒤).

    Returns:
        메인 제품명(다듬지 못하면 원문).
    """
    text = clean_text(value)
    trimmed = _PRODUCT_SPEC_TAIL_RE.sub("", text).strip()
    while True:
        stripped = _TRAILING_PAREN_RE.sub("", trimmed).strip()
        if stripped == trimmed:
            break
        trimmed = stripped
    return trimmed or text


def resolve_copy_target(key: str) -> str:
    """옵션 키를 보고 그 값을 넣을 주문 칸을 고른다. 앞에 꾸미는 말이 붙은 키도 알아본다.

    찾는 차례:

    1. 키 전체가 똑같은 것.
    2. 끝의 괄호 설명을 떼고 똑같은 것(``색상（도어）`` → ``색상``).
    3. 띄어쓰기로 나눈 마지막 낱말이 똑같은 것(``붙박이장 색상`` → ``색상``).

    글자가 들어 있기만 해도 맞다고 보지 않는다. 그러면 ``색상표`` 까지 ``색상`` 으로 잡힌다.

    Args:
        key: 옵션 한 조각에서 콜론 앞의 글.

    Returns:
        ``product_name`` · ``color`` · ``handle`` 가운데 하나. 못 찾으면 빈 문자열이고, 그 값은 복사만 한다.
    """
    text = clean_text(key).lower()
    if not text:
        return ""
    direct = COPY_TARGET_BY_KEY.get(text)
    if direct:
        return direct
    bare = _TRAILING_PAREN_RE.sub("", text).strip()
    if bare != text:
        direct = COPY_TARGET_BY_KEY.get(bare)
        if direct:
            return direct
    # 키 여럿이 한 조각에 남아 있으면(``색상 ／ 사이즈``) 어느 값이 어느 키의 것인지 알 수 없다.
    # 이때 마지막 낱말을 믿으면 엉뚱한 칸에 값을 넣게 되므로 칸을 정하지 않는다.
    if _PAIR_SEPARATOR in bare:
        return ""
    tail = bare.split()[-1] if bare.split() else ""
    return COPY_TARGET_BY_KEY.get(tail, "")


def _pair_chips(key_part: str, value_part: str) -> list[dict[str, str]]:
    """옵션 한 묶음(``키: 값``)을 복사할 값 목록으로 만든다.

    네이버는 묶음을 반각 ``/`` 로 나누고, 한 묶음 안의 키와 값은 전각 ``／`` 로 나눈다
    (``사이즈 ／ 색상: 180cm ／ 클린 화이트``). 키와 값의 개수가 같을 때만 차례대로 짝을 짓는다.
    개수가 다르면 어느 값이 어느 키의 것인지 알 수 없으므로 값 전체를 하나로 둔다.

    Args:
        key_part: 콜론 앞의 글.
        value_part: 콜론 뒤의 글.

    Returns:
        ``[{"value", "target"}, ...]``. 빈 값은 뺀다.
    """
    keys = [key.strip() for key in key_part.split(_PAIR_SEPARATOR)]
    values = [value.strip() for value in value_part.split(_PAIR_SEPARATOR)]
    if len(keys) != len(values):
        keys, values = [key_part.strip()], [value_part.strip()]
    chips: list[dict[str, str]] = []
    for key, value in zip(keys, values):
        if key in PRODUCT_NAME_KEYS:
            value = main_product_name(value)
        if value:
            chips.append({
                "value": value,
                "target": resolve_copy_target(key),
            })
    return chips


def option_copy_chips(option_text: str) -> list[dict[str, str]]:
    """옵션 글을 복사할 값과 그 값을 넣을 칸으로 나눈다.

    ``"제품: 로라 무몰딩 여닫이 30cm / 컬러: 클린 화이트"`` 는
    ``[{"value": "로라 무몰딩 여닫이", "target": "product_name"},
    {"value": "클린 화이트", "target": "color"}]`` 가 된다.
    콜론이 없는 조각은 통째로 값 하나가 되고 ``target`` 은 비어 있다.

    몇 번째 상품에 넣을지, 이미 적힌 값을 덮어쓸지는 화면이 정한다. 총폭은 화면이 따로 만들므로
    ``spec_width`` 는 여기서 나오지 않는다.

    Args:
        option_text: 네이버 ``productOption`` 에 적힌 글.

    Returns:
        ``[{"value", "target"}, ...]``. 빈 값은 뺀다.
    """
    chips: list[dict[str, str]] = []
    for segment in clean_text(option_text).split("/"):
        segment = segment.strip()
        if not segment:
            continue
        if ":" in segment:
            key_part, value_part = segment.split(":", 1)
            chips.extend(_pair_chips(key_part, value_part))
        else:
            chips.append({"value": segment, "target": ""})
    return chips


def split_option_copies(option_text: str) -> list[str]:
    """옵션 글에서 복사할 값만 뽑는다.

    Args:
        option_text: 네이버 ``productOption`` 에 적힌 글.

    Returns:
        :func:`option_copy_chips` 가 나눈 값 목록. 빈 값은 뺀다.
    """
    return [chip["value"] for chip in option_copy_chips(option_text)]


#: 원문에서 길이를 읽는다. ``30cm``·``2400mm``·``2.4m`` 를 모두 mm 로 환산한다.
_LENGTH_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(mm|cm|m)\b", re.I)
_LENGTH_UNIT_MM = {"mm": 1.0, "cm": 10.0, "m": 1000.0}

#: 길이추가(1cm 단위) 옵션 판별 힌트. 이 옵션만 총폭에 더한다 —
#: 수납구성(TYPE A 등)·거울도어 같은 구성 옵션은 폭과 무관하다.
LENGTH_ADDON_HINTS = ("길이추가", "길이 추가")

#: 단위 없이 적힌 사이즈가 이보다 작으면 cm, 이 값부터는 mm 로 읽는다.
_UNITLESS_CM_MAX = 1000

#: 옵션 한 묶음 안에서 키끼리, 값끼리 나누는 전각 빗금. 묶음끼리는 반각 ``/`` 로 나뉜다.
#: 전각 빗금으로 나누지 않으면 ``사이즈 ／ 색상`` 에서 사이즈를 찾지 못한다.
_PAIR_SEPARATOR = "／"

#: 사이즈 값 맨 앞의 단위 없는 수. 뒤에 한글이 붙은 값(`1단(소)`)은 길이가 아니므로 뺀다.
_SIZE_NUMBER_RE = re.compile(r"^(\d+(?:\.\d+)?)(?![\d.가-힣])")


def parse_length_mm(text: str) -> Optional[int]:
    """원문에서 첫 길이를 mm 정수로 뽑는다(없으면 None).

    Args:
        text: 상품명·옵션 원문.

    Returns:
        mm 값. ``240cm`` → 2400, ``1cm`` → 10, ``2400mm`` → 2400.
    """
    match = _LENGTH_RE.search(clean_text(text))
    if not match:
        return None
    value, unit = match.group(1), match.group(2).lower()
    return int(round(float(value) * _LENGTH_UNIT_MM[unit]))


def _size_value_mm(value: str) -> Optional[int]:
    """사이즈 값 하나를 mm 로 읽는다(못 읽으면 None).

    단위가 적혀 있으면 그대로(`1800mm 이하` → 1800), 없으면 cm 로 본다(`330` → 3,300).
    단 네 자리 이상 단위 없는 값은 mm 표기로 본다 — cm 로 읽으면 30m 가 나온다.

    Args:
        value: 사이즈 키의 값 부분.

    Returns:
        mm 정수 또는 None.
    """
    value = value.strip()
    explicit = parse_length_mm(value)
    if explicit:
        return explicit
    match = _SIZE_NUMBER_RE.match(value)
    if not match:
        return None
    number = float(match.group(1))
    if number <= 0:
        return None
    return int(round(number * (10.0 if number < _UNITLESS_CM_MAX else 1.0)))


def size_option_mm(option_text: str) -> Optional[int]:
    """옵션 글의 사이즈 값에서 폭을 mm 로 읽는다.

    ``사이즈: 180（몰딩） / 색상: 화이트`` 처럼 묶음이 나뉜 글과 ``사이즈 ／ 색상: 180cm ／ 클린 화이트``
    처럼 차례로 짝지은 글을 모두 읽는다. 짝이 되는 값이 없으면 그 키는 건너뛴다.

    Args:
        option_text: 네이버 ``productOption`` 에 적힌 글.

    Returns:
        mm 정수. 사이즈 키가 없거나 값에서 수를 읽지 못하면 None.
    """
    for segment in clean_text(option_text).split("/"):
        if ":" not in segment:
            continue
        key_part, value_part = segment.split(":", 1)
        keys = [key.strip().lower() for key in key_part.split(_PAIR_SEPARATOR)]
        values = [value.strip() for value in value_part.split(_PAIR_SEPARATOR)]
        for index, key in enumerate(keys):
            if key not in SIZE_OPTION_KEYS or index >= len(values):
                continue
            millimetres = _size_value_mm(values[index])
            if millimetres:
                return millimetres
    return None
