"""도면팀 바로 반영 창에서 공장(1공장 · 2공장)을 함께 고른다(사장님 2026-12-22 "바로 반영 창에서만 같이 고르게").

생산 · 시공 단계 바로 반영 전달(``perform_drawing_transfer``)이 요청 몸 ``sheet_factories`` 를 받는다 —
``[{"sheet_id": "...", "factory": 1|2} 또는 {"key": "orders/..", "factory": 1|2}]``. 펜 시트는 ``sheet_id``, 손으로 올린
파일은 업로드 뒤 ``key``(이번에 보내는 새 파일 key 도 된다). 없거나 빈 목록이면 전달은 지금과 같다.

* :func:`check_hotfix_factory` — 전달이 DB 에 쓰기 **전에** 본다: 모양(400) · 권한(``can_set_sheet_factory`` 403) · 단계(시공보다
  뒤면 409 ``ORDER_DONE`` — 평소 ``/sheet-factory`` 와 달리 시공 단계는 된다) · 지금 도면에 없는 장(409) · 공장 완료 표지(생산 단계만
  409 ``FACTORY_DONE``) · 일이 시작된 장(409 ``SHEET_HAS_WORK`` — 이번에 바뀌는 장은 옛 판 key 의 일도 본다). 막히면 되감고
  ``/sheet-factory`` 처럼 403 · 409 만 감사에 거절 한 줄을 남긴다.
* :func:`apply_hotfix_factory` — 바로 반영 쓰기(``apply_fix_writes``)를 마친 같은 사본에 적는다(새 파일 key 기준, 같은 tx).
  ``/sheet-factory`` 와 같은 이벤트 ``DRAWING_SHEET_FACTORY_CHANGED`` · 감사 한 줄 · 현장 알람 ``factory_moved``. 같은 값이면 아무것도
  남기지 않는다. 현장 알람은 전달 끝의 ``finalize_production_change_alert`` 가 커밋 뒤에 보낸다.

평소 ``/sheet-factory`` 와 :func:`~foms.services.orders.drawing_factory.plan_factory_changes` 의 단계 규칙은 그대로다.
"""
from __future__ import annotations

import logging
from typing import Any, Optional

from foms.services.audit_message_display import describe_order_action
from foms.services.datetime_kst import now_utc_naive
from foms.services.drawing_confirm_cleanup import resolve_final_drawing_files
from foms.services.orders.audit_order_context import order_audit_context
from foms.services.orders.drawing_factory import (
    FORBIDDEN_MESSAGE,
    ORDER_DONE_MESSAGE,
    SHEET_FACTORY_EVENT,
    SHEET_FACTORY_REFUSED,
    FactoryChange,
    SheetFactoryRefusal,
    _check_factory_done,
    _check_started,
    _factory_of,
    _resolve_item,
    _table,
    apply_factory_changes,
    change_note,
    change_rows,
    wizard_sheet_ids,
)
from foms.services.orders.drawing_fix_transfer import refusal
from foms.services.orders.drawing_transfer import clean_sheet_id
from foms.services.orders.erp_policy_permissions import can_set_sheet_factory
from foms.services.orders.stage_override import STAGE_FORWARD_RANK
from foms.services.orders.state_axes import read_main_stage
from foms.services.production import floor_alarm
from foms.services.production.factory_constants import DEFAULT_FACTORY, FACTORIES
from foms.services.production.part_marks_query import order_marks
from models import Order, OrderEvent, SecurityLog

logger = logging.getLogger(__name__)

__all__ = ["apply_hotfix_factory", "check_hotfix_factory"]

MAX_ITEMS = 100
_BAD_SHAPE = "고른 공장 값이 올바르지 않아요."
_PRODUCTION_RANK = STAGE_FORWARD_RANK["PRODUCTION"]
_CONSTRUCTION_RANK = STAGE_FORWARD_RANK["CONSTRUCTION"]


def _items(raw: Any) -> list[dict[str, Any]]:
    """``sheet_factories`` 모양 확인 — 없거나 빈 목록이면 ``[]``, 틀리면 400 :class:`SheetFactoryRefusal`."""
    if raw is None or raw == []:
        return []
    if not isinstance(raw, list) or len(raw) > MAX_ITEMS:
        raise SheetFactoryRefusal(400, "BAD_REQUEST", _BAD_SHAPE)
    out = []
    for row in raw:
        factory = row.get("factory") if isinstance(row, dict) else None
        if isinstance(factory, bool) or factory not in FACTORIES:
            raise SheetFactoryRefusal(400, "BAD_REQUEST", _BAD_SHAPE)
        sheet_id, key = row.get("sheet_id"), row.get("key")
        if not any(isinstance(v, str) and v.strip() for v in (sheet_id, key)):
            raise SheetFactoryRefusal(400, "BAD_REQUEST", _BAD_SHAPE)
        out.append({"sheet_id": sheet_id if isinstance(sheet_id, str) else None,
                    "key": key[:500] if isinstance(key, str) else None, "factory": factory})
    return out


def _wanted(sd: dict[str, Any], items: list[dict[str, Any]], current: list[dict[str, Any]]) -> dict[tuple[str, str], tuple[int, tuple[str, ...]]]:
    """요청 줄 → ``{(kind, 열쇠): (고른 공장, 그 장의 key 들)}`` — 같은 장은 마지막 값. 지금 도면에 없으면 409."""
    known = set(wizard_sheet_ids(sd)) | {clean_sheet_id(e.get("sheet_id")) for e in current} - {""}
    wanted: dict[tuple[str, str], tuple[int, tuple[str, ...]]] = {}
    for item in items:
        kind, ident, keys = _resolve_item(sd, item, current, known)
        wanted[(kind, ident)] = (int(item["factory"]), keys)
    return wanted


def _planned_changes(sd: dict[str, Any], items: list[dict[str, Any]], *, updated_files: list[Any],
                     old_files: list[Any], pairs: dict[str, str]) -> list[FactoryChange]:
    """전달 뒤 도면 목록(``updated_files``) 기준의 바꿀 것 — 확인용이라 ``keys`` 에 그 장 옛 판 key 도 넣는다.

    새 파일의 지금 공장은 바꾼 옛 장(``pairs`` 새 key → 옛 key)의 공장을 이어받는다고 본다(전달이 신원 · 공장을 잇는다).
    """
    current = resolve_final_drawing_files({"drawing_current_files": updated_files})
    sheets, files = _table(sd)
    old_by_key = {str(f.get("key") or "").strip(): f for f in old_files if isinstance(f, dict)}
    changes = []
    for (kind, ident), (after, keys) in _wanted(sd, items, current).items():
        olds = {pairs[k] for k in keys if k in pairs}
        if kind == "sheet":
            before = sheets.get(ident, DEFAULT_FACTORY)
            olds |= {k for k, f in old_by_key.items() if clean_sheet_id(f.get("sheet_id")) == ident}
        elif ident in files or ident not in pairs or pairs[ident] not in old_by_key:
            before = files.get(ident, DEFAULT_FACTORY)
        else:
            before = _factory_of(old_by_key[pairs[ident]], sheets, files)
        if before != after:
            changes.append(FactoryChange(kind, ident, before, after, tuple(dict.fromkeys([*keys, *sorted(olds)]))))
    return changes


def _refusal_audit(db: Any, user: Any, order_id: int, refused: SheetFactoryRefusal) -> None:
    """403 · 409 거절은 ``/sheet-factory`` 처럼 감사에 거절 한 줄만 — 전달은 아직 아무것도 쓰지 않았다(되감고 따로 커밋)."""
    try:
        db.rollback()
        order = db.get(Order, order_id)
        if order is None:
            return
        _audit(db, user, order, SHEET_FACTORY_REFUSED, refused.message, {"code": refused.code, "reason": refused.message})
        db.commit()
    except Exception:  # noqa: BLE001 - 거절 기록 실패가 거절 응답을 바꾸면 안 된다(로그는 남긴다)
        db.rollback()
        logger.warning("[HOTFIX_FACTORY] refusal audit failed order=%s", order_id, exc_info=True)


def _audit(db: Any, user: Any, order: Any, action: str, note: str, detail: dict[str, Any]) -> None:
    context = order_audit_context(order)
    db.add(SecurityLog(user_id=user.id, action=action, target_type="order", target_id=int(order.id),
                       message=describe_order_action(order_id=order.id, action=action, note=note, **context),
                       detail={**detail, **context}))


def check_hotfix_factory(db: Any, order: Any, sd: dict[str, Any], user: Any, raw: Any, *, updated_files: list[Any],
                         old_files: list[Any], pairs: dict[str, str]) -> tuple[Optional[tuple[dict[str, Any], int]], list[dict[str, Any]]]:
    """바로 반영 전달이 쓰기 전에 공장 고르기를 확인한다.

    Args:
        db: 요청 DB 세션(거절이면 되감고 감사 한 줄을 커밋한다).
        order: 잠가 읽은 주문 행.
        sd: 전달이 만든 ``structured_data`` 사본(아직 안 고친 것).
        user: 보낸 사람.
        raw: 요청 몸 ``sheet_factories``(바로 반영이 아니면 부르는 쪽이 ``None`` 을 넘긴다).
        updated_files: 전달 뒤 도면 목록(``plan.updated_files``).
        old_files: 전달 앞 도면 목록.
        pairs: 새 key → 바꾼 옛 key(``plan.pairs``).

    Returns:
        ``(거절 응답 또는 None, 적을 요청 줄)``. 거절은 ``(payload, status)`` — 전달 응답과 같은 모양.
    """
    try:
        items = _items(raw)
        if not items:
            return None, []
        if not can_set_sheet_factory(user):
            raise SheetFactoryRefusal(403, "FACTORY_DRAWING_ONLY", FORBIDDEN_MESSAGE)
        changes = _planned_changes(sd, items, updated_files=updated_files, old_files=old_files, pairs=pairs)
        rank = STAGE_FORWARD_RANK.get(str(read_main_stage(order) or ""))
        if changes and rank is not None and rank > _CONSTRUCTION_RANK:
            raise SheetFactoryRefusal(409, "ORDER_DONE", ORDER_DONE_MESSAGE)
        moving = [c for c in changes if c.keys]
        if moving:
            if rank is None or rank == _PRODUCTION_RANK:
                _check_factory_done(sd, moving)
            _check_started(sd, moving, order_marks(db, order.id))
        return None, items
    except SheetFactoryRefusal as refused:
        if refused.status in (403, 409):
            _refusal_audit(db, user, int(order.id), refused)
        return refusal(refused.status, refused.code, refused.message, **refused.extra), []


def apply_hotfix_factory(db: Any, order: Any, sd: dict[str, Any], user: Any, items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """바로 반영 쓰기를 마친 같은 사본(``sd``)에 고른 공장을 적는다 — 같은 값이면 아무것도 안 남긴다.

    Returns:
        바뀐 줄(``change_rows`` 모양, 없으면 빈 목록).
    """
    if not items:
        return []
    current = resolve_final_drawing_files(sd)
    sheets, files = _table(sd)
    changes = [FactoryChange(kind, ident, before, after, keys)
               for (kind, ident), (after, keys) in _wanted(sd, items, current).items()
               if (before := (sheets if kind == "sheet" else files).get(ident, DEFAULT_FACTORY)) != after]
    if not changes:
        return []
    by_name = getattr(user, "name", None) or getattr(user, "username", None) or ""
    stage = read_main_stage(order)
    rows = change_rows(sd, changes)
    apply_factory_changes(sd, changes, by_name=by_name, at_iso=now_utc_naive().isoformat())
    db.add(OrderEvent(order_id=order.id, event_type=SHEET_FACTORY_EVENT, created_by_user_id=user.id,
                      payload={"changes": rows, "by_name": by_name, "stage": stage, "hotfix": True}))
    _audit(db, user, order, SHEET_FACTORY_EVENT, change_note(rows), {"changes": rows, "hotfix": True})
    for after in sorted({change.after for change in changes}):
        mine = [change for change in changes if change.after == after]
        floor_alarm.note(db, "factory_moved", order.id, user, drawing_keys=[k for change in mine for k in change.keys],
                         to_factory=after, from_factories=sorted({change.before for change in mine if change.before}))
    return rows
