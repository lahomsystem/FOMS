"""per-order 출고 설정(non-assignment) canonical writer (SHIPMENT-WRITER-01).

``api_erp_shipment_update`` (per-order shipment settings) 의 정본 스키마/정규화 로직이다.
exact schema ``{site_extra, construction_time, construction_workers}`` 만 쓰고,
``site_extra`` color 는 고정 enum 으로 제약한다. 도면·측정 담당자 등 auth assignment
키는 여전히 이 command 소관이 아니다(ASSIGNMENT command).

``construction_workers``(시공자 이름 배열)는 2026-07-30 settings 스키마로 **복귀**했다:
대체 경로로 예정했던 ``SET_INSTALLATION_CREW`` command 가 미구현인 채 direct write 만
제거되어 출고 대시보드의 시공자 추가가 422 없이 조용히 버려지는(reload 시 소실) 상태였다.
crew ID 모델이 구현되면 그때 다시 이 키를 옮긴다. AS 방문/일정은 as_cycle_service
소관이라 여기서 기록하지 않는다(AS info direct write 없음).

report §2.2 UPDATE_SHIPMENT_SETTINGS 계약: ``site_extra`` 최대 20개 exact ``{text,color}``,
text 500자, color ∈ 8-enum, 나머지 string 200자. 프론트 재배선을 피하기 위해 스키마 밖
키(assignment/crew 이름·미지 키)와 enum 밖 color 는 **422 로 거부하지 않고 저장에서
배제/기본색 정규화**한다(= 임의 필드/색을 persist 하지 않는 "거부"). 엄격 422 는 DATA-01
client 정리(해당 path 전송 제거) 이후로 미룬다.

``separate_items``(같이 든 주문에서 '별도 시공'으로 표시한 품목 uid 목록, 설계서
``docs/specs/2026-12-03-separate-install-count_SPEC.md`` §6 안 A)는 주문 품목을 봐야 정규화된다 —
:func:`apply_shipment_settings` 가 :func:`normalize_separate_items` 로 따로 다룬다(payload 만 보는
:func:`build_shipment_settings_patch` 에는 없다). 모르는 참조 · 취소 품목은 422 없이 버린다(위와 같은 철학).

``item_workers``(제품별 시공자 — 설계서 ``docs/specs/2026-12-04-per-item-installer_SPEC.md`` §5.3)도 품목을 봐야 해서
:func:`apply_shipment_settings` 가 :mod:`foms.services.shipment.item_workers` 로 따로 다룬다 — 고치는 품목만 받고(받은 품목만
바뀐다) 품목 목록마다 :func:`_normalize_workers` 를 그대로 건다. 품목마다 나눈 주문에 ``construction_workers`` 가 오면(AS 줄 칸 ·
AS 추천 · 옛 목록 칸 · 폰 편집) 품목 칸에 안전 규칙으로 옮긴다(§5.4). 두 칸을 같이 보내는 400 · 섞인 품목 422 · 10명 422 는
저장 API(``foms/api/shipment/settings.py``)가 가른다.
"""
from __future__ import annotations

import copy
import uuid
from typing import Any, Dict, List, Optional

from foms.services.orders.drawing_confirm_partial import is_item_cancelled, item_ref
from foms.services.orders.structured_item_uid import ITEM_UID_KEY, item_uid_of
from foms.services.shipment.item_workers import ITEM_WORKERS_KEY, apply_order_workers, set_item_workers

#: site_extra color 고정 enum (report §2.2). 이 밖의 값은 저장 전 기본색으로 정규화한다.
SITE_EXTRA_COLORS: tuple[str, ...] = (
    "black", "red", "blue", "green", "orange", "purple", "brown", "navy",
)
DEFAULT_SITE_EXTRA_COLOR = "black"

SITE_EXTRA_MAX = 20
SITE_EXTRA_TEXT_MAX = 500
SETTINGS_STRING_MAX = 200

#: 한 주문에 배정할 수 있는 시공자 이름 최대 개수.
CONSTRUCTION_WORKERS_MAX = 10

#: '별도 시공'으로 표시할 수 있는 품목 최대 개수(설계서 §6 안 A).
SEPARATE_ITEMS_MAX = 50

#: 이 command 가 쓰는 exact 스키마 키.
ALLOWED_SETTINGS_KEYS: tuple[str, ...] = (
    "site_extra", "construction_time", "construction_workers", "separate_items", ITEM_WORKERS_KEY,
)

#: 이 command 가 쓰지 않는 auth assignment 담당자 키(direct write 금지 대상).
#: payload 에 있어도 저장하지 않는다(auth via ASSIGNMENT command).
NON_SETTINGS_ASSIGNMENT_KEYS: tuple[str, ...] = (
    "drawing_manager", "drawing_managers",
    "measurement_manager", "measurement_managers",
)


def _normalize_color(value: Any) -> str:
    """site_extra color 를 고정 enum 으로 정규화한다(enum 밖은 기본색).

    Args:
        value: payload 의 color 값(hex·미지 문자열 포함 가능).

    Returns:
        :data:`SITE_EXTRA_COLORS` 중 하나(enum 밖이면 :data:`DEFAULT_SITE_EXTRA_COLOR`).
    """
    color = str(value or "").strip().lower()
    return color if color in SITE_EXTRA_COLORS else DEFAULT_SITE_EXTRA_COLOR


def _normalize_site_extra(raw: Any) -> List[Dict[str, str]]:
    """site_extra 를 exact ``{text,color}`` 로 정규화한다(최대 20개·color enum·text 500자).

    항목은 ``{text,color}`` dict 또는 순수 문자열을 허용한다. 빈 text 는 제거하고,
    color 는 enum 으로 강제하며, 20개를 넘으면 잘라낸다.

    Args:
        raw: payload 의 ``site_extra`` (list 가 아니면 빈 결과).

    Returns:
        정규화된 ``{text,color}`` 리스트(최대 20개).
    """
    if not isinstance(raw, list):
        return []
    out: List[Dict[str, str]] = []
    for item in raw:
        if isinstance(item, dict):
            text = str(item.get("text") or "").strip()[:SITE_EXTRA_TEXT_MAX]
            color = _normalize_color(item.get("color"))
        else:
            text = str(item or "").strip()[:SITE_EXTRA_TEXT_MAX]
            color = DEFAULT_SITE_EXTRA_COLOR
        if text:
            out.append({"text": text, "color": color})
        if len(out) >= SITE_EXTRA_MAX:
            break
    return out


def _normalize_workers(raw: Any) -> List[str]:
    """construction_workers 를 시공자 이름 문자열 배열로 정규화한다.

    각 항목을 trim 하고 빈 이름을 버리며, 200자로 자르고 순서를 유지한 채 중복을
    제거한 뒤 :data:`CONSTRUCTION_WORKERS_MAX` 개로 제한한다. dict 항목은
    ``name``/``text`` 를 이름으로 읽는다(dict 를 문자열화한 쓰레기 저장 방지).

    Args:
        raw: payload 의 ``construction_workers`` (list 가 아니면 빈 결과).

    Returns:
        정규화된 이름 리스트(최대 :data:`CONSTRUCTION_WORKERS_MAX` 개).
    """
    if not isinstance(raw, list):
        return []
    out: List[str] = []
    for item in raw:
        if isinstance(item, dict):
            name = str(item.get("name") or item.get("text") or "")
        else:
            name = str(item or "")
        name = name.strip()[:SETTINGS_STRING_MAX]
        if not name or name in out:
            continue
        out.append(name)
        if len(out) >= CONSTRUCTION_WORKERS_MAX:
            break
    return out


def build_shipment_settings_patch(payload: Any) -> Dict[str, Any]:
    """payload 에서 exact 출고 설정 키만 골라 정규화한 patch 를 만든다.

    ``site_extra``/``construction_time``/``construction_workers`` 중 **존재하는 키만**
    정규화해 돌려준다. auth assignment 담당자 키와 미지 키는 무시한다(direct write
    제거). 존재하지 않는 키는 patch 에 없으므로 기존 서버 값이 보존된다.

    Args:
        payload: 요청 JSON. dict 가 아니면 빈 patch.

    Returns:
        ``{field: normalized_value}`` patch(존재하는 allowed 키만).
    """
    if not isinstance(payload, dict):
        return {}
    patch: Dict[str, Any] = {}
    if "site_extra" in payload:
        patch["site_extra"] = _normalize_site_extra(payload.get("site_extra"))
    if "construction_workers" in payload:
        patch["construction_workers"] = _normalize_workers(payload.get("construction_workers"))
    for key in ("construction_time",):
        if key in payload:
            patch[key] = str(payload.get(key) or "").strip()[:SETTINGS_STRING_MAX]
    return patch


def normalize_separate_items(structured_data: Dict[str, Any], raw: Any) -> List[str]:
    """'별도 시공' 품목 표시를 이 주문의 품목 uid 목록으로 정규화한다(설계서 §6 안 A).

    받는 참조는 품목 uid 또는 ``idx:<자리>``(uid 가 없는 옛 품목 — 세부 창이 ``item_ref`` 로 보낸다).
    이 주문에 있고 취소 안 된 품목만 남기고(모르는 참조 · 취소 품목은 버림), 처음 나온 차례로 중복을 빼고,
    :data:`SEPARATE_ITEMS_MAX` 개에서 자른다. uid 가 없는 품목을 ``idx:`` 로 고르면 그 품목에 uid 를 새로 단다
    — '시공 끝' 표시(``item_construction_done.apply_done_marks``)와 같은 방식이다(제자리 수정 — 부르는 쪽이
    deepcopy 한 사본을 넘긴다). 그날 보이는 품목만 판정에 쓰므로(``separate_install._named_view``) 표시는 날과 무관하다.

    Args:
        structured_data: deepcopy 한 ``structured_data``(품목에 uid 가 새로 붙을 수 있다).
        raw: payload 의 ``separate_items`` (list 가 아니면 빈 결과 = 표시 비우기).

    Returns:
        품목 uid 목록(최대 :data:`SEPARATE_ITEMS_MAX` 개).
    """
    if not isinstance(raw, list):
        return []
    wanted = [str(r).strip() for r in raw if isinstance(r, str) and str(r).strip()]
    items = structured_data.get("items") if isinstance(structured_data.get("items"), list) else []
    by_ref = {
        item_ref(items, index): item
        for index, item in enumerate(items)
        if isinstance(item, dict) and not is_item_cancelled(item)
    }
    out: List[str] = []
    for ref in wanted:
        item = by_ref.get(ref)
        if item is None:
            continue
        uid = item_uid_of(item)
        if uid is None:
            uid = str(uuid.uuid4())
            item[ITEM_UID_KEY] = uid
        if uid in out:
            continue
        out.append(uid)
        if len(out) >= SEPARATE_ITEMS_MAX:
            break
    return out


def normalize_item_workers_payload(raw: Any) -> Dict[str, List[str]]:
    """저장 API ``item_workers`` → ``{참조: 정규화한 이름 목록}``(품목마다 :func:`_normalize_workers` 그대로).

    참조는 글만 받는다(빈 글 · 글 아닌 열쇠는 버림). 목록이 아니면 빈 목록(= 그 품목 비우기). 사전이 아니면 빈 결과.
    """
    if not isinstance(raw, dict):
        return {}
    return {str(ref).strip(): _normalize_workers(names)
            for ref, names in raw.items() if isinstance(ref, str) and str(ref).strip()}


def apply_shipment_settings(structured_data: Any, payload: Any,
                            sep_map: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    """structured_data 의 shipment 블록에 출고 설정 patch 를 적용한다.

    ``structured_data`` 를 deepcopy 하여 ``shipment`` 블록에 정규화된 설정만 병합해
    돌려준다(원본 미변경). 도면/측정 담당자 등 auth assignment projection 은 건드리지
    않는다(변경은 ASSIGNMENT command). ``separate_items`` 가 오면 :func:`normalize_separate_items`
    로 정규화한다(uid 가 없는 옛 품목은 이때 사본에 uid 가 붙는다). ``item_workers`` 가 오면 받은 품목만
    바꾸고(``item_workers.set_item_workers``), 품목마다 나눈 주문에 ``construction_workers`` 가 오면 품목 칸에
    안전 규칙으로 옮긴다(``item_workers.apply_order_workers``) — 나누지 않은 주문은 지금처럼 주문 목록을 쓴다.

    Args:
        structured_data: 대상 Order 의 ``structured_data`` (dict/None).
        payload: 요청 JSON.
        sep_map: 별도 시공 상자 지도(``separate_install.separate_map``) — 품목 칸을 쓸 때 우리 이름 · 별도 이름을 가른다.
            안 넘기면 모두 우리 이름으로 본다.

    Returns:
        설정이 반영된 새 ``structured_data`` dict.
    """
    sd = copy.deepcopy(structured_data if isinstance(structured_data, dict) else {})
    shipment = sd.get("shipment")
    if not isinstance(shipment, dict):
        shipment = {}
        sd["shipment"] = shipment
    for key, value in build_shipment_settings_patch(payload).items():
        if key == "construction_workers" and apply_order_workers(sd, value, sep_map):
            continue  # 나눈 주문 — 품목 칸에 옮기고 합친 목록은 거기서 다시 만든다.
        shipment[key] = value
    if isinstance(payload, dict) and "separate_items" in payload:
        shipment["separate_items"] = normalize_separate_items(sd, payload.get("separate_items"))
    if isinstance(payload, dict) and ITEM_WORKERS_KEY in payload:
        set_item_workers(sd, normalize_item_workers_payload(payload.get(ITEM_WORKERS_KEY)), sep_map)
    return sd


__all__ = [
    "SITE_EXTRA_COLORS", "DEFAULT_SITE_EXTRA_COLOR", "SITE_EXTRA_MAX",
    "SITE_EXTRA_TEXT_MAX", "SETTINGS_STRING_MAX", "CONSTRUCTION_WORKERS_MAX", "SEPARATE_ITEMS_MAX",
    "ALLOWED_SETTINGS_KEYS", "NON_SETTINGS_ASSIGNMENT_KEYS",
    "build_shipment_settings_patch", "apply_shipment_settings", "normalize_separate_items",
    "normalize_item_workers_payload",
]
