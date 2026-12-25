"""네이버 원본 도크 데이터 (T14-B — 주문 편집 화면 우측 패널).

주문 편집기에서 규격을 입력하는 사람이 네이버 원문을 다른 화면으로 오가며 보지 않도록,
그 주문의 수집 원본을 편집 셸 옆에 나란히 보여준다. **폼 불가침 계약**: 이 모듈은 표시용
데이터만 만들고 주문(items·spec_rows)은 절대 건드리지 않는다 — 서버는 DOM 을 모른다.

값 전달(2026-09-08 담당자 요구로 결정 변경): 제품명·색상·손잡이·총폭 **4칸에 한해** 사람이
칩을 눌러 그 칸에 넣는다. 서버가 하는 일은 칩마다 ``target`` 낱말을 다는 데까지고, 어느
항목·어느 행에 넣을지와 덮어쓸지는 전부 화면이 정한다. 그 밖(예약금·금액·발송기한 같은
돈 칸)은 **여전히 복사만** 한다 — 돈은 사람이 넣는다.

본품/추가옵션 판정은 네이버 원본의 ``productClass`` 가 정본이다(실측 2026-08-14):
``조합형옵션상품`` = 본품, ``추가구성상품`` = 추가옵션. **귀속(어느 본품의 옵션인가)은
수집 순서**로 본다 — 네이버 응답은 본품 다음에 그 본품의 옵션들이 온다(2026-08-18 확정).
추정은 표시까지, 확정은 사람이 한다(귀속 드롭다운).

DB 만 읽는다 — 네이버 HTTP 는 여기서 절대 내지 않는다(WORKER 단일 출구 계약).
"""

from __future__ import annotations

import logging
import re
from typing import Any, Optional

from foms.areas.naver_dock.service import dock as new_dock
from foms.core.area import uses_new
from foms.services.integrations.naver_commerce.attribution import (
    SPEC_AXES,
    attribute_addons,
    axis_values,
)
from foms.services.integrations.naver_commerce.coupon_view import build_coupon_view
from foms.services.integrations.naver_commerce.constants import (
    ADDON_PRODUCT_CLASS,
    CHANNEL,
)

logger = logging.getLogger(__name__)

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


def _row_axes(row: dict[str, Any]) -> dict[str, str]:
    """행의 사양 축 값 — 판정은 :func:`attribution.axis_values` 가 한다(옵션 원문 우선)."""
    return axis_values(row.get("product_name") or "", row.get("option_text") or "")


def _width_unit_mm(row: dict[str, Any], *, is_main: bool) -> Optional[int]:
    """이 행이 총폭에 내놓는 **1개당 길이**(mm). 낼 것이 없으면 None (W1).

    본품은 상품명·옵션 어디에 적혀 있든 길이를 읽는다. 추가옵션은 **길이추가(1cm) 계열만**
    폭을 늘린다 — 수납구성(TYPE A)·거울도어 같은 구성 옵션에 든 숫자를 더하면 총폭이 틀린다.

    Args:
        row: 도크 행(``product_name``·``option_text`` 만 읽는다).
        is_main: 이 행이 본품인가.

    Returns:
        mm 정수. 길이추가가 아니거나 길이를 못 읽으면 None.
    """
    blob = f"{_text(row.get('product_name'))} {_text(row.get('option_text'))}"
    if not is_main and not any(hint in blob for hint in _LENGTH_ADDON_HINTS):
        return None
    if is_main:
        size_mm = size_option_mm(row.get("option_text") or "")
        if size_mm:
            return size_mm
    return parse_length_mm(blob)


def _row_width_facts(row: dict[str, Any], *, is_main: bool) -> dict[str, Any]:
    """행 하나가 총폭 계산에 내놓는 조각 — **화면이 이 값으로 합계를 다시 만든다** (W1).

    왜 조각으로 싣나: 서버가 페이지 로드 시점에 계산해 보낸 ``width_hints`` 는 사람이 귀속
    드롭다운을 옮긴 순간 낡는다(금액 합계와 같은 결함이었다 — D2 에서 화면 계산으로 옮겼다).
    길이 **해석**(``parse_length_mm``·축 판정)은 여기 서버에 그대로 두고, 화면은 이 조각들로
    합·문자열 조립만 다시 한다. 파서가 두 벌이 되지 않는다.

    Args:
        row: 도크 행.
        is_main: 이 행이 본품인가(``role != "addon"``).

    Returns:
        ``{"width_unit_mm", "width_label", "width_axes"}``.
    """
    name = _text(row.get("product_name"))
    return {
        "width_unit_mm": _width_unit_mm(row, is_main=is_main),
        "width_label": name[:24] or ("본품" if is_main else "길이추가"),
        "width_axes": _row_axes(row),
    }


def build_width_hint(main: dict[str, Any], addons: list[dict[str, Any]]) -> Optional[dict[str, Any]]:
    """본품 + 길이추가 옵션으로 **총폭 후보**를 계산한다 (T14-I).

    CS 는 지금 이 계산을 손으로 한다: 30cm 모듈 12개 + 1cm 추가 12개 = 3,600 + 120 = 3,720.
    2026-09-08 담당자 요구로 이 총폭은 화면의 확인창을 거쳐 W 칸에 **들어간다** — 계산 정본은
    여전히 여기다. 서버는 ``spec_width`` target 을 내보내지 않는다(총폭 칩은 화면이 만든다).

    화면(``erp-naver-dock.js`` ``computeWidthHint``)이 **같은 등식을 지금 화면의 그룹으로**
    다시 센다. 이 함수는 그 계산의 정본이자 로드 시점 폴백(payload ``width_hints``)이고,
    조각은 :func:`_row_width_facts` 하나에서 나온다 — 두 경로가 갈리지 않게 하는 자리다.

    Args:
        main: 본품 행.
        addons: 그 본품에 귀속된 추가옵션 행 목록.

    Returns:
        ``{"total_mm", "formula", "parts", "mismatch"}``. 길이를 못 읽으면 None.
    """
    main_facts = _row_width_facts(main, is_main=True)
    module_mm = main_facts["width_unit_mm"]
    if not module_mm:
        return None
    main_qty = main["quantity"] or 1
    parts = [{"label": main_facts["width_label"], "unit_mm": module_mm, "quantity": main_qty}]
    total = module_mm * main_qty
    mismatch: list[str] = []
    main_axes = main_facts["width_axes"]
    for addon in addons:
        facts = _row_width_facts(addon, is_main=False)
        unit_mm = facts["width_unit_mm"]
        if not unit_mm:
            continue
        quantity = addon["quantity"] or 1
        parts.append({"label": facts["width_label"],
                      "unit_mm": unit_mm, "quantity": quantity})
        total += unit_mm * quantity
        for axis, main_value in main_axes.items():
            addon_value = facts["width_axes"].get(axis)
            if addon_value and addon_value != main_value:
                mismatch.append(f"{axis}: 본품 {main_value} · 추가 {addon_value}")
    formula = " + ".join(f"{part['unit_mm']:,}mm × {part['quantity']}" for part in parts)
    return {"total_mm": total, "formula": formula, "parts": parts,
            "mismatch": list(dict.fromkeys(mismatch))}


def _row_source(link: Any) -> dict[str, Any]:
    """링크의 원본에서 도크 표시에 필요한 필드만 뽑는다(실패 시 빈 값)."""
    from foms.services.integrations.naver_commerce.mapping import (
        NaverMappingError,
        build_payment_info,
        claim_kind,
        extract_claim,
        extract_shipping_memo,
        is_money_back_claim,
        unwrap_detail,
    )

    empty = {"product_name": "", "option_text": "", "quantity": None,
             "amount": None, "product_class": "", "seller_product_code": "",
             "recipient_name": "", "orderer_name": "", "shipping_memo": "",
             "claim_label": "", "claim_money_back": False,
             "claim_phase": "", "claim_kind": "",
             "recipient_tel2": "", "paid_at": "", "pay_means": "",
             "discount": 0,
             # 못 읽은 원본은 "쿠폰 0장"이 아니라 **모름**이다(coupon_known False).
             "coupon_count": 0, "coupon_discount": 0, "coupon_seller_burden": 0,
             "coupon_known": False, "coupons": []}
    snapshot = link.raw_snapshot
    if not isinstance(snapshot, dict) or not snapshot:
        return empty
    try:
        order, product_order, shipping = unwrap_detail(snapshot)
        shipping_memo = extract_shipping_memo(snapshot)
        claim = extract_claim(snapshot)
        payment = build_payment_info(snapshot)
    except (NaverMappingError, ValueError, TypeError, AttributeError, KeyError) as exc:
        # 원본 파손은 행 하나의 문제 — 도크 전체를 죽이지 않는다(원문 없이 행만 남긴다).
        logger.warning("[NAVER] 도크 행 원본 파싱 실패(link %s): %s", link.id, exc)
        return empty
    product_order = product_order or {}
    quantity = product_order.get("quantity")
    amount = product_order.get("totalPaymentAmount")
    return {
        "product_name": _text(product_order.get("productName")),
        "option_text": _text(product_order.get("productOption")),
        "quantity": int(quantity) if isinstance(quantity, int) else None,
        "amount": int(amount) if isinstance(amount, int) else None,
        "product_class": _text(product_order.get("productClass")),
        "seller_product_code": _text(product_order.get("sellerProductCode")),
        # 주문 머리말용 — 수취인이 주문 대표 이름이고, 주문자는 다를 때만 보조로 띄운다
        # (실측 42건 중 9건이 대리주문). 배송메모는 상품주문마다 따로 달린다.
        "recipient_name": _text((shipping or {}).get("name")),
        "orderer_name": _text((order or {}).get("ordererName")),
        "shipping_memo": shipping_memo,
        # 주문을 만든 뒤 취소되는 건도 있다 — 규격을 채우기 전에 눈에 걸려야 한다.
        "claim_label": claim["label"],
        # 그 클레임 때문에 **돈이 되돌아가는가**. 라벨 존재만 보면 `반품 거부`(환불이 영영
        # 없는 건)가 진행 중 클레임으로 세어진다(R-8).
        "claim_money_back": is_money_back_claim(claim),
        # 집계(:func:`_household_claim`)의 입력. 라벨은 사람이 읽는 낱말이라 셀 수 없다 —
        # 세는 축은 단계와 종류다. 원본이 깨진 행은 위 ``empty`` 로 빈 값이 오고, 빈 단계는
        # 아무것도 세지 않는다(= 살아 있는 쪽) — 모르는 것을 완료로 우기지 않는다.
        "claim_phase": claim["phase"],
        "claim_kind": claim_kind(claim),
        # 연락·정산 확인용(T14-F). 폼에 자동 기입하지 않는다 — 복사 버튼까지다.
        "recipient_tel2": _text((shipping or {}).get("tel2")),
        "paid_at": payment["paid_at"][:16],
        "pay_means": payment["means"],
        "discount": payment["product_discount_amount"] + sum(
            coupon["discount_amount"] for coupon in payment["coupons"]),
        # 쿠폰(2026-08-25) — 위 `discount` 는 상품할인과 쿠폰을 **합친** 값이라 그것만으로는
        # "쿠폰을 썼나"를 알 수 없다. 장수·할인액·판매자 부담분을 따로 낸다.
        "coupon_count": len(payment["coupons"]),
        "coupon_discount": sum(coupon["discount_amount"] for coupon in payment["coupons"]),
        "coupon_seller_burden": sum(
            coupon["seller_burden_amount"] for coupon in payment["coupons"]
            if coupon.get("seller_burden_amount") is not None),
        # 쿠폰 낱장(2026-11-24) — 주문 화면 예약금 옆 쿠폰 내역이 쓴다(coupon_view).
        "coupon_known": True,
        "coupons": payment["coupons"],
    }


def _apply_attribution(rows: list[dict[str, Any]]) -> None:
    """각 추가옵션 행에 ``guess_main``/``guess_reason`` 을 채운다(제자리 수정).

    판정은 :func:`attribution.attribute_addons` — 수집 순서가 본품/옵션을 섞어 주는 집은
    순서로, 본품이 앞에 몰려 온 집은 사양 축 일치로 본다. 사람이 고른 ``assigned_main`` 은
    언제나 이 추정을 이긴다(호출측에서 우선).

    Args:
        rows: 수집 순서(link.id 오름차순)로 정렬된 도크 행 목록.
    """
    signals = [{"is_main": row["role"] != "addon",
                "product_name": row["product_name"],
                "option_text": row["option_text"]} for row in rows]
    owners = attribute_addons(signals)
    for index, row in enumerate(rows):
        if row["role"] != "addon":
            row["guess_main"], row["guess_reason"] = (None, "")
            continue
        owner, reason = owners[index]
        row["guess_main"] = rows[owner]["external_id"] if owner is not None else None
        row["guess_reason"] = reason


def _extra_payment_bucket(entry: dict[str, Any]) -> str:
    """기록 항목 하나가 어느 관계 칸에 들어가는지 고른다 (R1).

    ``relation`` 은 붙이기 때 찍힌다(``promotion.py`` ``_extra_payment_entry``). 값이
    ``REPAY`` 일 때만 재결제 칸이고, **나머지는 전부 추가결제 칸**이다 — 백필 이전에
    기록돼 ``relation`` 이 아예 없는 옛 항목도 여기로 온다. 근거: 지금까지 도크가 관계와
    무관하게 "추가결제"라고 말해 왔으므로(2026-08-24 이전 라벨 하드코딩), 옛 항목을
    추가결제로 두면 사람이 보던 표기가 한 글자도 바뀌지 않는다. 재결제로 추정해 옮기면
    근거 없이 "출고가에 더하지 마세요"를 띄우게 된다.

    Args:
        entry: ``pricing.extra_payments`` 항목 하나.

    Returns:
        ``"repay"`` 또는 ``"addon"``.
    """
    relation = entry.get("relation")
    if isinstance(relation, str) and relation.strip().upper() == "REPAY":
        return "repay"
    return "addon"


def _extra_payment_summary(order: Any) -> dict[str, Any]:
    """주문에 기록된 추가결제(차액·재결제) 건수와 합계 — 관계별로도 가른다.

    출고가·잔금을 바꾸지 않고 기록만 하기로 했으므로(2026-08-19 사용자 확정), 사람이
    "얼마가 더 들어왔는지"를 볼 자리가 필요하다.

    관계를 가르는 이유(R1 · 2026-08-24 스펙 §4.4): ``ADDON`` 에서 이 금액은 원 주문에
    **더** 낸 차액이지만, ``REPAY`` 에서는 원 결제가 환불된 뒤 **다시** 낸 같은 물건값이다.
    한 숫자로 합쳐 "추가결제"라 부르면 담당자가 예약금·입금에 더해 주문 하나 값만큼
    총액을 부풀린다.

    Args:
        order: :class:`models.Order`.

    Returns:
        ``{"count", "total", "addon": {"count","total"}, "repay": {"count","total"}}``.
        ``count``/``total`` 은 **관계 무시 합계**로 그대로 둔다(하위호환 — 도크 payload
        의 ``extra_payment_count``/``extra_payment_total`` 이 이 값을 그대로 싣는다).
    """
    data = getattr(order, "structured_data", None)
    pricing = data.get("pricing") if isinstance(data, dict) else None
    rows = pricing.get("extra_payments") if isinstance(pricing, dict) else None
    by_relation = {"addon": {"count": 0, "total": 0}, "repay": {"count": 0, "total": 0}}
    if not isinstance(rows, list):
        return {"count": 0, "total": 0, **by_relation}
    total = 0
    count = 0
    for row in rows:
        if not isinstance(row, dict):
            continue
        bucket = by_relation[_extra_payment_bucket(row)]
        count += 1
        bucket["count"] += 1
        amount = row.get("amount")
        if isinstance(amount, int):
            total += amount
            bucket["total"] += amount
    return {"count": count, "total": total, **by_relation}


#: 재결제로 대체된 옛 집 행에 붙는 설명 — 화면이 그대로 읽는다.
_SUPERSEDED_NOTE = "재결제로 대체된 이전 주문 — 옛 결제는 환불됐습니다"


#: 취소·반품이 **확정된** 집에 붙는 사유 문구. :data:`_SUPERSEDED_NOTE` 와 갈라 쓴다 —
#: 대체된 집(옛 결제가 환불됨)과 취소된 집은 담당자가 할 일이 다르다.
_SETTLED_NOTE = "취소·반품이 확정된 결제입니다 — 환불 완료"


def _household_settled(claims_by_no: dict[str, list[dict[str, str]]]) -> dict[str, bool]:
    """집마다 **결제가 전부 환불 확정인가** — 죽은 집 판정의 돈 축 (2026-09-16).

    왜 필요한가: 죽은 집 판정이 관계(``relation``) 한 축뿐이라, 재결제가 **두 번** 일어난
    주문에서 먼저 온 재결제 집이 이미 취소 확정돼도 살아 있는 것으로 셌다. 운영 #5158
    김선미에서 도크가 09-14 에 취소된 집(1,134,200원)을 `이번 주문(재결제)` 로 부르고
    금액 카드도 그 돈을 함께 더해, 담당자가 청구액을 10만원 틀리게 읽었다.

    판정은 **확정된 환불만** 센다(``phase == "done"`` 이고 돈이 되돌아가는 종류). 확정 전
    취소 요청은 거부될 수 있어 죽은 집이 아니다 — 거기서 죽었다고 말하면 살아 있는 청구가
    화면에서 사라진다(유령 주문 띠와 같은 규율).

    Args:
        claims_by_no: ``{집 주문번호: [{"phase", "type"}, ...]}`` — 그 집 상품주문들의
            클레임 축(:func:`_row_source` 의 ``claim_phase``·``claim_kind``).

    Returns:
        ``{집 주문번호: 전부 환불 확정인가}``. 행이 없는 집은 ``False``(모르면 살아 있는
        것으로 읽는다).
    """
    from foms.services.integrations.naver_commerce.mapping import (
        MONEY_BACK_CLAIM_KINDS,
    )

    settled: dict[str, bool] = {}
    for order_no, entries in claims_by_no.items():
        settled[order_no] = bool(entries) and all(
            _text(entry.get("phase")) == "done"
            and _text(entry.get("type")) in MONEY_BACK_CLAIM_KINDS
            for entry in entries
        )
    return settled


def _household_relations(links: list[Any]) -> dict[str, str]:
    """집(``external_order_no``)마다 관계 하나 — ``NEW`` 가 아닌 값이 이긴다.

    한 집의 형제 링크가 관계를 섞어 갖는 경우가 있다: 붙이기는 집 전체를 함께 찍지만
    **붙인 뒤에 수집된 형제**는 ``server_default='NEW'`` 로 들어온다(같은 사실을
    ``fulfillment.py`` 의 ``close_now`` 판정도 다룬다). 표시용으로는 "이 집이 왜 붙었나"가
    사실이므로 비-``NEW`` 값을 그 집의 관계로 본다.

    Args:
        links: 이 주문의 :class:`models.ExternalOrderLink` 들(``id`` 오름차순).

    Returns:
        ``{집 주문번호: 관계}``. 관계는 ``NEW``/``ADDON``/``REPAY`` 대문자.
    """
    relations: dict[str, str] = {}
    for link in links:
        key = _text(link.external_order_no)
        value = _text(link.relation).upper() or "NEW"
        if relations.get(key) in (None, "NEW"):
            relations[key] = value
    return relations


def _household_facts(links: list[Any], order_nos: list[str],
                     settled_by_no: Optional[dict[str, bool]] = None) -> list[dict[str, Any]]:
    """집마다 관계·대체 여부·화면 라벨을 판정한다 (N2 · 2026-08-26).

    왜 필요한가: 재결제로 집이 둘 붙은 주문에서 화면이 두 집을 **같은 톤으로** 세워,
    담당자가 이미 취소된 옛 집의 옵션 원문을 이번 규격으로 읽을 수 있었다. 반대로
    추가결제는 옛 집이 살아 있다 — ``repay_reconcile.deposit_guidance`` 가 근거다
    (재결제는 예약금을 **바꾸고**, 추가결제는 **더한다**). 두 관계를 같게 다루면 살아
    있는 원 주문을 죽은 것으로 그리게 된다.

    집이 하나뿐이면 라벨을 만들지 않는다 — 보통 주문 화면에 무게를 더하지 않는다.
    관계가 전부 ``NEW`` 인 옛 데이터도 라벨이 없다(재결제로 **추정**하지 않는다).

    Args:
        links: 이 주문의 :class:`models.ExternalOrderLink` 들(``id`` 오름차순).
        order_nos: 수집 순서의 집 주문번호 목록(중복 접음).

    Returns:
        ``[{"order_no", "relation", "superseded", "label", "note"}]`` — ``order_nos`` 와
        같은 순서.
    """
    relations = _household_relations(links)
    settled_map = settled_by_no or {}
    values = [relations.get(order_no, "NEW") for order_no in order_nos]
    multi = len(order_nos) > 1
    has_repay = "REPAY" in values
    has_addon = "ADDON" in values
    # 살아 있는 재결제 집 중 **마지막에 수집된 것**만 `이번 주문` 이다. 재결제가 두 번
    # 일어나면(첫 재결제도 취소되고 다시 결제) 옛 재결제 집이 취소 확정이라 여기서 빠진다.
    live_repays = [no for no, rel in zip(order_nos, values)
                   if rel == "REPAY" and not settled_map.get(no)]
    current_repay = live_repays[-1] if live_repays else ""
    facts: list[dict[str, Any]] = []
    for order_no, relation in zip(order_nos, values):
        settled = bool(settled_map.get(order_no))
        # 죽은 집 축은 둘이다: **돈이 끝난 집**(취소·반품 확정)과 **재결제로 대체된 집**.
        # 앞의 것이 관계를 이긴다 — 취소 확정된 재결제 집도 죽은 집이다(2026-09-16 #5158).
        superseded = settled or (has_repay and relation == "NEW")
        label = ""
        if multi:
            label = _household_label(relation, superseded=superseded, has_addon=has_addon,
                                     settled=settled,
                                     is_current_repay=order_no == current_repay)
        facts.append({"order_no": order_no, "relation": relation,
                      "superseded": superseded, "settled": settled, "label": label,
                      "note": _SETTLED_NOTE if settled
                              else (_SUPERSEDED_NOTE if superseded else "")})
    return facts


def _household_label(relation: str, *, superseded: bool, has_addon: bool,
                     settled: bool = False, is_current_repay: bool = True) -> str:
    """집 하나가 화면에서 불릴 이름 — 관계마다 문구가 다르다.

    Args:
        relation: 그 집의 관계(``NEW``/``ADDON``/``REPAY``).
        superseded: 재결제로 대체된 옛 집인가.
        has_addon: 이 주문에 추가결제 집이 있는가(그때만 원 주문을 굳이 이름 붙인다).

    Returns:
        화면 라벨. 이름 붙일 근거가 없으면 빈 문자열.
    """
    # 취소·반품이 확정된 집은 관계와 무관하게 **취소된 결제**다. 그 집을 `이번 주문` 이라
    # 부르면 화면이 이미 환불된 돈을 이번 청구로 말한다(#5158).
    if settled:
        return "취소된 결제"
    if relation == "REPAY":
        # 살아 있는 재결제가 둘 이상이면 마지막 집만 `이번 주문` 이다 — 둘 다 그렇게 부르면
        # 어느 쪽이 이번 결제인지 화면이 말하지 못한다.
        return "이번 주문(재결제)" if is_current_repay else "재결제분"
    if relation == "ADDON":
        return "추가결제분"
    if superseded:
        return "이전 주문"
    return "원 주문" if has_addon else ""


def _household_amounts(rows: list[dict[str, Any]]) -> dict[str, dict[str, int]]:
    """집(``external_order_no``)마다 상품주문 결제액 합계와 **못 읽은 건수** (D3).

    ``amount`` 는 원본 ``totalPaymentAmount`` 가 int 일 때만 실린다(:func:`_row_source` —
    원본 파손이면 그 행 전체가 빈 값으로 온다). 못 읽은 행을 0 으로 더하면 합계가 **조용히
    작아지고**, 그 숫자가 예약금(선금)을 타고 ``잔금 = 출고가 − 예약금`` 으로 흘러가
    고객에게 과다 청구된다. 그래서 더하지 않고 **센다** — 화면·안내가 "모름 N건"을
    말할 수 있으면 사람이 원본을 열어 본다.

    Args:
        rows: :func:`build_dock_payload` 가 만든 행 목록.

    Returns:
        ``{집 주문번호: {"amount_total": int, "amount_unknown": int}}``.
    """
    totals: dict[str, dict[str, int]] = {}
    for row in rows:
        key = _text(row.get("external_order_no"))
        bucket = totals.setdefault(key, {"amount_total": 0, "amount_unknown": 0})
        amount = row.get("amount")
        if isinstance(amount, int):
            bucket["amount_total"] += amount
        else:
            bucket["amount_unknown"] += 1
    return totals


#: 예약금(선금) 안내 상태 4종 — 화면은 이 값으로만 분기한다.
DEPOSIT_HINT_STATES = ("match", "differs", "over", "unknown")



def _deposit_target(households: list[dict[str, Any]]) -> tuple[int, int]:
    """살아 있는 집(대체되지 않은 집)들의 결제액 합계와 못 읽은 건수.

    Args:
        households: :func:`_household_facts` 결과에 :func:`_household_amounts` 가 병합된 목록.

    Returns:
        ``(합계, 모름 건수)``.
    """
    live = [fact for fact in households if not fact.get("superseded")]
    return (sum(int(fact.get("amount_total") or 0) for fact in live),
            sum(int(fact.get("amount_unknown") or 0) for fact in live))


def _deposit_relation_label(households: list[dict[str, Any]]) -> str:
    """도크 금액 카드의 머리말 낱말 — 살아 있는 집들의 관계로 정한다 (2026-09-10).

    사용자 지시로 예약금 목표액·대조 줄·안내문을 걷어내고 "결제 금액 한 줄"만 남겼다.
    낱말은 서버가 정한다 — 화면이 관계 값으로 문구를 조립하면 워크벤치와 두 벌이 된다.

    Args:
        households: :func:`_household_facts` 결과(``relation``·``superseded`` 를 읽는다).

    Returns:
        살아 있는 집이 전부 ``ADDON`` 이면 ``"추가 결제"``, 전부 ``REPAY`` 면 ``"재결제"``,
        ``ADDON``/``REPAY`` 가 ``NEW`` 나 서로 섞이면 ``"네이버 결제"``, 관계 집이 하나도
        없으면(보통 주문) 빈 문자열 — 그때는 카드가 서지 않는다.
    """
    kinds = {_text(fact.get("relation")).upper() or "NEW"
             for fact in households if not fact.get("superseded")}
    if not kinds & {"ADDON", "REPAY"}:
        return ""
    if kinds == {"ADDON"}:
        return "추가 결제"
    if kinds == {"REPAY"}:
        return "재결제"
    return "네이버 결제"


def _deposit_hint(households: list[dict[str, Any]]) -> dict[str, Any]:
    """네이버 결제 금액 카드의 재료 — 낱말과 돈 표기를 **서버가** 만든다 (2026-09-10).

    2026-09-10 까지는 예약금(선금) 목표액·대조 상태·"지금 값에 더해 고치세요" 문장·복사값·
    환불 단서(``state``·``current``·``target``·``target_display``·``diff``·``sentence``·
    ``copy_value``·``note``·``base``)까지 실었다. 사용자 지시로 화면이 그 설명문을 전부 걷고
    **낱말 + 금액 한 줄**만 그리게 되자 읽는 곳이 0 이 됐고, 2026-09-11 에 키·헬퍼
    (``_deposit_note``·``_deposit_base``·``deposit_guidance`` 호출)를 함께 걷어냈다. 예약금 목표액
    셈(옛 예약금 바닥값 + 네이버 결제액)은 워크벤치 정리 카드의 :func:`repay_reconcile.deposit_guidance`
    에만 남아 있고, 붙일 때 새기는 :data:`promotion.NAVER_DEPOSIT_BASE_KEY` 는 그대로다(읽는 곳 없음 —
    별도 판단).

    Args:
        households: ``amount_total``·``amount_unknown``·``relation``·``superseded`` 가 병합된 집 사실 목록.

    Returns:
        ``{"unknown_count", "live_total", "relation_label", "live_total_display"}``.
        ``live_total`` 은 살아 있는(대체되지 않은) 집들의 네이버 결제액 합(원), ``live_total_display``
        는 그 표기(``"1,290,850원"``, 못 읽은 건이 하나라도 있으면 빈 문자열 — 숫자를 못 내는 날엔 숫자를
        말하지 않는다). ``relation_label`` 은 :func:`_deposit_relation_label` 이 정한 카드 머리말
        (``추가 결제``/``재결제``/``네이버 결제``/빈 문자열=카드 없음).
    """
    live_total, unknown = _deposit_target(households)
    return {
        "unknown_count": unknown,
        "live_total": live_total,
        "relation_label": _deposit_relation_label(households),
        "live_total_display": "" if unknown else f"{live_total:,}원",
    }


def _main_qualifier(row: dict[str, Any], fact: dict[str, Any]) -> str:
    """이름이 겹치는 본품을 갈라 말하는 짧은 꼬리표.

    집 라벨이 있으면 그것부터, 그 뒤에 **실제로 있는 번호**의 뒤 4자리를 붙인다. 값을
    지어내지 않는다 — 집 번호가 비면 상품주문번호 뒤 4자리로 떨어진다(둘 다 원본 값이다).

    Args:
        row: 본품 행.
        fact: 그 행이 속한 집의 사실(:func:`_household_facts` 항목). 없으면 빈 dict.

    Returns:
        ``"이전 주문 …4381"`` 같은 문자열. 붙일 근거가 없으면 빈 문자열.
    """
    tail = _text(row.get("external_order_no")) or _text(row.get("external_id"))
    parts = [part for part in (_text(fact.get("label")),
                               f"…{tail[-4:]}" if tail else "") if part]
    return " ".join(parts)


def _main_entries(mains: list[dict[str, Any]],
                  facts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """귀속 드롭다운·머리말이 읽는 본품 항목 — 이름이 겹치면 갈라 말한다 (N2).

    실화면 결함(2026-08-26): 집이 둘인 주문에서 본품 선택지 두 개의 이름이 **글자 하나까지
    같아**, 고르는 사람이 어느 쪽인지 분간할 근거가 화면에 없었다. 이름은 원문 그대로 두고
    (복사·검색이 깨지면 안 된다) 꼬리표를 따로 실어 화면이 이름 **앞에** 붙여 읽게 한다 —
    뒤에 붙이면 좁은 select 에서 잘려 다시 같아진다.

    Args:
        mains: 본품 행 목록.
        facts: :func:`_household_facts` 결과.

    Returns:
        ``[{"external_id", "label", "order_no", "relation", "superseded", "qualifier"}]``.
    """
    by_no = {fact["order_no"]: fact for fact in facts}
    labels = [row["product_name"] or row["external_id"] for row in mains]
    entries: list[dict[str, Any]] = []
    for row, label in zip(mains, labels):
        fact = by_no.get(row.get("external_order_no", "")) or {}
        entries.append({
            "external_id": row["external_id"],
            "label": label,
            "order_no": row.get("external_order_no", ""),
            "relation": fact.get("relation", "NEW"),
            "superseded": bool(fact.get("superseded")),
            # 이름이 유일하면 덧붙이지 않는다 — 이미 이름이 구분한다.
            "qualifier": _main_qualifier(row, fact) if labels.count(label) > 1 else "",
        })
    return entries


#: 도크에서 워크벤치 **처리 pane** 으로 가는 링크를 낼 수 있는 역할 (R2).
#:
#: 도크가 실리는 ``/edit/<id>`` 는 ADMIN·MANAGER·STAFF 가 연다
#: (``foms/web/orders/edit.py`` ``edit_order`` 의 ``role_required``). 반면 그 링크가
#: 여는 워크벤치 처리 pane 은 발주확인·발송처리·취소처리 같은 **불가역** 버튼이 무장된
#: 화면이다. 링크를 무조건 내면 STAFF 가 자기가 여는 **모든** 네이버 주문에서 클릭 두
#: 번으로 거기 닿는다. 계약(2026-08-23 v3 §0-3)이 규제하는 것은 권한이 아니라 **통로**라,
#: 통로 자체를 두 역할에만 만든다 — 화면에서 숨기는 게 아니라 응답에 싣지 않는다(§0-4).
WORKBENCH_LINK_ROLES = ("ADMIN", "MANAGER")


def _workbench_link_url(viewer: Any, rows: list[dict[str, Any]]) -> Optional[str]:
    """도크 머리말에 낼 **워크벤치 처리 탭 링크** 주소 (R2 · 2026-08-24 스펙 §6).

    필요한 이유: 재결제 집은 발주확인과 발송처리 사이에 며칠이 뜬다. 그 사이 담당자가
    ``확인 완료 — 큐에서 빼기`` 를 먼저 누르면 그 집이 목록 두 원천에서 모두 빠져
    발송처리 버튼에 도달할 길이 주소 수기밖에 남지 않는다(스펙 §5 함정 1).

    어느 집을 여는가: **가장 나중에 수집된 링크**(``rows`` 는 ``link.id`` 오름차순)를
    가리킨다. 워크벤치 pane 은 링크가 속한 집을 ``external_order_no`` 로 되찾으므로
    (``naver_ingest.py`` ``_household_of_link``) 집 안에서는 어느 링크든 같다. 주문에
    집이 둘 이상 붙은 경우(재결제·추가결제로 나중에 붙인 집)에는 **나중에 온 집**이
    아직 처리가 남은 쪽이다 — 원 주문 집은 이미 주문으로 승격돼 있다.

    Args:
        viewer: 지금 편집 화면을 연 :class:`models.User` (미인증이면 None).
        rows: :func:`build_dock_payload` 가 만든 행 목록(``link.id`` 오름차순).

    Returns:
        ``/admin/naver-ingest/triage?tab=work&link_id=<N>``. 역할이 아니거나 워크벤치
        게이트가 꺼져 있으면 ``None`` (그러면 화면에 앵커가 아예 생기지 않는다).
    """
    if not rows or viewer is None:
        return None
    role = str(getattr(viewer, "role", "") or "").strip().upper()
    if role not in WORKBENCH_LINK_ROLES:
        return None
    from foms.services.feature_flags import is_naver_workbench_enabled

    if not is_naver_workbench_enabled(getattr(viewer, "id", None)):
        return None
    from flask import url_for

    return url_for("admin.naver_ingest_triage", tab="work", link_id=rows[-1]["link_id"])


def _workbench_order_no(links: list[Any], rows: list[dict[str, Any]]) -> Optional[str]:
    """``_workbench_link_url`` 이 여는 집의 주문번호(없으면 None).

    ``_workbench_link_url`` 과 **같은 행**(``rows[-1]``)에서 값을 끌어온다. 머리말이
    말하는 집과 링크가 여는 집이 갈리던 결함(2026-08-25)의 재발 방지다 — 한쪽만
    고치면 다음 사람이 반대쪽을 바꿔 다시 어긋난다.

    Args:
        links: 이 주문의 :class:`models.ExternalOrderLink` 들(``id`` 오름차순).
        rows: 그 링크들로 만든 행 목록(같은 순서).

    Returns:
        집 주문번호 문자열. 행이 없거나 값이 비면 None.
    """
    if not rows:
        return None
    target = rows[-1]["link_id"]
    for link in links:
        if link.id == target:
            return _text(link.external_order_no) or None
    return None


def _household_claim(claims: list[dict[str, str]], *, fallback_label: str,
                     fallback_money_back: bool) -> dict[str, Any]:
    """도크 머리말의 취소·반품 낱말 — **첫 라벨이 아니라 집계**다 (NVCLAIM-ORDER-01 A-7).

    첫 라벨 채택(first-non-empty-wins)은 4건 중 3건만 반품된 집에서 `반품 완료` 를 내놓는다.
    담당자는 그 낱말을 보고 집을 끝난 것으로 읽었고, 본품 ``2026082754601551`` 은
    ``DELIVERING`` 인 채 환불되지 않았다(2026-09-01 황민철, ERP 주문 5026). 트리아지 집
    배지는 555cfe8d7 에서 고쳤고 **도크는 그 배에서 이월된 같은 결함**이다.

    집계 규칙과 낱말표는 트리아지 배지(:func:`naver_ingest._household_claim`)와 **같은
    모듈 한 벌**을 쓴다(:func:`order_candidates.aggregate_claim`) — 두 벌로 두면 같은 집을
    두 화면이 다르게 부른다. 세는 것은 **돈이 되돌아가는 종류**뿐이라, 대체품을 기다리는
    교환 집이 `전부 취소 완료` 가 되지 않는다(R-2, 2026-08-28).

    라벨을 **``partial`` 에서만** 집계 낱말로 바꾸는 이유는 트리아지 배지와 같다: 집 전체가
    같은 단계인 집은 라인 라벨이 더 정확하다(`수거 중`·`환불 대기`처럼 단계까지 말한다).
    첫 라벨이 거짓말을 하는 것은 **부분 상태 하나뿐**이라, 고치는 것도 거기 하나다.

    세는 모집단은 이 ERP 주문의 **링크 전부**다 — 첫 라벨이 보던 집합과 같다. 대체된 옛 집
    (``superseded``)을 빼면, 재결제로 새 집이 붙은 바로 그 사고 모양에서 반품이 통째로
    모집단 밖으로 나가 결함이 그대로 남는다.

    Args:
        claims: 링크별 ``{"phase", "type"}`` 목록(``_row_source`` 의 ``claim_phase`` ·
            ``claim_kind``). ``type`` 에는 이미 풀린 종류를 넣는다 —
            :func:`mapping.claim_kind` 가 ``type`` 을 먼저 본다.
        fallback_label: 부분 상태가 아닐 때 쓸 라인 라벨(기존 first-non-empty 값).
        fallback_money_back: 그 라벨과 **짝인** 환불 판정.

    Returns:
        ``{"claim_code", "claim_label", "claim_money_back"}``. 판정 축은 ``claim_code`` 다 —
        화면이 한국어 낱말을 ``==`` 로 비교하다 데인 적이 있다(order_candidates.py:235).
    """
    from foms.services.integrations.naver_commerce.order_candidates import aggregate_claim

    aggregate = aggregate_claim(claims)
    partial = aggregate["claim_code"] == "partial"
    return {
        "claim_code": aggregate["claim_code"],
        "claim_label": aggregate["claim_label"] if partial else fallback_label,
        # 라벨과 판정은 **짝으로** 바뀐다. ``partial`` 은 돈이 되돌아가는 종류만 세어 나온
        # 코드라 환불이 반드시 하나 이상 있다 — 첫 라벨이 `반품 거부`(환불 없음)인 집에서
        # 짝을 안 맞추면 화면이 `일부 반품` 이라 적으면서 ⚠ 를 떼는 모순이 난다.
        "claim_money_back": True if partial else fallback_money_back,
    }


def build_dock_payload(db: Any, order: Any, *,
                       viewer: Any = None) -> Optional[dict[str, Any]]:
    """주문의 네이버 수집 링크들을 도크 표시용 payload 로 만든다.

    Args:
        db: 요청 스코프 DB 세션.
        order: 대상 :class:`models.Order`.
        viewer: 지금 화면을 연 :class:`models.User`. 워크벤치 링크를 낼지 판정하는 데만
            쓴다(R2) — 넘기지 않으면 링크는 ``None`` 이다.

    Returns:
        도크 payload dict. 네이버 수집 링크가 없으면 ``None`` (도크 미렌더).
    """
    if uses_new("naver_dock"):
        return new_dock.build_dock_payload(db, order, viewer=viewer)
    from models import ExternalOrderLink

    links = (
        db.query(ExternalOrderLink)
        .filter(
            ExternalOrderLink.channel == CHANNEL,
            ExternalOrderLink.order_id == order.id,
        )
        .order_by(ExternalOrderLink.id.asc())
        .all()
    )
    if not links:
        return None

    rows: list[dict[str, Any]] = []
    recipient_name = ""
    orderer_name = ""
    claim_label = ""
    claim_money_back = False
    recipient_tel2 = ""
    paid_at = ""
    pay_means = ""
    discount = 0
    coupons: list[dict[str, Any]] = []
    coupon_known = True
    memos: list[str] = []
    # 집계용 클레임 축(A-7). 라벨 한 개가 아니라 **전부** 모은다.
    claims: list[dict[str, str]] = []
    # 집별 클레임 축(2026-09-16) — 죽은 집 판정의 돈 축 입력(:func:`_household_settled`).
    # 여기서 모으는 이유: 원본 파싱은 링크마다 한 번뿐이고(``_row_source``), 판정 자리에서
    # 다시 파싱하면 큰 집에서 그 비용이 두 배가 된다.
    claims_by_no: dict[str, list[dict[str, str]]] = {}
    for link in links:
        source = _row_source(link)
        recipient_name = recipient_name or source["recipient_name"]
        orderer_name = orderer_name or source["orderer_name"]
        # 라벨과 그 판정을 **함께** 집는다 — 따로 집으면 A 건의 라벨에 B 건의 판정이 붙는다.
        if not claim_label and source["claim_label"]:
            claim_label = source["claim_label"]
            claim_money_back = source["claim_money_back"]
        entry = {"phase": source["claim_phase"], "type": source["claim_kind"]}
        claims.append(entry)
        claims_by_no.setdefault(_text(link.external_order_no), []).append(entry)
        recipient_tel2 = recipient_tel2 or source["recipient_tel2"]
        paid_at = paid_at or source["paid_at"]
        pay_means = pay_means or source["pay_means"]
        discount += source["discount"]
        coupons.extend(source["coupons"])
        coupon_known = coupon_known and source["coupon_known"]
        # 상품주문마다 메모가 다를 수 있다 — 다른 값은 전부 보존한다(중복만 제거).
        if source["shipping_memo"] and source["shipping_memo"] not in memos:
            memos.append(source["shipping_memo"])
        is_addon = source["product_class"] == ADDON_PRODUCT_CLASS
        state = link.triage_state if isinstance(link.triage_state, dict) else {}
        quantity = source["quantity"]
        name_chip = source["product_name"]
        if name_chip and quantity and quantity > 1:
            name_chip = f"{name_chip} ×{quantity}"
        rows.append({
            "link_id": link.id,
            "external_id": link.external_id,
            # 이 행이 **어느 집에서 왔는가**(N2). 예전에는 집 번호가 payload 최상위에만
            # 있어서, 집이 둘인 주문에서 화면은 행을 집별로 가를 근거가 없었다.
            "external_order_no": _text(link.external_order_no),
            # 관계 정본은 링크 컬럼이다(models.ExternalOrderLink.relation —
            # NEW/ADDON/REPAY). 행 단위로 실어 화면이 추측하지 않게 한다.
            "relation": _text(link.relation).upper() or "NEW",
            "role": "addon" if is_addon else "main",
            "product_name": source["product_name"],
            "option_text": source["option_text"],
            "quantity": quantity,
            "amount": source["amount"],
            "seller_product_code": source["seller_product_code"],
            # 본품 = 옵션 원문 값들, 추가옵션 = 이름(+수량) 칩 하나.
            "copies": (split_option_copies(source["option_text"])
                       if not is_addon else ([name_chip] if name_chip else [])),
            # 같은 칩을 target(들어갈 칸)까지 달아 한 번 더 싣는다. copies 를 dict 목록으로
            # 바꾸지 않고 덧붙이는 이유: SW 가 staticCacheFirst 라 배포 직후 "옛 JS + 새
            # payload" 창이 반드시 생기고, 그때 옛 JS 는 칩을 전부 [object Object] 로 그린다.
            # 추가옵션 이름 칩은 `… ×3` 수량 꼬리가 붙은 구성 이름이라 ERP 제품명이 아니다.
            "copy_chips": (option_copy_chips(source["option_text"])
                           if not is_addon
                           else ([{"value": name_chip, "target": ""}] if name_chip else [])),
            "checked": bool(state.get("checked")),
            "assigned_main": state.get("assigned_main"),
            "reviewed": link.reviewed_at is not None,
            # 쿠폰은 상품주문(행)마다 붙는다 — 집 합계는 이 값들을 더해서 만든다.
            "coupon_count": source["coupon_count"],
            "coupon_discount": source["coupon_discount"],
            "coupon_seller_burden": source["coupon_seller_burden"],
        })

    # 머리말 낱말은 첫 라벨이 아니라 집계다(A-7) — 위에서 모은 첫 라벨은 부분 상태가
    # 아닐 때의 폴백으로만 남는다. 3/4 만 반품된 집이 `반품 완료` 라 읽히던 자리다.
    household_claim = _household_claim(claims, fallback_label=claim_label,
                                       fallback_money_back=claim_money_back)
    claim_label = household_claim["claim_label"]
    claim_money_back = household_claim["claim_money_back"]

    mains = [row for row in rows if row["role"] == "main"]
    if not mains and rows:
        # productClass 가 없거나 전부 추가옵션으로 온 비정상 원본 — 금액 최대를 본품으로
        # 간주한다(map_group 의 대표 선정 규칙과 동일한 폴백).
        lead = max(rows, key=lambda row: row["amount"] or 0)
        lead["role"] = "main"
        mains = [lead]

    # 총폭 조각(W1) — 행마다 싣는다. 화면이 사람 재귀속 뒤에 총폭을 **다시** 세는 근거이고,
    # 길이 해석은 여기 서버에 남는다. `role` 폴백이 끝난 **뒤**에 찍어야 승격된 행이
    # 본품 규칙(길이추가 힌트 없이도 길이를 읽는다)으로 계산된다.
    for row in rows:
        row.update(_row_width_facts(row, is_main=row["role"] != "addon"))

    _apply_attribution(rows)

    # 본품별 총폭 힌트(T14-I) — 귀속은 사람 지정 > 추정 순으로 본다(화면과 같은 규칙).
    # **로드 시점 값**이다. 사람이 귀속을 옮긴 뒤의 총폭은 화면이 행 조각(`width_unit_mm`
    # 등)으로 다시 센다(W1) — 이 dict 는 조각이 없는 옛 화면·옛 응답의 폴백으로 남는다.
    width_hints: dict[str, Any] = {}
    for main in mains:
        addons = [row for row in rows
                  if row["role"] == "addon"
                  and (row["assigned_main"] or row.get("guess_main")) == main["external_id"]]
        hint = build_width_hint(main, addons)
        if hint:
            width_hints[main["external_id"]] = hint

    # 집 번호는 **여러 개일 수 있다**. 주문 하나에 재결제·추가결제 집이 나중에 붙으면
    # 도크는 두 집의 행을 함께 싣는데, 머리말은 그중 첫 집 번호만 말했다. 그런데
    # `워크벤치에서 열기` 는 **가장 나중 집**을 연다(위 _workbench_link_url) — 담당자가
    # 읽은 번호와 눌러서 열리는 집이 어긋나던 자리다(2026-08-25 수정). 순서는 링크
    # id 오름차순(= 수집 순서)이고 중복은 접는다.
    order_nos: list[str] = []
    for link in links:
        text = _text(link.external_order_no)
        if text and text not in order_nos:
            order_nos.append(text)
    order_no = order_nos[0] if order_nos else ""
    # 집마다 관계·대체 여부를 판정하고, 그 사실을 **행에도** 찍는다(N2). 행 단위로 찍는
    # 이유: 귀속(추가옵션이 어느 본품 소속인가)은 집 경계를 넘을 수 있어, 화면이 그룹
    # 머리말만 보고 흐리면 살아 있는 집의 행까지 함께 흐려진다.
    households = _household_facts(links, order_nos, _household_settled(claims_by_no))
    superseded_nos = {fact["order_no"] for fact in households if fact["superseded"]}
    for row in rows:
        row["superseded"] = row["external_order_no"] in superseded_nos
    # 집 단위 결제액(D3). 못 읽은 금액은 0 으로 더하지 않고 센다 — 조용히 작아진 합계가
    # 예약금(선금)을 타고 잔금 과다 청구로 흘러가는 것을 막는다.
    amounts = _household_amounts(rows)
    for fact in households:
        fact.update(amounts.get(fact["order_no"],
                                {"amount_total": 0, "amount_unknown": 0}))
    extra = _extra_payment_summary(order)
    return {
        # 추가결제(차액)·재결제 기록 — 금액은 기록만 하고 출고가·잔금은 사람이 반영한다(T16-F).
        # 아래 둘은 **관계 무시 합계**다(하위호환 — 화면 게이트가 이 숫자를 본다).
        "extra_payment_count": extra["count"],
        "extra_payment_total": extra["total"],
        # 관계별 분해(R1) — 도크가 ADDON/REPAY 를 다른 문구로 말하기 위한 자리.
        "extra_payment_by_relation": {"addon": extra["addon"], "repay": extra["repay"]},
        # 집 전체 쿠폰 합계. 행마다 흩어 두면 사람이 암산해야 한다.
        "coupon_count": sum(int(row["coupon_count"] or 0) for row in rows),
        "coupon_discount": sum(int(row["coupon_discount"] or 0) for row in rows),
        "coupon_seller_burden": sum(int(row["coupon_seller_burden"] or 0) for row in rows),
        # 예약금 옆 쿠폰 그림 · 한 줄 · 내역(2026-11-24). 낱말 · 돈 표기는 서버가 만든다.
        # 안 쓴 주문은 None — 화면에 아무것도 안 생긴다.
        "coupon_view": build_coupon_view(coupons, known=coupon_known),
        "order_no": order_no,
        # 집이 둘 이상인 주문에서 머리말이 사실을 말하게 하는 자리. 화면은 이 목록을
        # 쓰고, `order_no`(첫 집)는 하위호환으로만 남긴다.
        "order_nos": order_nos,
        # 집마다의 관계·라벨(N2). 화면은 이 목록으로 **이전 주문 / 이번 주문**을 가른다.
        # 집이 하나면 라벨이 전부 빈 문자열이라 화면이 오늘과 똑같이 그려진다.
        "households": households,
        # 네이버 결제 금액 카드(2026-09-10) — 낱말(relation_label)·돈 표기(live_total_display)는 서버가
        # 만들고 화면은 노드 2개만 그린다. 예약금 목표액·문장 키는 2026-09-11 에 걷어냈다(읽는 곳 0).
        "deposit_hint": _deposit_hint(households),
        # 위 `workbench_url` 이 실제로 여는 집의 번호. 머리말에서 그 집을 표시해
        # "읽은 번호 != 열리는 집" 을 없앤다. **주소와 같은 행에서 끌어온다** — 둘이
        # 갈리면 이 수정이 무의미해지므로 `rows[-1]` 을 공통 출처로 못박는다.
        "workbench_order_no": _workbench_order_no(links, rows),
        # 워크벤치 처리 탭으로 돌아가는 길(R2). 역할·게이트가 아니면 **None 이 실린다** —
        # 화면에서 숨기는 게 아니라 주소를 만들지 않는다(계약 §0-4).
        "workbench_url": _workbench_link_url(viewer, rows),
        "rows": rows,
        # 본품 항목 — 이름이 겹치는 것끼리는 꼬리표로 갈라 말한다(N2).
        "mains": _main_entries(mains, households),
        "assign_common": ASSIGN_COMMON,
        "recipient_name": recipient_name,
        "orderer_name": orderer_name,
        # 대리주문 표식. 둘 다 값이 있고 다를 때만 참 — 빈 값은 "다름"이 아니다.
        "orderer_differs": bool(recipient_name and orderer_name
                                and recipient_name != orderer_name),
        "shipping_memo": "\n".join(memos),
        "claim_label": claim_label,
        # **판정 축**. 낱말은 표시용이라 분기에 쓰면 문구 한 글자에 로직이 죽는다 —
        # 화면·후속 코드는 이 코드로 가른다(order_candidates.CLAIM_CODE_LABELS 의 키).
        "claim_code": household_claim["claim_code"],
        # 화면이 ⚠ 경고를 붙일지 가르는 값. 라벨 존재만 보면 거부 건에도 경고가 붙는다(R-8).
        "claim_money_back": claim_money_back,
        # 로드 시점 총폭(하위호환 폴백). 지금 화면의 총폭은 행마다 실린 `width_unit_mm`·
        # `width_label`·`width_axes` 로 화면이 다시 만든다(W1).
        "width_hints": width_hints,
        "recipient_tel2": recipient_tel2,
        "paid_at": paid_at,
        "pay_means": pay_means,
        # 묶음이면 상품주문별 할인의 합이 그 집의 총 할인이다.
        "discount": discount,
    }


__all__ = [
    "ADDON_PRODUCT_CLASS",
    "ASSIGN_COMMON",
    "SPEC_AXES",
    "build_dock_payload",
    "PRODUCT_NAME_KEYS",
    "COPY_TARGET_BY_KEY",
    "build_width_hint",
    "size_option_mm",
    "main_product_name",
    "parse_length_mm",
    "option_copy_chips",
    "split_option_copies",
]
