"""공장이 도면을 고쳐 달라고 한 것을 주문에 적고 도면팀에 알린다."""

from __future__ import annotations

import hashlib
import json
import logging
from dataclasses import dataclass, field
from typing import Any, Optional

from foms.areas.production_base.service import floor_alarm
from foms.areas.production_base.service.part_card_state import order_block
from foms.areas.production_marks.service.request_pen_copy import (
    check_pen_note,
    copy_note_picture,
    discard_copy,
    parse_note_id,
)
from foms.core.auth import log_access
from foms.core.files import get_storage
from foms.core.notify import (
    emit_erp_notification_to_users,
    enqueue_push_for_notification,
    fan_out_new_notification,
    invalidate_badge_cache_for_user_ids,
)
from foms.core.order_doc import editing, execute_order_mutation, lock_order_row, read_doc
from foms.services.audit_message_display import describe_order_action
from foms.services.datetime_kst import now_utc_naive
from foms.services.notifications.drawing_factory_request_push import (
    REQUEST_TITLE,
    REQUEST_TYPE,
)
from foms.services.orders.audit_order_context import order_audit_context
from foms.services.orders.drawing_fix_marks import resolve_targets
from foms.services.orders.drawing_fix_requests import (
    INVALID_STAGE,
    MAX_PHOTOS,
    PHOTOS_BAD,
    PHOTOS_TOO_MANY,
    REQUEST_BLOCKED,
    REQUEST_CLOSED,
    REQUEST_EVENT,
    REQUEST_FORBIDDEN,
    REQUEST_NOTE_REQUIRED,
    REQUEST_PHOTOS,
    REQUEST_PICK,
    STAGE_PRODUCTION,
    RequestRefusal,
    add_request,
    can_request_drawing_fix,
    clean_note,
    entry_block,
    find_request,
    forbidden_message,
    numbers_label,
    photo_rows,
    request_id,
    request_message,
)
from foms.services.orders.drawing_gate_followups import (
    invalidate_after_drawing_revision,
)
from foms.services.orders.drawing_revision_files import normalize_revision_files
from foms.services.orders.state_axes import read_main_stage
from models import Notification, NotificationUserState, Order, OrderEvent

logger = logging.getLogger(__name__)

#: 같은 요청이 두 번 와도 한 번만 적게 하는 영수증의 정책 이름.
REQUEST_POLICY_ID = "PRODUCTION_DRAWING_REQUEST"
_UPLOADED = "DRAWING_GATEWAY_FILE_UPLOADED"


@dataclass
class RequestJob:
    """요청 한 번. ``pen`` 은 이 요청이 복사해 둔 펜 그림이라, 저장이 실패하면 지운다."""

    order_id: int
    user: Any
    body: Any
    idem: Optional[str]
    pen: Optional[dict[str, Any]] = field(default=None)
    request: Optional[dict[str, Any]] = field(default=None)

    @property
    def request_id(self) -> str:
        return request_id(self.user.id, self.idem)


@dataclass(frozen=True)
class _Wish:
    """확인을 마친 요청 내용. ``picked`` 는 (도면 번호, 도면) 목록이다."""

    note: str
    photos: list[dict[str, str]]
    note_id: Optional[int]
    picked: list[tuple[Any, dict[str, Any]]]
    at: str

    @property
    def entries(self) -> list[dict[str, Any]]:
        return [entry for _no, entry in self.picked]


@dataclass(frozen=True)
class RequestResult:
    """적은 결과. 같은 요청이 다시 온 것이면 새 알림이 없어 ``notification`` 이 None 이다."""

    order: Order
    request: dict[str, Any]
    entries: list[dict[str, Any]]
    notification: Optional[Notification]


def _actor_name(user: Any) -> str:
    return getattr(user, "name", None) or getattr(user, "username", None) or ""


def _customer(order: Any, sd: dict[str, Any]) -> str:
    name = ((sd.get("parties") or {}).get("customer") or {}).get("name") or ""
    return str(name or getattr(order, "customer_name", None) or "").strip()


def _parse_photos(order_id: int, raw: Any) -> list[dict[str, str]]:
    raw = [] if raw is None else raw
    if not isinstance(raw, list):
        raise RequestRefusal(400, REQUEST_PHOTOS, PHOTOS_BAD)
    if len(raw) > MAX_PHOTOS:
        raise RequestRefusal(400, REQUEST_PHOTOS, PHOTOS_TOO_MANY)
    files, rejects = normalize_revision_files(order_id, raw)
    if rejects:
        raise RequestRefusal(400, REQUEST_PHOTOS, PHOTOS_BAD)
    return photo_rows(files)


def _parse(order_id: int, body: Any) -> tuple[str, list[Any], list[dict[str, str]]]:
    """받은 내용에서 사유, 고른 도면, 사진을 차례로 확인한다. 틀리면 400 ``RequestRefusal``."""
    body = body if isinstance(body, dict) else {}
    note = clean_note(body.get("note"))
    if not note:
        raise RequestRefusal(400, REQUEST_NOTE_REQUIRED)
    targets = body.get("targets")
    if not isinstance(targets, list) or not targets:
        raise RequestRefusal(400, REQUEST_PICK)
    return note, targets, _parse_photos(order_id, body.get("photos"))


def is_open_order(order: Any) -> bool:
    """요청을 받을 수 있는 주문인가. 지운 주문과 ERP 주문이 아닌 것은 없는 주문으로 본다."""
    return (order is not None and order.status != "DELETED" and order.deleted_at is None
            and bool(order.is_erp_order))


def _locked_order(db: Any, order_id: int) -> Order:
    """잠근 주문. 없으면 LookupError, 생산 단계가 아니면 409 ``RequestRefusal``."""
    order = lock_order_row(db, order_id)
    if not is_open_order(order):
        raise LookupError(order_id)
    if read_main_stage(order) != STAGE_PRODUCTION:
        raise RequestRefusal(409, INVALID_STAGE)
    return order


def _record(db: Any, order: Any, user: Any, req: dict[str, Any]) -> Notification:
    """주문 기록, 감사 기록, 알림 줄을 요청과 함께 저장되게 넣는다. 휴대폰 알림은 저장이 끝난 뒤 보낸다."""
    payload = {"request_id": req["id"], "numbers": req["numbers"], "idents": req["targets"], "by_name": req["by_name"],
               "factory": req["factory"], "photos": len(req["photos"])}
    if req.get("pen"):  # 펜 기록을 붙였다는 표시만 남기고 그림 자리는 적지 않는다
        payload["pen"] = 1
    db.add(OrderEvent(order_id=order.id, event_type=REQUEST_EVENT, created_by_user_id=user.id, payload=payload))
    context = order_audit_context(order)
    log_access(describe_order_action(order_id=order.id, action=REQUEST_EVENT, note=numbers_label(req["numbers"]), **context),
               user.id, auto_commit=False, action=REQUEST_EVENT, target_type="order", target_id=int(order.id),
               detail={**payload, **context}, db=db)
    customer = _customer(order, read_doc(order.structured_data))
    notification = Notification(order_id=order.id, notification_type=REQUEST_TYPE, target_team="DRAWING", title=REQUEST_TITLE,
                                message=request_message(int(order.id), customer, req["numbers"], req["note"]),
                                created_by_user_id=user.id, created_by_name=_actor_name(user))
    db.add(notification)
    db.flush()
    # 관리자는 도면팀이어도 받지 않는다. 생산 쪽 알림은 모두 이렇게 보낸다.
    fan_out_new_notification(db, notification, actor_user_id=user.id, skip_admins=True)
    return notification


def _checked_wish(db: Any, job: RequestJob) -> tuple[Order, _Wish]:
    """받은 내용을 확인하고 주문을 잠근 뒤, 이 사람이 그 도면을 고쳐 달라고 할 수 있는지 본다."""
    note, targets, photos = _parse(job.order_id, job.body)
    note_id = parse_note_id(job.body)
    order = _locked_order(db, job.order_id)
    sd = read_doc(order.structured_data)
    picked = resolve_targets(sd, targets)
    at = now_utc_naive().replace(microsecond=0).isoformat() + "Z"
    wish = _Wish(note=note, photos=photos, note_id=note_id, picked=picked, at=at)
    if not can_request_drawing_fix(job.user, order, wish.entries):
        raise RequestRefusal(403, REQUEST_FORBIDDEN, forbidden_message(job.user, sd, wish.entries))
    return order, wish


def _add_to_doc(db: Any, sd: dict[str, Any], job: RequestJob, wish: _Wish) -> None:
    """주문 문서에 요청 한 줄을 넣는다.

    저장 엔진 안에서만 부른다. 같은 요청이 다시 오면 여기까지 오지 않으므로, 제가 막은 도면 때문에
    거절되거나 펜 그림을 두 번 복사하는 일이 없다.
    """
    pen_check = None
    if wish.note_id is not None:
        pen_check = check_pen_note(db, job.order_id, job.user, wish.note_id, wish.entries)
    for entry in wish.entries:
        block = entry_block(sd, entry)
        if block is not None:
            raise RequestRefusal(409, REQUEST_BLOCKED, block["why"])
    name = _actor_name(job.user)
    if pen_check is not None:
        job.pen = copy_note_picture(get_storage(), job.order_id, pen_check[0], pen_check[1], by_name=name, at=wish.at)
    job.request = add_request(sd, wish.picked, rid=job.request_id, note=wish.note, photos=wish.photos,
                              user_id=job.user.id, by_name=name, at=wish.at, pen=job.pen)


def _request_hash(body: Any) -> str:
    text = json.dumps(body if isinstance(body, dict) else {}, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def write_request(db: Any, job: RequestJob) -> RequestResult:
    """요청을 적는다. 저장(commit)과 되돌리기는 부른 쪽이 한다.

    Raises:
        RequestRefusal, FixRefusal: 받을 수 없는 요청. LookupError: 없는 주문. RevisionError: 저장 엔진의 거절.
    """
    order, wish = _checked_wish(db, job)
    order_id = job.order_id

    def _mutate(_sess: Any, locked: list[Order]) -> dict[int, list[str]]:
        with editing(locked[0]) as sd:
            _add_to_doc(db, sd, job, wish)
        return {order_id: [f"ORDER_DETAIL:{order_id}", "ORDERS_INDEX"]}

    result = execute_order_mutation(
        db, actor_user_id=job.user.id, policy_id=REQUEST_POLICY_ID, order_ids=[order_id],
        scope_hash=hashlib.sha256(f"{REQUEST_POLICY_ID}:{order_id}".encode("utf-8")).hexdigest(),
        request_hash=_request_hash(job.body), idempotency_key=job.idem, mutation=_mutate)
    if result.replayed:
        replayed = find_request(read_doc(order.structured_data), job.request_id)
        if replayed is None:  # 받은 적은 있는데 요청 줄이 지워졌다. 빈 요청 대신 창을 다시 열어 달라고 답한다
            raise RequestRefusal(409, REQUEST_CLOSED)
        return RequestResult(order, replayed, wish.entries, None)
    # 같은 도면을 만들던 사람에게 멈추라고 알린다.
    floor_alarm.note(db, "drawing_revising", order_id, job.user, drawing_keys=[entry["key"] for entry in wish.entries])
    return RequestResult(order, job.request, wish.entries, _record(db, order, job.user, job.request))


def drop_copied_pen(job: RequestJob) -> None:
    """저장하지 못한 요청이 복사해 둔 펜 그림을 지운다. 복사한 것이 없으면 저장소를 부르지 않는다."""
    if job.pen:
        discard_copy(get_storage(), job.pen)


def _announce(db: Any, order: Any, user: Any, notification: Notification) -> None:
    """실제로 알림 줄을 받은 사람에게만 휴대폰 알림, 종 숫자, 확인 창을 보낸다."""
    enqueue_push_for_notification(notification.id, db=db)
    recipients = {int(uid) for (uid,) in db.query(NotificationUserState.user_id)
                  .filter(NotificationUserState.notification_id == notification.id)}
    invalidate_badge_cache_for_user_ids(recipients)
    emit_erp_notification_to_users(recipients, {
        "notification_id": notification.id, "order_id": int(order.id), "notification_type": REQUEST_TYPE,
        "title": notification.title, "message": notification.message, "created_by_name": _actor_name(user),
        "customer_name": _customer(order, read_doc(order.structured_data)),
        "interrupt": True,  # 화면 가운데 확인 창으로 띄운다
    })


def tell_drawing_team(db: Any, user: Any, result: RequestResult) -> None:
    """저장이 끝난 뒤 도면팀에 알리고 도면 화면의 저장된 값을 비운다. 다시 온 요청이면 아무것도 하지 않는다."""
    if result.notification is None:
        return
    _announce(db, result.order, user, result.notification)
    invalidate_after_drawing_revision(result.order)


def request_answer(result: RequestResult) -> dict[str, Any]:
    """보낸 화면이 바로 다시 그릴 값. ``block`` 은 도면 카드의 막힌 칸이고, 도면 판과 같은 함수로 만든다."""
    doc = {"structured_data": read_doc(result.order.structured_data)}
    block = next((b for b in (order_block(doc, entry) for entry in result.entries) if b), None)
    return {"request": result.request, "changed": result.notification is not None,
            "keys": [entry["key"] for entry in result.entries],
            "block": {k: block[k] for k in ("kind", "text", "why")} if block else None,
            "mutation_version": int(result.order.mutation_version or 0)}


def _audit_photo(db: Any, order: Order, user: Any, photo: dict[str, str]) -> None:
    """사진 한 장의 감사 기록. 영업 창구에서 올린 것과 같은 행동 이름을 쓴다."""
    context = order_audit_context(order)
    filename = photo["filename"]
    log_access(describe_order_action(order_id=order.id, action=_UPLOADED, note=filename, **context), user.id,
               action=_UPLOADED, target_type="order", target_id=int(order.id),
               detail={"filename": filename, "storage_key": photo["key"], "via": "production_drawing_request", **context}, db=db)


def save_request_photo(db: Any, order: Order, user: Any, upload: Any) -> Optional[dict[str, str]]:
    """요청에 붙일 사진 한 장을 올린다. 그림 파일이 아니거나 저장하지 못하면 None."""
    storage = get_storage()
    if storage.get_file_type(upload.filename) != "image":
        return None
    saved = storage.upload_file(upload, upload.filename, f"orders/{order.id}/drawing_gateway/revisions")
    rows, rejects = [], ["upload"]
    if saved.get("success"):
        rows, rejects = normalize_revision_files(order.id, [{"key": saved.get("key"), "filename": upload.filename}])
    if rejects:
        logger.warning("[DRAWING_REQUEST] photo upload refused order=%s: %s", order.id, rejects)
        return None
    _audit_photo(db, order, user, rows[0])
    return {k: rows[0][k] for k in ("key", "filename", "view_url")}
