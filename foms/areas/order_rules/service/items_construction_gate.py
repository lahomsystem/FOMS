"""시공이 남은 제품이 있으면 단계를 넘기지 못하게 막는다."""

from __future__ import annotations

import copy
from typing import Any, Optional

from sqlalchemy.orm.attributes import flag_modified

from foms.areas.order_rules.queries.mutation import lock_order_row
from foms.areas.order_rules.service.item_construction_done import (
    SOURCE_ADMIN_OVERRIDE,
    apply_done_marks,
    blocked_message,
    is_partial_open,
    remaining_lines,
    remaining_summary,
)
from foms.areas.order_rules.service.policy_constants import STAGE_NAME_TO_CODE
from foms.services.datetime_kst import get_today_kst, now_kst
from foms.services.feature_flags import is_item_construction_done_enabled
from models import SecurityLog

# 오류는 본체가 하나여야 옛 코드의 except 로도 잡힌다. 그래서 옛 모듈의 클래스를 불러 쓴다.
from foms.services.orders.items_construction_gate import ItemsConstructionOpen

ITEMS_CONSTRUCTION_OPEN = "ITEMS_CONSTRUCTION_OPEN"

#: 문지기가 지키는 목표 단계 — 여기로 가는 쓰기는 남은 제품이 있으면 막힌다.
CLOSING_STAGES = frozenset({"CS", "COMPLETED"})


def closing_stage_code(target: Any) -> Optional[str]:
    """목표 글(코드 · 한글 라벨)이 CS · 완료면 그 코드, 아니면 None."""
    text = str(target or "").strip()
    code = text if text in CLOSING_STAGES else STAGE_NAME_TO_CODE.get(text)
    return code if code in CLOSING_STAGES else None


def items_gate_blocks(structured_data: Any, target: Any, *, current: Any = None) -> bool:
    """이 단계로 옮기는 것을 막아야 하는지. 스위치가 켜져 있고, CS · 완료로 **들어가려** 하고, 덜 시공한 제품이
    있을 때만 막는다.

    ``current``(지금 단계)가 이미 CS · 완료면 막지 않는다. 스위치를 껐다 켰거나 CS 단계에서 제품이 더해진 주문이
    갇히지 않게 하려는 것이다. CS 와 완료 사이를 오가는 것도 막지 않는다.
    """
    if closing_stage_code(target) is None or closing_stage_code(current) is not None:
        return False
    if not is_item_construction_done_enabled():
        return False
    return is_partial_open(structured_data)


def items_gate_message(structured_data: Any, from_value: Any, to_value: Any) -> Optional[str]:
    """전이 엔진용 판정 — 막히면 오류 글, 아니면 None. 이미 CS · 완료에서 떠나는 전이는 막지 않는다."""
    if items_gate_blocks(structured_data, to_value, current=from_value):
        return blocked_message(structured_data)
    return None


def order_stage(order: Any) -> str:
    """주문의 지금 본 흐름 단계 글 — ``workflow.stage`` 가 있으면 그것, 없으면 상태 글.

    잎 모듈이라 ``stage_override.current_stage_for_order`` 를 부르지 못해 같은 규칙을 한 줄로 둔다.
    """
    sd = getattr(order, "structured_data", None)
    workflow = sd.get("workflow") if isinstance(sd, dict) else None
    stage = str(workflow.get("stage") or "").strip() if isinstance(workflow, dict) else ""
    return stage or str(getattr(order, "status", None) or "").strip()


def items_gate_blocks_locked(db: Any, order: Any, target: Any) -> bool:
    """단계를 옮기는 명령을 거치지 않는 저장에서 쓴다. CS · 완료로 가면 주문 줄을 잠그고 최신 값으로 다시 본다.

    잠그기 전에 읽은 값으로 보면 그 사이에 찍힌 '시공 끝'을 놓친다. CS · 완료로 가는 것이 아니거나 스위치가 꺼져
    있으면 잠그지 않는다. ``lock_order_row`` 가 최신 값으로 덮으므로 아직 고치지 않은 주문에서만 부른다.
    """
    if closing_stage_code(target) is None or not is_item_construction_done_enabled():
        return False
    if db is not None and getattr(order, "id", None) is not None:
        lock_order_row(db, int(order.id))
    return items_gate_blocks(getattr(order, "structured_data", None), target, current=order_stage(order))


def items_open_error(order: Any) -> ItemsConstructionOpen:
    """주문 하나의 문지기 예외(글 · 주문 번호 · 남은 제품 한 줄)."""
    sd = getattr(order, "structured_data", None)
    return ItemsConstructionOpen(
        blocked_message(sd), order_id=getattr(order, "id", None), remaining=remaining_summary(sd),
    )


def _body(message: str, order_id: Optional[int], remaining: str, bulk: bool) -> dict[str, Any]:
    if bulk and order_id is not None:
        message = f"#{order_id} {message}"
    return {
        "success": False,
        "code": ITEMS_CONSTRUCTION_OPEN,
        "message": message,
        "error": message,
        "data": {"order_id": order_id, "remaining_summary": remaining},
    }


def items_open_body(order: Any, *, bulk: bool = False) -> dict[str, Any]:
    """문지기 거부 본문 — ``error`` 와 ``message`` 를 둘 다 싣는다(라우트마다 읽는 키가 다르다)."""
    exc = items_open_error(order)
    return _body(str(exc), exc.order_id, exc.remaining, bulk)


def items_open_response(exc: ItemsConstructionOpen, *, bulk: bool = False) -> tuple[dict[str, Any], int]:
    """잡은 :class:`ItemsConstructionOpen` 을 답 ``(본문, 409)`` 로 바꾼다."""
    return _body(str(exc), exc.order_id, exc.remaining, bulk), exc.status_code


def items_open_bulk_body(orders: list) -> dict[str, Any]:
    """여러 건을 막을 때의 답. 막힌 주문 **모두**의 번호와 남은 제품을 한 줄씩 싣는다.

    화면은 ``data.blocked`` 를 보여 주고 "남은 제품도 시공 끝으로 찍고 넘길까요?" 를 묻는다. 어느 주문의 무엇을
    찍는지 보고 고르게 하려는 것이다. 글(``message``)에도 한 주문에 한 줄씩 적는다.
    """
    blocked = [{"order_id": int(o.id), "remaining_summary": remaining_summary(o.structured_data)}
               for o in orders]
    message = "\n".join(f"#{o.id} {blocked_message(o.structured_data)}" for o in orders)
    return {
        "success": False,
        "code": ITEMS_CONSTRUCTION_OPEN,
        "message": message,
        "error": message,
        "data": {
            "order_ids": [b["order_id"] for b in blocked],
            "blocked": blocked,
            "order_id": blocked[0]["order_id"] if blocked else None,
            "remaining_summary": blocked[0]["remaining_summary"] if blocked else "",
        },
    }


def close_remaining_items(order: Any, *, user_id: Any, user_name: str, reason: str = "",
                          db: Any = None) -> list[str]:
    """남은 제품 전부를 ``admin_override`` 로 '시공 끝' 찍는다(관리자 강제 변경 N4).

    ``copy.deepcopy`` → 찍기 → 재대입 → ``flag_modified`` 다. 커밋하지 않는다 — 부르는 쪽 전이와 같은
    거래에 실린다(전이가 실패해 되감기면 찍기도 함께 사라진다). ``db`` 를 주면 같은 거래에 감사행
    한 줄을 싣는다. 찍은 uid 목록을 돌려준다.
    """
    sd = copy.deepcopy(order.structured_data if isinstance(order.structured_data, dict) else {})
    lines = remaining_lines(sd)
    refs = [line.ref for line in lines]
    if not refs:
        return []
    try:
        actor_id = int(user_id) if user_id is not None else None
    except (TypeError, ValueError):
        actor_id = None
    marked = apply_done_marks(
        sd, refs,
        day_iso=get_today_kst().isoformat(),
        at_iso=now_kst().isoformat(timespec="seconds"),
        user_id=actor_id,
        user_name=str(user_name or ""),
        source=SOURCE_ADMIN_OVERRIDE,
        attempt_id=None,
    )
    if marked:
        order.structured_data = sd
        flag_modified(order, "structured_data")
        if db is not None:
            names = " · ".join(line.name for line in lines)
            db.add(SecurityLog(
                user_id=actor_id,
                message=f"주문 #{order.id} 남은 제품 시공 끝 처리(관리자 강제 변경): {names} ({reason})",
            ))
    return marked
