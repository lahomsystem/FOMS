"""시트마다 공장 고르기의 규칙."""

from __future__ import annotations

import copy
import hashlib
import json
import logging
from typing import Any

from sqlalchemy.orm.attributes import flag_modified

from foms.areas.drawing_base.service.factory import (
    SHEET_FACTORY_EVENT,
    SHEET_FACTORY_REFUSED,
    SheetFactoryRefusal,
    apply_factory_changes,
    change_note,
    change_rows,
    factory_by_key,
    factory_by_sheet,
    plan_factory_changes,
)
from foms.areas.drawing_fix.queries import records
from foms.areas.drawing_fix.queries.orders import read_order
from foms.services.audit_message_display import describe_order_action
from foms.services.datetime_kst import now_utc_naive
from foms.services.orders.audit_order_context import order_audit_context
from foms.services.orders.stage_override import STAGE_FORWARD_RANK
from foms.services.orders.state_axes import read_main_stage
from foms.services.production import floor_alarm
from foms.services.production.factory_constants import FACTORIES
from foms.services.production.part_marks_query import order_marks
from models import Order

logger = logging.getLogger(__name__)

#: 중복 방지 영수증 칸(같은 key 를 다른 도면 일과 섞지 않게 따로 둔다).
SHEET_FACTORY_MUTATION_ID = "DRAWING_SHEET_FACTORY"
MAX_ITEMS = 100

#: 확인 창이 필요하다(쓰기 0) — 화면은 이 글 대신 확인 창을 띄운다. API 만 부르는 쪽이 읽을 글.
CONFIRM_REQUIRED = "CONFIRM_REQUIRED"
_CONFIRM_MESSAGE = "생산에 이미 내려간 도면이에요. 옮기면 1공장 · 2공장 화면에 '바뀜'으로 알려요."


class NothingChanged(Exception):
    """바꿀 것이 없다(모두 같은 값) — 되감고 200(쓰기 · 이벤트 · 버전 0)."""

    def __init__(self, data: dict[str, Any]) -> None:
        super().__init__("unchanged")
        self.data = data


def check_rows(rows: list[Any], *, bad_factory: str, bad_drawing: str) -> list[dict[str, Any]]:
    """줄마다 공장 1 · 2 와 도면(``sheet_id`` 또는 ``key``)이 있는지 보고 쓸 칸만 남긴다. 틀리면 받은 글로 400."""
    out = []
    for row in rows:
        factory = row.get("factory") if isinstance(row, dict) else None
        if isinstance(factory, bool) or factory not in FACTORIES:
            raise SheetFactoryRefusal(400, "BAD_REQUEST", bad_factory)
        sheet_id, key = row.get("sheet_id"), row.get("key")
        if not any(isinstance(v, str) and v.strip() for v in (sheet_id, key)):
            raise SheetFactoryRefusal(400, "BAD_REQUEST", bad_drawing)
        out.append({"sheet_id": sheet_id if isinstance(sheet_id, str) else None,
                    "key": key[:500] if isinstance(key, str) else None, "factory": factory})
    return out


def asked_items(payload: Any) -> list[dict[str, Any]]:
    """몸의 ``items`` — 1 ~ 100줄, 줄마다 ``sheet_id`` 또는 ``key`` 와 ``factory`` 1 · 2(모양이 틀리면 400)."""
    rows = payload.get("items") if isinstance(payload, dict) else None
    if not isinstance(rows, list) or not 1 <= len(rows) <= MAX_ITEMS:
        raise SheetFactoryRefusal(400, "BAD_REQUEST", "지정할 도면이 올바르지 않아요.")
    return check_rows(rows, bad_factory="공장 값이 올바르지 않아요.", bad_drawing="지정할 도면이 올바르지 않아요.")


def request_hashes(order_id: int, items: list[dict[str, Any]]) -> tuple[str, str]:
    scope = hashlib.sha256(f"{SHEET_FACTORY_MUTATION_ID}:{order_id}".encode()).hexdigest()
    body = json.dumps(items, sort_keys=True, ensure_ascii=False)
    return scope, hashlib.sha256(body.encode()).hexdigest()


def _actor_name(user: Any) -> str:
    return getattr(user, "name", None) or getattr(user, "username", None) or ""


def write_audit(db: Any, user: Any, order: Any, action: str, note: str, detail: dict[str, Any]) -> None:
    """감사 1행(같은 tx) — "주문 #1234 (홍길동) — 도면 공장 지정: 도면 2/3 1공장 → 2공장"."""
    context = order_audit_context(order)
    records.add_audit(db, user_id=user.id, action=action, target_type="order", target_id=int(order.id),
                      message=describe_order_action(order_id=order.id, action=action, note=note, **context),
                      detail={**detail, **context})


def refusal_audit(db: Any, user: Any, order_id: int, refusal: SheetFactoryRefusal) -> None:
    """막힌 옮김 · 권한 거절은 감사에 거절 한 줄만 — 본 tx 는 이미 되감았다."""
    order = read_order(db, order_id)
    if order is None:
        return
    try:
        write_audit(db, user, order, SHEET_FACTORY_REFUSED, refusal.message, {"code": refusal.code, "reason": refusal.message})
        db.commit()
    except Exception:  # noqa: BLE001 — 거절 기록 실패가 거절 응답을 바꾸면 안 된다(로그는 남긴다)
        db.rollback()
        logger.warning("[SHEET_FACTORY] refusal audit failed order=%s", order_id, exc_info=True)


def _needs_confirm(stage: Any, changes: list[Any]) -> bool:
    """생산 단계에서 지금 확정 도면 장(``keys`` 있음)을 옮기는지 — 확인 창 대상."""
    return STAGE_FORWARD_RANK.get(str(stage or "")) == STAGE_FORWARD_RANK["PRODUCTION"] and any(c.keys for c in changes)


def factory_mutation(user: Any, items: list[dict[str, Any]], captured: dict[str, Any], *, ask_confirm: bool = False):
    """잠근 주문 위에서 계획 → 쓰기 → 이벤트 · 감사(막히면 :class:`SheetFactoryRefusal`, 같은 값이면 :class:`NothingChanged`).

    ``ask_confirm`` 이면 막힘 판정을 다 지난 뒤 확인 창 대상인지 보고 409 ``CONFIRM_REQUIRED``(쓰기 0).
    """

    def _mutate(sess: Any, locked: list[Order]) -> dict[int, list[str]]:
        order = locked[0]
        if order.status == "DELETED" or order.deleted_at is not None or not order.is_erp_order:
            raise SheetFactoryRefusal(404, "NOT_FOUND", "주문을 찾을 수 없어요.")
        sd = copy.deepcopy(order.structured_data if isinstance(order.structured_data, dict) else {})
        stage = read_main_stage(order)
        changes = plan_factory_changes(sd, items, stage=stage, load_marks=lambda: order_marks(sess, order.id))
        if not changes:
            raise NothingChanged({"factory_by_sheet": factory_by_sheet(sd), "factory_by_key": factory_by_key(sd), "changed": [],
                              "mutation_version": int(order.mutation_version or 0)})
        if ask_confirm and _needs_confirm(stage, changes):
            raise SheetFactoryRefusal(409, CONFIRM_REQUIRED, _CONFIRM_MESSAGE)
        rows = change_rows(sd, changes)
        apply_factory_changes(sd, changes, by_name=_actor_name(user), at_iso=now_utc_naive().isoformat())
        order.structured_data = sd
        flag_modified(order, "structured_data")
        records.add_event(sess, order_id=order.id, event_type=SHEET_FACTORY_EVENT, created_by_user_id=user.id,
                          payload={"changes": rows, "by_name": _actor_name(user), "stage": stage})
        write_audit(sess, user, order, SHEET_FACTORY_EVENT, change_note(rows), {"changes": rows})
        # 생산 현장 알람 — 옮겨 간 공장마다 하나(옮겨진 도면 · 옮기기 전 공장을 모아서). 받는 사람은 그 도면을 작업한 사람 + 옮기기 전 · 뒤
        # 공장 반장. 지금은 일이 시작된 도면 옮김을 위에서 막아 실제로는 반장만 받는다.
        for after in sorted({change.after for change in changes}):
            mine = [change for change in changes if change.after == after]
            floor_alarm.note(sess, "factory_moved", order.id, user, drawing_keys=[k for change in mine for k in change.keys],
                             to_factory=after, from_factories=sorted({change.before for change in mine if change.before}))
        captured["data"] = {"factory_by_sheet": factory_by_sheet(sd), "factory_by_key": factory_by_key(sd), "changed": rows}
        return {order.id: [f"ORDER_DETAIL:{order.id}", "ORDERS_INDEX"]}

    return _mutate
