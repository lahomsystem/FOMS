"""AS 접수를 받아 저장하고, 알릴 사람에게 알리고, 답한다."""

import copy
import datetime
import uuid
from functools import partial
from typing import Any, Dict, List, Optional, Tuple

from flask import Response, jsonify
from sqlalchemy.orm.attributes import flag_modified

from foms.api.erp_orders_structured import _finalize_draft_state
from foms.core.order_doc import lock_order_row
from foms.areas.as_visits.routes.answers import (
    read_idempotency_key,
    load_active_order,
    run_command,
    run_sd_mutation,
)
from foms.areas.as_visits.routes.register_answer import register_answer
from foms.areas.as_visits.schemas.policies import POLICY_AS_REREGISTER
from foms.areas.as_visits.schemas.register import RegisterJob, RegisterOptions, RegisterOutcome, RegisterValues
from foms.areas.as_visits.service.assignees import last_assigned_names
from foms.areas.as_visits.service.content import sanitize_as_content_html
from foms.areas.as_visits.service.cycle_register import register_as_cycle
from foms.areas.as_visits.service.log_edit import clean_as_log_text, guard_as_log_raw_size
from foms.areas.as_visits.service.receipts import hash_request, hash_scope
from foms.areas.as_visits.service.register_records import write_again, write_new_cycle
from foms.areas.as_visits.service.register_values import ShippingDateError, read_values
from foms.areas.as_visits.service.save import (
    audit_as,
    invalidate_drawing_dashboards,
    invalidate_shipment_asrec_caches,
)
from foms.areas.as_visits.service.status import AS_IN_PROGRESS, AS_RECEIVED, current_cycle, cycle_status
from foms.core.auth import get_user_by_id
from foms.core.db import get_db
from foms.services.construction.undo import capture
from foms.services.datetime_kst import now_utc_naive
from foms.services.erp_display import get_today_kst
from foms.services.notifications.installer_notices import added_names, notify_installer_assigned
from foms.services.orders.as_drawing import (
    SOURCE_AS_REQUEST,
    STATUS_WAITING,
    current_round as current_drawing_round,
    is_as_drawing_stage,
    round_no as drawing_round_no,
)
from foms.services.orders.as_drawing_notify import enqueue_as_drawing_push, notify_as_drawing
from foms.services.shipment.item_workers import order_names
from models import Order


def undo_snapshot(order_id, data, construction):
    """시공 탭에서 한 접수면 [AS 접수 취소]에 쓸 앞 값을 떠 둔다. 주문을 잠근 뒤에 부른다.

    Returns:
        ``(order, before)`` 또는 ``(None, None)``.
    """
    if not construction and data.get("source_screen") != "erp_construction_dashboard":
        return None, None
    order = get_db().get(Order, order_id)
    return (order, capture(get_db(), order)) if order is not None else (None, None)


def _names_to_notify(old_sd: Dict[str, Any], new_sd: Dict[str, Any], picked: List[str]) -> List[str]:
    """접수 뒤 배정 알림을 받을 이름 — 새 건에서 고른 기사는 지금 시공자와 같은 분이어도 받는다.

    ``picked`` 는 새 건 접수 창에서 고른 이름이다. 시공이 남은 단계라 차수에 안 적힌 이름은 뺀다(AS 기사로 안 정해졌다).
    그 밖(다시 접수 · 현장 접수)은 시공자 칸에 새로 들어간 이름만.
    """
    assigned = last_assigned_names(current_cycle(new_sd)) if picked else []
    if assigned:
        return assigned
    return added_names(order_names(old_sd), order_names(new_sd))


def drawing_request_round(data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """접수 요청의 ``drawing_request`` 를 차수 사양으로 바꾼다(없거나 형식이 다르면 None)."""
    req = data.get("drawing_request") if isinstance(data, dict) else None
    if not isinstance(req, dict):
        return None
    return {
        "source": SOURCE_AS_REQUEST,
        "status": STATUS_WAITING,
        "memo": str(req.get("memo") or "").strip()[:2000],   # 여러 줄
        "registered_as": False,
    }


def register_as_from_payload(order_id, data, user_id, *, drawing_round=None,
                              actor_label=None, system_text="AS 접수됨", reception_extra=None,
                              keep_workers=False, undo_hook=None):
    """AS 접수 본체. 접수 주소와 도면팀의 AS 도면 시작, 협력사 접수가 같이 부른다. 권한은 부르는 쪽이 먼저 본다.

    Args:
        order_id: 대상 주문.
        data: 접수 요청 본문(``as_content`` · ``billing_type`` · ``source_screen`` …).
        user_id: 접수자 번호.
        drawing_round: 접수와 같은 저장 안에서 열 도면 차수(``source`` · ``status`` · ``memo`` · ``registered_as``).
            따로 저장하면 접수만 되고 도면 부탁이 빠질 수 있다.
        actor_label: 접수 기록에 남길 이름. 없으면 접수자 이름이고, 협력사 접수는 "이름 (협력사)"다.
        system_text: 접수했다는 사실을 남기는 줄의 글.
        reception_extra: 새로 쌓는 접수 기록에 더할 칸(협력사의 완공 사진 번호).
        keep_workers: 새 건 접수에서도 시공자 칸을 비우지 않는다. 시공팀 접수는 시공을 먼저 끝내므로 이름을 남긴다.
        undo_hook: 새 건일 때 같은 거래에서 부르는 ``hook(sd)``. 시공 탭의 [AS 접수 취소]에 쓸 값을 남긴다.

    Returns:
        Flask 응답. 주소 함수가 그대로 돌려준다.
    """
    db = get_db()
    # 임시 주문은 아래에서 문서를 직접 고친다. 먼저 잠그고 읽어야 그사이 남이 저장한 값이 돌아가지 않는다.
    db.flush()
    lock_order_row(db, order_id)
    order, err = load_active_order(db, order_id)
    if err:
        return err
    as_stage = is_as_drawing_stage(order)
    values, refused = _read_request(data)
    if values is None:
        return refused
    user = get_user_by_id(user_id)
    today = get_today_kst().strftime("%Y-%m-%d")
    old_sd = copy.deepcopy(order.structured_data or {})
    now = now_utc_naive()
    draft_cleared = _settle_draft(order, now, old_sd)
    options = RegisterOptions(drawing_round, actor_label, system_text, reception_extra, keep_workers, undo_hook)
    job = RegisterJob(
        db=db, order=order, order_id=order_id, user=user, user_id=user_id, values=values, options=options,
        as_stage=as_stage, now=now, today=today, change_set_id=str(uuid.uuid4()), **_how_to_register(order, values, today))
    outcome = RegisterOutcome()
    failed = run_command(db, lambda: _save(job, outcome, data))
    if failed:
        return failed
    _finish(job, outcome, old_sd)
    return register_answer(job, outcome, draft_cleared=draft_cleared)


def _read_request(data: Dict[str, Any]) -> Tuple[Optional[RegisterValues], Optional[Tuple[Response, int]]]:
    """요청의 값을 읽는다. 틀린 값이 있으면 ``(None, 거절하는 답)``."""
    try:
        return read_values(data, _read_content(data.get("as_content"))), None
    except ValueError as exc:
        return None, (jsonify({"success": False, "message": str(exc)}), 400)
    except ShippingDateError as exc:
        return None, (jsonify({"success": False, "message": str(exc)}), 409)


def _read_content(raw: Any) -> str:
    """접수 내용을 거른다. 빈 내용은 받고, 있으면 다른 AS 기록과 같은 길이 제한을 지킨다."""
    guard_as_log_raw_size(raw)  # 너무 큰 글은 태그를 읽기 전에 막는다
    as_content = sanitize_as_content_html(raw)
    return clean_as_log_text(as_content) if as_content else as_content


def _settle_draft(order: Order, now: datetime.datetime, old_sd: Dict[str, Any]) -> bool:
    """임시 주문이면 진짜 주문으로 굳힌다. 굳혔으면 True.

    주문 추가 화면의 임시 주문은 저장 없이 AS 접수만 하고 끝날 수 있다. 임시 표시가 남으면 AS 탭에 보이지 않는다.
    """
    draft_cleared = _finalize_draft_state(order, order.structured_data, now, old_sd)
    if draft_cleared:
        flag_modified(order, "structured_data")
    return draft_cleared


def _how_to_register(order: Order, values: RegisterValues, today: str) -> Dict[str, Any]:
    """새 건인지, 열린 건에 다시 접수하는지, 사진만 다시 올린 것인지와 그에 맞는 접수일."""
    open_cycle = current_cycle(order.structured_data or {})
    reregistering = open_cycle is not None and cycle_status(open_cycle) in (AS_RECEIVED, AS_IN_PROGRESS)
    photos_only = reregistering and not values.as_content and values.source_screen == "erp_construction_dashboard"
    received_date = (photos_only and str(order.as_received_date or "").strip()) or today
    return {"reregistering": reregistering, "photos_only": photos_only, "received_date": received_date}


def _save(job: RegisterJob, outcome: RegisterOutcome, data: Dict[str, Any]) -> None:
    """주문을 잠그고 접수를 저장한다. 열린 건이 있으면 그 건을 고치고, 없으면 새 건을 만든다."""
    if job.reregistering:
        run_sd_mutation(
            job.db, order_id=job.order_id, actor_user_id=job.user_id, policy_id=POLICY_AS_REREGISTER,
            command_id="AS_REREGISTER", apply=partial(write_again, job, outcome), body=data,
        )
        return
    values = job.values
    register_as_cycle(
        job.db, order_id=job.order_id, actor_user_id=job.user_id, as_content=values.as_content,
        shipping_scheduled_date=values.shipping, source_screen=values.source_screen or None,
        received_date=job.today, as_worker_names=values.as_worker_names,
        recurrence=values.recurrence,
        scope_hash=hash_scope("AS_REGISTER", job.order_id), request_hash=hash_request(data),
        idempotency_key=read_idempotency_key(data),
        sd_hook=partial(write_new_cycle, job, outcome),
        keep_workers=job.options.keep_workers,
    )


def _finish(job: RegisterJob, outcome: RegisterOutcome, old_sd: Dict[str, Any]) -> None:
    """감사 기록을 남겨 저장을 끝내고, 화면 자료를 새로 읽게 한 뒤 도면팀과 AS 기사에게 알린다."""
    db, order = job.db, job.order
    audit_as(order, "AS_RECEIVED", job.user_id, note=f"접수일 {job.received_date}",
              extra={"received_date": str(job.received_date), "change_set": job.change_set_id})
    opened_round, drawing_notices = _tell_drawing_team(job, outcome)
    db.commit()
    enqueue_as_drawing_push(db, drawing_notices)   # 도면 담당의 폰에는 저장이 끝난 뒤에 보낸다
    invalidate_shipment_asrec_caches("api_as_register")
    if opened_round is not None:
        invalidate_drawing_dashboards()
    db.refresh(order)
    picked = job.values.as_worker_names if outcome.new_cycle and not job.options.keep_workers else []
    notify_installer_assigned(db, order, _names_to_notify(old_sd, order.structured_data or {}, picked),
                              actor_user_id=job.user_id)


def _tell_drawing_team(job: RegisterJob, outcome: RegisterOutcome) -> Tuple[Optional[Dict[str, Any]], list]:
    """이번 접수가 도면 차수를 열었으면 도면팀 알림을 만든다. ``(연 차수, 만든 알림)`` 을 준다."""
    if outcome.as_drawing != "opened":
        return None, []
    job.db.refresh(job.order)
    sd_now = job.order.structured_data if isinstance(job.order.structured_data, dict) else {}
    opened_round = current_drawing_round(sd_now)
    if opened_round is None:
        return None, []
    return opened_round, notify_as_drawing(
        job.db, job.order,
        "registered" if opened_round.get("registered_as") else "request",
        round_no=drawing_round_no(sd_now, opened_round), actor=job.user,
        text=str(opened_round.get("memo") or ""),
    )
