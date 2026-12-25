"""네이버 옵션 글에서 상품 이름과 치수를 읽어 낸다."""

from __future__ import annotations

import re
from typing import Any, Optional

#: 귀속 값으로 허용되는 특수 토큰 — "주문 전체 공통" (특정 본품 소속이 아님).
ASSIGN_COMMON = "COMMON"


def _text(value: Any) -> str:
    return str(value or "").strip()


#: 고객이 고른 **폭**을 담은 옵션 키. 이 키의 값은 상품명보다 우선한다 — 상품명은 라인
#: 이름이라 실제 주문과 다른 길이가 박혀 있다(운영 실사례: `루나 3000 … 240cm` 상품에
#: `사이즈: 330` 주문 = 3,300mm, 상품명을 읽으면 2,400mm 로 900mm 가 모자란다).
SIZE_OPTION_KEYS = ("사이즈", "싸이즈", "규격", "폭", "size")

#: 값이 **제품명**인 옵션 키. 이 키의 값만 메인 제품명으로 다듬는다 — ``사이즈``\ ·
#: ``서랍`` 같은 키의 값(``1800mm 이하``\ ·``1단(소)``)까지 깎으면 칩이 통째로 망가진다.
PRODUCT_NAME_KEYS = frozenset({"제품", "제품명", "상품", "상품명", "품목"})

#: 옵션 키 → 그 값이 들어갈 ERP 칸(칩의 ``target``). 없는 키는 복사 전용(``""``)이다.
#: ``사이즈``\ ·``규격``\ ·``폭`` 은 **W 칸에서는 여전히 뺀다** — 그 값(``150``\ ·``180cm``)은
#: 고객이 고른 모듈 폭이지 ERP 총폭이 아니다(총폭 = 모듈×수량 + 길이추가, 실사례
#: 30cm×12 + 1cm×12 = 3,720mm). ``150`` 을 W 칸에 넣으면 2,220mm 를 잃는다 — W 칸을 채울
#: 자격은 화면이 만드는 총폭 칩뿐이다.
#:
#: 대신 2026-09-08 담당자 지시로 **사이즈 키는 제품명 칸으로** 간다. 사이즈만 있고 ``제품``
#: 키가 없는 상품(실사례 ``사이즈: 150（무몰딩）``)에서는 그 값이 담당자가 제품명 칸에 적는
#: 글자다. 이 값은 :func:`main_product_name` 으로 깎지 않는다 — 깎으면 꼬리 괄호가 날아가
#: ``150`` 만 남는다(``（무몰딩）`` 은 제품 사양이지 부가 설명이 아니다).
#: ``제품`` 키가 함께 있으면 그 칩이 **먼저** 나오므로 일괄 입력은 제품 키 값을 쓴다.
#: 오타·영문 변형을 함께 담는 것은 :data:`SIZE_OPTION_KEYS` 와 같은 급의 값싼 보험이다.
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
    text = _text(value)
    trimmed = _PRODUCT_SPEC_TAIL_RE.sub("", text).strip()
    while True:
        stripped = _TRAILING_PAREN_RE.sub("", trimmed).strip()
        if stripped == trimmed:
            break
        trimmed = stripped
    return trimmed or text


def resolve_copy_target(key: str) -> str:
    """옵션 키 → 그 값이 들어갈 ERP 칸. 수식어가 붙은 키도 알아본다 (2026-09-16).

    결함(운영 #5321 · 하반 침대붙박이장): 옵션 원문이
    ``"제품: 하반 침대 붙박이장 30cm / 붙박이장 색상: 클린 화이트"`` 인데 키가 ``색상`` 이
    아니라 **``붙박이장 색상``** 이라 :data:`COPY_TARGET_BY_KEY` 정확 일치가 빗나갔다.
    칩에 칸이 안 붙으니 ``전부 넣기`` 가 색상을 건너뛰었다 — 사람이 보기엔 아무 말 없이
    한 칸만 안 들어간다. 로라 계열은 ``컬러:`` 나 ``색상:`` 단독이라 멀쩡했다.

    해석 순서:

    1. 키 전체 정확 일치(종전 동작 — 기존 매핑이 이긴다).
    2. 괄호 설명을 떼고 다시 정확 일치(``색상（도어）`` → ``색상``).
    3. 공백으로 끊어 **마지막 낱말**로 일치(``붙박이장 색상`` → ``색상``).
       수식어는 앞에 붙고 축은 뒤에 온다 — 한국어 옵션 키의 규칙이다.

    마지막 낱말만 보는 이유: ``색상표`` 같은 다른 낱말이 ``색상`` 으로 잘못 잡히지 않는다
    (부분 문자열 포함으로 찾으면 그게 잡힌다).

    Args:
        key: 옵션 한 조각의 키(콜론 앞).

    Returns:
        ``product_name``·``color``·``handle`` 중 하나, 못 찾으면 빈 문자열(복사 전용).
    """
    text = _text(key).lower()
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
    # 짝이 안 맞아 **키 여럿이 통째로 남은** 조각(``색상 ／ 사이즈``)에는 꼬리 규칙을 쓰지
    # 않는다. 그 조각은 어느 값이 어느 키의 것인지 모르는 상태라, 마지막 낱말을 믿으면
    # 엉뚱한 칸에 값을 넣는다(:func:`_pair_chips` 의 짝 수 불일치 갈래 — 그 계약은
    # ``test_full_width_pair_that_does_not_line_up_stays_one_chip`` 이 잠근다).
    if _PAIR_SEPARATOR in bare:
        return ""
    tail = bare.split()[-1] if bare.split() else ""
    return COPY_TARGET_BY_KEY.get(tail, "")


def _pair_chips(key_part: str, value_part: str) -> list[dict[str, str]]:
    """옵션 한 그룹(``키: 값``)을 칩 목록으로 만든다.

    왜 전각으로 또 자르나: 네이버는 그룹을 반각 ``/`` 로, 그룹 안의 짝을 전각 ``／`` 로 낸다
    (운영 실사례 ``사이즈 ／ 색상: 180cm ／ 클린 화이트``). 키 조각 수와 값 조각 수가 **같을
    때만** 자리로 짝지어 칩을 따로 낸다 — 수가 다르면 어느 값이 어느 키의 것인지 알 수 없으니
    오늘처럼 값 전체를 칩 하나로 둔다(:func:`size_option_mm` 이 이미 쓰는 규칙).
    ``_PAIR_SEPARATOR`` 는 아래에 정의된다 — 호출 시점에 읽으므로 정의 순서는 상관없다.

    Args:
        key_part: 콜론 앞(키) 부분.
        value_part: 콜론 뒤(값) 부분.

    Returns:
        ``[{"value", "target"}, ...]`` — 빈 값은 뺀다.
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
    """옵션 원문을 복사 칩 목록으로 쪼갠다 — 값과 **들어갈 칸**을 함께 낸다.

    ``"제품: 로라 무몰딩 여닫이 30cm / 컬러: 클린 화이트"`` →
    ``[{"value": "로라 무몰딩 여닫이", "target": "product_name"},
    {"value": "클린 화이트", "target": "color"}]``.
    콜론이 없는 조각은 통째로 칩 하나가 되고 ``target`` 은 빈 값이다(복사 전용).
    ``제품`` 처럼 값이 제품명인 키는 :func:`main_product_name` 으로 메인 제품명만 남긴다.

    ``target`` 은 :data:`COPY_TARGET_BY_KEY` 가 정한 낱말(``product_name`` · ``color`` ·
    ``handle`` · 빈 값)까지다. 서버는 DOM 을 모른다 — 어느 항목·어느 행에 넣을지, 덮어쓸지는
    화면이 정한다. ``spec_width`` 는 여기서 나오지 않는다(총폭 칩은 화면이 만든다).

    Args:
        option_text: 네이버 ``productOption`` 원문.

    Returns:
        ``[{"value", "target"}, ...]`` — 빈 값은 제외한다.
    """
    chips: list[dict[str, str]] = []
    for segment in _text(option_text).split("/"):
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
    """칩 **값만** 필요한 옛 호출자를 위한 얇은 껍데기.

    파서는 :func:`option_copy_chips` 한 벌뿐이다 — 두 벌로 만들면 값이 갈린다.
    파싱에 실패해도 원문이 화면에 남으므로 칩은 편의 기능일 뿐이다. 다만 2026-09-08
    담당자 요구로 제품명·색상·손잡이·총폭 4칸은 사람이 칩을 눌러 그 칸에 넣는다(그 밖의
    돈 칸은 여전히 복사만) — 어느 칸인지는 :func:`option_copy_chips` 의 ``target`` 이 말한다.

    Args:
        option_text: 네이버 ``productOption`` 원문.

    Returns:
        복사 칩 값 목록(빈 값 제외).
    """
    return [chip["value"] for chip in option_copy_chips(option_text)]


#: 원문에서 길이를 읽는다. ``30cm``·``2400mm``·``2.4m`` 를 모두 mm 로 환산한다.
_LENGTH_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(mm|cm|m)\b", re.I)
_LENGTH_UNIT_MM = {"mm": 1.0, "cm": 10.0, "m": 1000.0}

#: 길이추가(1cm 단위) 옵션 판별 힌트. 이 옵션만 총폭에 더한다 —
#: 수납구성(TYPE A 등)·거울도어 같은 구성 옵션은 폭과 무관하다.
_LENGTH_ADDON_HINTS = ("길이추가", "길이 추가")

#: 단위 없는 사이즈 값을 cm 로 볼 상한(값 자체 기준). 라홈 사이즈 옵션은 cm 로 적는다(운영 실데이터
#: `150`·`180`·`330`). 네 자리 이상은 mm 표기로 본다 — cm 로 읽으면 30m 가 나온다.
_UNITLESS_CM_MAX = 1000

#: 한 옵션 그룹 안에서 키와 값을 짝짓는 구분자(**전각** 슬래시). 네이버는 그룹은 반각 `/`,
#: 그룹 안의 짝은 전각 `／` 로 낸다 — 실사례 `사이즈 ／ 색상: 180cm ／ 클린 화이트`. 반각으로만
#: 자르면 키가 '색상' 으로 읽혀 사이즈를 못 찾는다(운영 총폭 1,500mm 오출력).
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
    match = _LENGTH_RE.search(_text(text))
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
    """옵션 원문의 **사이즈 키** 값에서 폭(mm)을 읽는다(없으면 None).

    왜 상품명보다 먼저 보나: 상품명은 판매 라인 이름이라 고객이 고른 폭과 무관한 길이가
    박혀 있다(`라홈 루나 3000 … 슬라이딩 240cm` 상품에 `사이즈: 330` 주문). 상품명을
    읽으면 총폭이 2,400mm 로 나오지만 실제 주문은 3,300mm 다.

    원문 모양은 두 가지다. 하나는 키마다 그룹이 나뉜 `사이즈: 180（몰딩） / 색상: 화이트`,
    다른 하나는 키와 값을 **자리로** 짝지은 `사이즈 ／ 색상: 180cm ／ 클린 화이트`
    (그룹은 반각 `/`, 짝은 전각 `／`). 둘 다 같은 자리 규칙으로 읽는다 — 짝이 모자라면
    그 값은 쓰지 않는다(엉뚱한 값을 폭으로 읽느니 상품명 폴백이 낫다).

    Args:
        option_text: 네이버 ``productOption`` 원문.

    Returns:
        mm 정수. 사이즈 키가 없거나 값에서 수를 못 읽으면 None.
    """
    for segment in _text(option_text).split("/"):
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
