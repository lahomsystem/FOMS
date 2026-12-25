"""출고 칸(시공자 · 상차지 · 시간)을 주문에 적는다."""

from __future__ import annotations

import copy
from typing import Any, Dict, List, Optional

from foms.areas.ship_assign.service.item_load import ITEM_LOAD_KEY
from foms.areas.ship_assign.service.item_workers import (
    ITEM_WORKERS_KEY,
    apply_order_workers,
    set_item_workers,
)
from foms.areas.ship_assign.service.main_installers import keep_main_on_change
from foms.services.datetime_kst import now_utc_naive
from foms.services.orders.as_assignees import note_assign_on_change
from foms.services.orders.as_cycle_service import current_cycle
from foms.services.orders.structured_data_readers import strip_worker_name_digits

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

#: 이 command 가 쓰는 exact 스키마 키(``separate_items`` 는 ② 단계에서 뺐다 — 모듈 설명).
#: ``item_load``(제품별 상차지)는 요청 열쇠로 허용만 한다 — 검사 · 반영 · 도장은 ``item_load.apply_item_load`` 가 한다(저장 API 가 부른다).
ALLOWED_SETTINGS_KEYS: tuple[str, ...] = (
    "site_extra", "construction_time", "construction_workers", ITEM_WORKERS_KEY, ITEM_LOAD_KEY,
    "as_note", "as_seq",
)

#: 출고 표 AS 내용 칸 — 출고팀이 직접 적거나 AS 탭 기록에서 골라 넣는 글. 처음엔 빈칸.
#: ``shipment.as_note = {"text", "cycle_id"}`` — 그 AS 건(cycle)에서만 보인다(새 AS 건이면 다시 빈칸).
AS_NOTE_MAX = 2000

#: 출고 표 AS 들르는 순서 — ``shipment.as_seq = {"date": "YYYY-MM-DD", "n": 정수}``. 그날 표에서만 쓴다.
AS_SEQ_MAX = 999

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
        name = strip_worker_name_digits(name.strip()[:SETTINGS_STRING_MAX])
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


def normalize_item_workers_payload(raw: Any) -> Dict[str, List[str]]:
    """저장 API ``item_workers`` → ``{참조: 정규화한 이름 목록}``(품목마다 :func:`_normalize_workers` 그대로).

    참조는 글만 받는다(빈 글 · 글 아닌 열쇠는 버림). 목록이 아니면 빈 목록(= 그 품목 비우기). 사전이 아니면 빈 결과.
    """
    if not isinstance(raw, dict):
        return {}
    return {str(ref).strip(): _normalize_workers(names)
            for ref, names in raw.items() if isinstance(ref, str) and str(ref).strip()}


def apply_shipment_settings(structured_data: Any, payload: Any,
                            sep_map: Optional[Dict[str, str]] = None,
                            actor: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """structured_data 의 shipment 블록에 출고 설정 patch 를 적용한다.

    ``structured_data`` 를 deepcopy 하여 ``shipment`` 블록에 정규화된 설정만 병합해
    돌려준다(원본 미변경). 도면/측정 담당자 등 auth assignment projection 은 건드리지
    않는다(변경은 ASSIGNMENT command). ``separate_items`` 는 받지 않는다(모듈 설명). ``item_workers`` 가 오면 받은 품목만
    바꾸고(``item_workers.set_item_workers``), 품목마다 나눈 주문에 ``construction_workers`` 가 오면 품목 칸에
    안전 규칙으로 옮긴다(``item_workers.apply_order_workers``) — 나누지 않은 주문은 지금처럼 주문 목록을 쓴다.

    Args:
        structured_data: 대상 Order 의 ``structured_data`` (dict/None).
        payload: 요청 JSON.
        sep_map: 별도 시공 상자 지도(``separate_install.separate_map``) — 품목 칸을 쓸 때 우리 이름 · 별도 이름을 가른다.
            안 넘기면 모두 우리 이름으로 본다.
        actor: 저장한 사람 ``{"id": 사용자 id, "name": 이름}``. 주면 접수 뒤 시공자 칸이 바뀐 것을 열린 AS 차수의
            맡은 기사 이력에 이어 붙인다(``as_assignees.note_assign_on_change``, via=shipment). 안 주면 안 붙인다.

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
    if isinstance(payload, dict) and ITEM_WORKERS_KEY in payload:
        set_item_workers(sd, normalize_item_workers_payload(payload.get(ITEM_WORKERS_KEY)), sep_map)
    # AS 를 받은 주문에서 시공자를 바꾸면 바꾸기 전 이름을 본 시공자 칸에 남긴다(아직 비었을 때만 — main_installers).
    keep_main_on_change(structured_data, sd)
    if actor is not None:
        note_assign_on_change(structured_data, sd, at=now_utc_naive().isoformat(), by_id=actor.get("id"),
                              by=str(actor.get("name") or ""), via="shipment")
    if isinstance(payload, dict) and "as_note" in payload:
        _write_as_note(sd, shipment, payload.get("as_note"))
    if isinstance(payload, dict) and "as_seq" in payload:
        _write_as_seq(shipment, payload.get("as_seq"))
    return sd


def _write_as_note(sd: Dict[str, Any], shipment: Dict[str, Any], raw: Any) -> None:
    """AS 메모를 지금 AS 건 번호와 함께 적는다. 빈 글이면 칸을 지운다."""
    text = str(raw or "").replace("\r\n", "\n").strip()[:AS_NOTE_MAX]
    if text:
        cycle = current_cycle(sd) or {}
        shipment["as_note"] = {"text": text, "cycle_id": cycle.get("cycle_id")}
    else:
        shipment.pop("as_note", None)


def _write_as_seq(shipment: Dict[str, Any], raw: Any) -> None:
    """AS 들르는 순서를 적는다. 모양이 틀리면 칸을 지운다."""
    seq = _normalize_as_seq(raw)
    if seq:
        shipment["as_seq"] = seq
    else:
        shipment.pop("as_seq", None)


def _normalize_as_seq(raw: Any) -> Optional[Dict[str, Any]]:
    """``{"date": "YYYY-MM-DD", "n": 1..AS_SEQ_MAX}`` 만 받는다. 모양이 틀리면 None(= 지움)."""
    if not isinstance(raw, dict):
        return None
    day = str(raw.get("date") or "").strip()
    try:
        n = int(raw.get("n"))
    except (TypeError, ValueError):
        return None
    if len(day) != 10 or day[4] != "-" or day[7] != "-" or not day.replace("-", "").isdigit():
        return None
    if not 1 <= n <= AS_SEQ_MAX:
        return None
    return {"date": day, "n": n}


__all__ = [
    "SITE_EXTRA_COLORS", "DEFAULT_SITE_EXTRA_COLOR", "SITE_EXTRA_MAX",
    "SITE_EXTRA_TEXT_MAX", "SETTINGS_STRING_MAX", "CONSTRUCTION_WORKERS_MAX",
    "ALLOWED_SETTINGS_KEYS", "NON_SETTINGS_ASSIGNMENT_KEYS",
    "build_shipment_settings_patch", "apply_shipment_settings", "normalize_item_workers_payload",
]
