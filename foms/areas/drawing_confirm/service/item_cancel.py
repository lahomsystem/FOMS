"""도면을 확정한 뒤 제품 하나를 취소하는 규칙. 저장(commit)은 부른 쪽이 한다."""

from __future__ import annotations

import copy
import hashlib
import json
import logging
from typing import Any, NamedTuple

from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from foms.areas.drawing_base.service.confirm_partial import (
    CANCEL_SOURCE_AFTER_CONFIRM,
    apply_partial_confirm,
    cancel_event_payload,
    plan_after_confirm_cancel,
)
from foms.areas.drawing_base.service.transfer import is_drawing_hotfix_stage
from foms.areas.drawing_confirm.queries.order_records import add_order_records
from foms.areas.drawing_confirm.service.partial_view import _REASON_LABELS
from foms.services.common.dashboard_cache import (
    DASHBOARD_FAMILY_CONSTRUCTION,
    DASHBOARD_FAMILY_DRAWING,
    DASHBOARD_FAMILY_PRODUCTION,
    invalidate_order_dashboard_families,
)
from foms.services.datetime_kst import now_utc_naive
from foms.services.notifications.production_change import (
    apply_production_change_alert,
    finalize_production_change_alert,
)
from foms.services.notifications.realtime_notifications import emit_production_drawing_changed
from foms.services.production.item_cancel_stop import stop_excluded_sheets
from foms.services.production.item_cancel_tag import ITEM_CANCEL_EVENT
from foms.services.production.part_steps_sync import TRIGGER_ITEM_CANCEL, sync_steps_in_drawing_write
from foms.services.shipment.item_workers import normalize_item_workers
from models import Notification, Order, User

logger = logging.getLogger(__name__)


class CancelAsked(NamedTuple):
    """화면이 보낸 제품 취소 요청."""

    uid: str
    reason: str
    note: str
    exclude_keys: Any  # 함께 뺄 도면. None 이면 이 제품에 이어진 도면만 뺀다


class CancelSaved(NamedTuple):
    """취소하고 남은 것. 저장한 뒤 알릴 때 쓴다."""

    summary: dict[str, Any]
    notices: list[Notification]
    notices_are_new: bool


def read_cancel_request(sent: dict[str, Any], uid: str) -> CancelAsked:
    """보낸 본문에서 취소에 쓸 값만 다듬어 꺼낸다."""
    return CancelAsked(uid, str(sent.get("reason") or "").strip(), str(sent.get("note") or "").strip()[:200],
                       sent.get("exclude_drawing_keys"))


def cancel_hashes(order_id: int, asked: CancelAsked) -> tuple[str, str]:
    """무엇에 대한 요청인지와 요청 내용을 줄인 값. 같은 열쇠로 다른 요청이 오는 것을 가려낸다."""
    note = f"{asked.note}|{json.dumps(asked.exclude_keys, ensure_ascii=False)}"
    scope = hashlib.sha256(f"ITEM_CANCEL:{order_id}:{asked.uid}".encode()).hexdigest()
    body = json.dumps({"uid": asked.uid, "reason": asked.reason, "note": note}, sort_keys=True, ensure_ascii=False)
    return scope, hashlib.sha256(body.encode()).hexdigest()


def _cancelled_item_names(sd: dict[str, Any], at_iso: str) -> list[str]:
    """방금(``at_iso``) 취소 표시가 붙은 제품의 이름. 알림 글에 쓴다."""
    names: list[str] = []
    for it in sd.get("items") or []:
        cancel = it.get("cancel") if isinstance(it, dict) else None
        if isinstance(cancel, dict) and str(cancel.get("at") or "") == at_iso:
            names.append(str(it.get("product_name") or it.get("name") or "품목").strip())
    return names


def cancel_item(db: Session, order: Order, asked: CancelAsked, user: User) -> CancelSaved:
    """잠근 주문에서 제품 하나를 취소하고, 빠진 도면의 작업을 멈추고, 기록과 알림 줄을 남긴다.

    Raises:
        PartialConfirmError: 취소할 수 없는 요청이다.
    """
    sd = copy.deepcopy(order.structured_data if isinstance(order.structured_data, dict) else {})
    plan = plan_after_confirm_cancel(sd, asked.uid, asked.reason, asked.note, asked.exclude_keys)
    at_iso = now_utc_naive().isoformat()
    summary = apply_partial_confirm(
        sd, plan, actor_user_id=user.id, at_iso=at_iso, source=CANCEL_SOURCE_AFTER_CONFIRM)
    # 제품마다 시공자를 나눈 주문이면 취소한 제품의 시공자를 합친 목록에서 뺀다.
    normalize_item_workers(sd)
    # 남은 확정 도면으로 공정 칸을 다시 맞춘다. 생산과 시공 단계에서만 바뀐다.
    sync_steps_in_drawing_write(db, order, sd, actor_user_id=user.id, trigger=TRIGGER_ITEM_CANCEL)
    # 빠진 도면을 작업하던 사람이 있으면 같은 저장 안에서 '작업 멈춤'으로 닫는다.
    dropped = [e["key"] for e in summary.get("excluded_drawings") or [] if e.get("key")]
    stopped = stop_excluded_sheets(db, order, dropped, user)
    order.structured_data = sd
    flag_modified(order, "structured_data")

    names = ", ".join(_cancelled_item_names(sd, at_iso) or [f"{len(plan.cancels)}개"])
    label = _REASON_LABELS.get(asked.reason, "")
    why = f" · {label}" if label else ""
    add_order_records(db, order, kind=ITEM_CANCEL_EVENT, payload=cancel_event_payload(plan, summary),
                      note=names + why, user_id=user.id)
    # 현장 알람은 빠진 도면을 작업하던 사람에게 간다. 그 작업은 위에서 이미 닫아 나중에는 찾을 수 없으니 지금 넘긴다.
    notices, are_new = _add_production_notices(
        db, order, f"{names} 취소{why}", user, count=len(plan.cancels),
        floor_material={"drawing_keys": dropped, "stopped": stopped})
    return CancelSaved(summary, notices, are_new)


def _add_production_notices(
    db: Session, order: Order, detail: str, user: User, *, count: int, floor_material: dict[str, Any],
) -> tuple[list[Notification], bool]:
    """생산 단계 주문이면 제품이 취소됐다는 알림 줄을 만든다. 알림을 못 만들어도 취소는 그대로 한다."""
    try:
        # 잇달아 온 알림을 합치면 앞에서 취소한 제품의 이름이 지워지므로 합치지 않는다(merge=False).
        return apply_production_change_alert(
            db, order, "item_cancel", detail, actor_user_id=user.id, actor_name=user.name or user.username or "",
            merge=False, count=count, floor_material=floor_material)
    except Exception:
        logger.warning("[ITEM_CANCEL] production change alert failed", exc_info=True)
        return [], False


def tell_cancel(db: Session, order_id: int, saved: CancelSaved | None) -> None:
    """저장한 뒤 알림을 보내고 화면을 새로 그리게 한다. 이미 저장했던 요청이면 ``saved`` 가 ``None`` 이다."""
    try:
        finalize_production_change_alert(
            db, saved.notices if saved else [], created_new=saved.notices_are_new if saved else False)
    except Exception:
        logger.warning("[ITEM_CANCEL] production change alert finalize failed", exc_info=True)
    order = db.get(Order, order_id)
    if order is None:
        return
    if saved and saved.summary.get("excluded_drawings") and is_drawing_hotfix_stage(order):
        emit_production_drawing_changed(order_id)  # 열려 있는 생산 화면에서 빠진 도면의 카드를 바로 없앤다
    invalidate_order_dashboard_families(
        order, extra=(DASHBOARD_FAMILY_DRAWING, DASHBOARD_FAMILY_PRODUCTION, DASHBOARD_FAMILY_CONSTRUCTION))
