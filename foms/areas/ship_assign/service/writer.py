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

#: 추가 내용 줄에 쓸 수 있는 색. 이 밖의 색은 기본색으로 바꿔 저장한다.
SITE_EXTRA_COLORS: tuple[str, ...] = (
    "black", "red", "blue", "green", "orange", "purple", "brown", "navy",
)
DEFAULT_SITE_EXTRA_COLOR = "black"
SITE_EXTRA_MAX = 20
SITE_EXTRA_TEXT_MAX = 500
SETTINGS_STRING_MAX = 200

#: 한 주문에 배정할 수 있는 시공자 이름 최대 개수.
CONSTRUCTION_WORKERS_MAX = 10

#: 이 저장이 받는 칸. 여기에 없는 칸은 버린다.
#: ``item_load``(제품별 상차지)는 받기만 한다. 검사와 저장은 ``item_load.apply_item_load`` 가 한다.
ALLOWED_SETTINGS_KEYS: tuple[str, ...] = (
    "site_extra", "construction_time", "construction_workers", ITEM_WORKERS_KEY, ITEM_LOAD_KEY,
    "as_note", "as_seq",
)

#: 출고 표 AS 내용 칸 — 출고팀이 직접 적거나 AS 탭 기록에서 골라 넣는 글. 처음엔 빈칸.
#: ``shipment.as_note = {"text", "cycle_id"}`` — 그 AS 건(cycle)에서만 보인다(새 AS 건이면 다시 빈칸).
AS_NOTE_MAX = 2000

#: 출고 표 AS 들르는 순서 — ``shipment.as_seq = {"date": "YYYY-MM-DD", "n": 정수}``. 그날 표에서만 쓴다.
AS_SEQ_MAX = 999

#: 여기서 저장하지 않는 담당자 칸.
#: 요청에 들어 있어도 버린다. 담당자는 담당자 배정에서만 바꾼다.
NON_SETTINGS_ASSIGNMENT_KEYS: tuple[str, ...] = (
    "drawing_manager", "drawing_managers",
    "measurement_manager", "measurement_managers",
)


def _normalize_color(value: Any) -> str:
    """추가 내용의 색을 고른다. :data:`SITE_EXTRA_COLORS` 에 없는 색이면 기본색을 준다."""
    color = str(value or "").strip().lower()
    return color if color in SITE_EXTRA_COLORS else DEFAULT_SITE_EXTRA_COLOR


def _normalize_site_extra(raw: Any) -> List[Dict[str, str]]:
    """추가 내용을 ``{text, color}`` 목록으로 다듬는다.

    글자만 온 줄도 받는다. 빈 글은 버리고, 500자와 20줄을 넘는 것은 자른다. 목록이 아니면 빈 목록이다.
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
    """시공자 이름 목록을 다듬는다.

    앞뒤 공백을 빼고 빈 이름과 겹친 이름을 버린다. 이름은 200자, 사람은
    :data:`CONSTRUCTION_WORKERS_MAX` 명까지다. 사전이 오면 ``name`` 이나 ``text`` 를 이름으로 읽는다.
    목록이 아니면 빈 목록이다.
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
    """요청에서 출고 칸만 골라 다듬는다.

    요청에 있는 칸만 담으므로, 보내지 않은 칸은 저장된 값이 그대로 남는다. 담당자 칸과 모르는 칸은
    버린다. 요청이 사전이 아니면 빈 사전이다.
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
    """제품별 시공자 요청을 ``{품목 참조: 다듬은 이름 목록}`` 으로 바꾼다.

    참조가 빈 글이거나 글이 아니면 버린다. 이름이 목록이 아니면 빈 목록, 곧 그 품목을 비우라는 뜻이다.
    요청이 사전이 아니면 빈 사전이다.
    """
    if not isinstance(raw, dict):
        return {}
    return {str(ref).strip(): _normalize_workers(names)
            for ref, names in raw.items() if isinstance(ref, str) and str(ref).strip()}


def apply_shipment_settings(structured_data: Any, payload: Any,
                            sep_map: Optional[Dict[str, str]] = None,
                            actor: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """출고 칸을 주문 문서의 사본에 적어 돌려준다. 받은 문서는 바꾸지 않는다.

    도면 · 실측 담당자는 건드리지 않고 ``separate_items`` 는 받지 않는다. ``item_workers`` 가 오면 받은
    품목만 바꾼다. 품목마다 나눈 주문에 ``construction_workers`` 가 오면 품목 칸으로 옮기고
    (``item_workers.apply_order_workers``), 나누지 않은 주문이면 주문 목록에 적는다.

    Args:
        structured_data: 주문 문서. 없으면 빈 문서로 본다.
        payload: 요청 본문.
        sep_map: 별도 시공 상자 지도(``separate_install.separate_map``). 우리 이름과 별도 이름을 가른다.
            안 넘기면 모두 우리 이름으로 본다.
        actor: 저장한 사람 ``{"id", "name"}``. 주면 접수 뒤 시공자가 바뀐 것을 열린 AS 의 맡은 기사 이력에
            이어 붙인다.

    Returns:
        새 주문 문서.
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
