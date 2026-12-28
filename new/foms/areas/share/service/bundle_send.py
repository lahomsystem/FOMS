"""도면과 계약서를 한 번에 알림톡으로 보낸다."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, Optional

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from foms.areas.share.queries.send import active_order
from foms.areas.share.schemas.token import SnapshotTooLargeError
from foms.areas.share.service.alimtalk_form import (
    AlimtalkContent,
    AlimtalkForm,
    choose_form,
    dispatch,
    fill_form,
    result_fields,
)
from foms.areas.share.service.send_record import claim_send, finish_send
from foms.areas.share.service.snapshot import build_estimate_snapshot
from foms.areas.share.service.token import create_share_token
from foms.core.clock import now_utc_naive
from foms.core.db import db_session
from foms.core.jobs import enqueue_side_effect
from foms.services import kakao_alimtalk as ka
from foms.services.audit_message_display import describe_order_action
from foms.services.auth.partner_scope import is_partner_order
from foms.services.orders.audit_order_context import order_audit_context
from foms.services.orders.drawing_customer_send import resolve_send_phone, send_event_tags
from foms.services.security_log_writer import record_security_log
from models import DomainSideEffectOutbox, Order, OrderEvent, OrderShareToken

logger = logging.getLogger("foms.services.orders.share_bundle_send")

__all__ = [
    "AUTO_EFFECT_TYPE",
    "AUTO_REQUEST_EVENT_TYPE",
    "TRIGGERS",
    "enqueue_auto_bundle_send",
    "error_label",
    "record_failure_after_rollback",
    "send_bundle_alimtalk",
]

#: 보내는 계기. ``manual`` 은 사람이 단추로 보낸 것, 나머지는 자동 · 관리자 확인 발송이다.
TRIGGERS = ("manual", "drawing_transfer", "admin_ask")

#: sidefx 아웃박스 effect_type — 워커 처리기 등록 이름.
AUTO_EFFECT_TYPE = "REGIONAL_AUTO_SHARE"

#: 아웃박스 행이 매달릴 주문 이벤트(source_domain=ORDER_EVENT 는 이벤트 행이 필요하다).
AUTO_REQUEST_EVENT_TYPE = "REGIONAL_AUTO_SHARE_REQUEST"

_ERROR_LABELS = {
    "no_valid_phone": "휴대폰 번호 없음",
    "INVALID_PHONE": "휴대폰 번호 없음",
    "not_configured": "알림톡 설정 없음",
    "snapshot_too_large": "계약서 내용이 너무 큼",
    "send_exception": "보내는 중 오류",
    "unknown_after_crash": "보내는 중 멈춤",
}
_ERROR_FALLBACK = "보내기 실패"

#: 이 파일이 보내는 링크 종류(도면과 계약서를 함께).
_KIND = "bundle"


def error_label(code: Any) -> str:
    """오류 코드의 한글 라벨. 모르는 코드는 '보내기 실패'."""
    return _ERROR_LABELS.get(str(code or "").strip(), _ERROR_FALLBACK)


def _label(code: Optional[str]) -> str:
    """오류 코드의 한글 라벨."""
    return error_label(code)


def _result(ok: bool, status: str, error: Optional[str] = None,
            event_id: Optional[int] = None, *, record_error: bool = False) -> dict[str, Any]:
    out: dict[str, Any] = {"ok": ok, "status": status, "error": error, "event_id": event_id}
    if error:
        out["error_label"] = _label(error)
    if record_error:
        out["record_error"] = True
    return out


def _phone_tail(phone: Optional[str]) -> Optional[str]:
    """실제로 보낸 번호의 끝 네 자리."""
    digits = "".join(ch for ch in str(phone or "") if ch.isdigit())
    return digits[-4:] or None


def _trace_tags(outbox_id: Optional[int], to_phone: Optional[str]) -> dict[str, Any]:
    """이벤트에 남길 대기열 줄 번호와 받는 번호 끝 네 자리. 없는 것은 뺀다."""
    tags: dict[str, Any] = {}
    if outbox_id is not None:
        tags["outbox_id"] = int(outbox_id)
    tail = _phone_tail(to_phone)
    if tail:
        tags["phone_tail"] = tail
    return tags


def _record_early_failure(db, order: Order, *, trigger: str, error: str, outbox_id: Optional[int],
                          to_phone: Optional[str]) -> Optional[int]:
    """벤더 호출 전에 막힌 자동 · 관리자 발송을 실패 이벤트로 남긴다(대시보드 빨간 배지용).

    Returns:
        이벤트 id. 기록이 안 되면 ``None``(예외는 삼키고 로그를 남긴다).
    """
    try:
        payload: dict[str, Any] = {
            "share_id": None, "kind": "bundle", "status": "failed", "error": error,
            "sent_by": None, "auto": {"trigger": trigger},
            **send_event_tags(order.structured_data, {}), **_trace_tags(outbox_id, to_phone),
        }
        event = OrderEvent(order_id=order.id, event_type="SHARE_ALIMTALK", payload=payload,
                           created_by_user_id=None)
        db.add(event)
        db.commit()
        return int(event.id)
    except Exception:  # noqa: BLE001 — 기록 실패가 호출자를 깨면 안 된다
        db.rollback()
        logger.exception("[regional-auto-share] 실패 이벤트 기록 실패 order=%s error=%s", order.id, error)
        return None


def _snapshot_too_large(db, order: Order, trigger: str, outbox_id: Optional[int],
                        to_phone: Optional[str]) -> dict[str, Any]:
    """계약서 스냅샷이 너무 커서 막힘 — 되돌린 뒤 자동 · 관리자 발송이면 실패 이벤트를 남긴다."""
    order_id = int(order.id)
    db.rollback()
    eid = None
    if trigger != "manual":
        eid = record_failure_after_rollback(db, order_id, trigger=trigger, error="snapshot_too_large",
                                            outbox_id=outbox_id, to_phone=to_phone)
    return _result(False, "skipped", "snapshot_too_large", eid)


def record_failure_after_rollback(db, order_id: int, *, trigger: str, error: str,
                                  outbox_id: Optional[int] = None,
                                  to_phone: Optional[str] = None) -> Optional[int]:
    """rollback 뒤 주문을 다시 읽어 실패 이벤트를 남긴다(대시보드에 [다시 보내기] 가 뜨게). 수동 발송이면 안 남긴다."""
    if trigger == "manual":
        return None
    try:
        order = db.get(Order, order_id)
    except Exception:  # noqa: BLE001 — 기록 길이 막혀도 호출자를 깨지 않는다
        db.rollback()
        logger.exception("[regional-auto-share] 실패 기록용 주문 읽기 실패 order=%s", order_id)
        return None
    if order is None:
        return None
    return _record_early_failure(db, order, trigger=trigger, error=error, outbox_id=outbox_id, to_phone=to_phone)


@dataclass(frozen=True)
class _Request:
    """누가 어떤 계기로 부른 보내기인가."""

    db: Any
    actor_user_id: Optional[int]
    trigger: str
    outbox_id: Optional[int]


@dataclass(frozen=True)
class _Sending:
    """확인을 모두 지나 이제 보낼 것."""

    order: Order
    order_id: int
    share: OrderShareToken
    form: AlimtalkForm
    content: AlimtalkContent
    to_phone: str
    context: dict[str, Any]


def send_bundle_alimtalk(order_id: int, *, actor_user_id: Optional[int], trigger: str,
                         session: Optional[Session] = None,
                         outbox_id: Optional[int] = None) -> dict[str, Any]:
    """도면+계약서 알림톡을 보낸다 — 로그인 세션이 없어도 된다.

    공유 링크(``bundle``, 계약서 스냅샷 포함)를 새로 만들고 주문 화면 단추와 같은 알림톡을 한 번 보낸다.
    협력사 주문 · 주문 없음 · 서식 미설정 · 번호 없음은 예외 대신 ``ok=False`` 와 오류 코드로 돌려준다.
    벤더 실패는 ``status='failed'`` 로 이벤트에 남고 ``ok=False`` 다.

    Args:
        order_id: 대상 주문 id.
        actor_user_id: 보낸 사람 user id(자동 발송이면 ``None``).
        trigger: ``manual`` | ``drawing_transfer`` | ``admin_ask``. ``manual`` 이 아니면 이벤트에
            ``auto: {'trigger': ...}`` 가 붙는다.
        session: DB 세션. 생략하면 요청 세션(``db_session``). 워커는 자기 세션을 넘긴다.
        outbox_id: 워커가 부른 경우 아웃박스 행 id(이벤트에 ``outbox_id`` 로 남겨 다시 돌 때 알아본다).

    Returns:
        ``{'ok', 'status': 'sent'|'failed'|'skipped', 'error', 'event_id'}`` 에 실패면 ``error_label``(한글),
        벤더 발송은 됐는데 뒤 기록이 깨졌으면 ``record_error: True`` 가 더해진다(이때 ``ok`` 는 True).
    """
    if trigger not in TRIGGERS:
        raise ValueError(f"unknown trigger {trigger!r}")
    req = _Request(session if session is not None else db_session, actor_user_id, trigger, outbox_id)

    order = active_order(req.db, order_id)
    if order is None:
        return _result(False, "skipped", "order_not_found")
    # 협력사 주문의 고객에게는 협력사가 따로 연락한다.
    if is_partner_order(order):
        return _result(False, "skipped", ka.PARTNER_ORDER_REASON)
    to_phone, _override, phone_err = resolve_send_phone(order.structured_data, {})
    if phone_err:
        return _blocked(req, order, phone_err, None)
    form = choose_form(order, _KIND)
    if form is None:
        return _blocked(req, order, "not_configured", to_phone)
    try:
        sending = _prepare(req, order, form, to_phone)
    except SnapshotTooLargeError:
        return _snapshot_too_large(req.db, order, trigger, outbox_id, to_phone)
    return _send_prepared(req, sending)


def _blocked(req: _Request, order: Order, error: str, to_phone: Optional[str]) -> dict[str, Any]:
    """보내기 전에 막힌 결과. 자동 · 관리자 발송이면 실패 이벤트도 남긴다."""
    event_id = None
    if req.trigger != "manual":
        event_id = _record_early_failure(req.db, order, trigger=req.trigger, error=error,
                                         outbox_id=req.outbox_id, to_phone=to_phone)
    return _result(False, "skipped", error, event_id)


def _prepare(req: _Request, order: Order, form: AlimtalkForm, to_phone: str) -> _Sending:
    """공유 링크를 만들어 감사 기록을 남기고, 알림톡에 채울 값을 만든다.

    Raises:
        SnapshotTooLargeError: 계약서 사본이 너무 클 때.
    """
    share, token = create_share_token(
        req.db, order.id, _KIND, created_by_user_id=req.actor_user_id,
        snapshot=build_estimate_snapshot(order))
    # commit 대신 flush — 관리자 라우트가 잡은 주문 행 잠금을 in_flight 선점 commit 까지 이어 간다.
    # 중간 commit 이 잠금을 풀면 [다시 보내기] 두 번째 요청이 아직 'failed' 를 보고 통과한다.
    req.db.flush()
    context = order_audit_context(order)
    # 감사에는 토큰 원문·URL 을 남기지 않는다(감사 원장에 bearer 자격 축적 금지).
    record_security_log(
        describe_order_action(order_id=order.id, action="SHARE_LINK_CREATED", note=_KIND, **context),
        req.actor_user_id,
        action="SHARE_LINK_CREATED", target_type="order", target_id=int(order.id),
        detail={"share_id": share.id, "kind": _KIND, "expires_at": share.expires_at.isoformat(),
                "trigger": req.trigger, **context},
        auto_commit=False,
        db=req.db,
    )
    content = fill_form(req.db, form, order, kind=_KIND, token=token)
    return _Sending(order, int(order.id), share, form, content, to_phone, context)


def _new_event(req: _Request, sending: _Sending) -> OrderEvent:
    """보내기 전에 넣을 이벤트."""
    order, content = sending.order, sending.content
    payload: dict[str, Any] = {
        "share_id": sending.share.id, "kind": _KIND, "status": "in_flight", "sent_by": req.actor_user_id,
        **send_event_tags(order.structured_data, {}), **content.pair_ids, **content.consult_tags,
        **_trace_tags(req.outbox_id, sending.to_phone),
    }
    if req.trigger != "manual":
        payload["auto"] = {"trigger": req.trigger}
    return OrderEvent(order_id=order.id, event_type="SHARE_ALIMTALK", payload=payload,
                      created_by_user_id=req.actor_user_id)


def _send_prepared(req: _Request, sending: _Sending) -> dict[str, Any]:
    """자리를 먼저 잡고 보낸 뒤 결과를 적는다."""
    event = _new_event(req, sending)
    outbox_row = claim_send(req.db, event)
    if outbox_row is None:
        return _result(False, "skipped", "duplicate_send")
    # 뒤 기록이 깨져 되돌린 뒤에도 상태를 다시 적을 수 있게, 보내기 전에 번호를 잡아 둔다.
    event_id, outbox_row_id = int(event.id), int(outbox_row.id)
    error, message_id = _dispatch_logged(req, sending)
    recorded = _record_result(req, sending, event, outbox_row, error, message_id)
    if not recorded:
        _save_status_only(req.db, event_id, error, sending.form.sender_source, outbox_row_id)
    audited = _audit_sent(req, sending, error)
    return _result(error is None, "sent" if error is None else "failed", error, event_id,
                   record_error=not (recorded and audited))


def _dispatch_logged(req: _Request, sending: _Sending) -> tuple[Optional[str], Optional[str]]:
    """알림톡을 보내고 ``(오류 이름, 메시지 번호)`` 를 돌려준다."""
    try:
        return None, dispatch(sending.form, sending.content, sending.to_phone)
    except Exception as exc:  # noqa: BLE001 — 업체 · 통신 실패는 종류를 가려 결과로 돌려준다
        error = ka._classify_error(exc)
        logger.warning("도면+계약서 알림톡 발송 실패: share_id=%s trigger=%s source=%s error=%s (%s)",
                       sending.share.id, req.trigger, sending.form.sender_source, error, exc)
        return error, None


def _record_result(req: _Request, sending: _Sending, event: OrderEvent,
                   outbox_row: DomainSideEffectOutbox, error: Optional[str],
                   message_id: Optional[str]) -> bool:
    """보낸 결과를 적는다. 이미 보낸 뒤라 실패해도 예외를 올리지 않고 거짓을 돌려준다."""
    try:
        finish_send(req.db, sending.order, event, outbox_row, channel="alimtalk", error=error,
                    result=result_fields(sending.form, event, message_id))
    except Exception:
        req.db.rollback()
        logger.exception("[regional-auto-share] 발송 뒤 기록 실패 order=%s", sending.order_id)
        return False
    return True


def _audit_sent(req: _Request, sending: _Sending, error: Optional[str]) -> bool:
    """보냈다는 감사 기록을 남긴다. 실패해도 보낸 결과는 바꾸지 않고 거짓을 돌려준다."""
    order_id = sending.order_id
    try:
        record_security_log(
            describe_order_action(order_id=order_id, action="SHARE_ALIMTALK_SENT",
                                  note=None if error is None else f"실패: {error}", **sending.context),
            req.actor_user_id,
            action="SHARE_ALIMTALK_SENT", target_type="order", target_id=order_id,
            detail={"share_id": sending.share.id, "kind": _KIND, "sent": error is None, "error": error,
                    "to": ka._mask_phone(sending.to_phone), "trigger": req.trigger,
                    "template": sending.form.name, "sender_source": sending.form.sender_source,
                    **sending.content.pair_ids, **sending.context},
            db=req.db,
        )
    except Exception:
        req.db.rollback()
        logger.exception("[regional-auto-share] 발송 감사 기록 실패 order=%s", order_id)
        return False
    return True


def _save_status_only(db, event_id: int, error: Optional[str], sender_source: Optional[str],
                      outbox_row_id: Optional[int] = None) -> None:
    """뒤 기록이 깨진 뒤, 이벤트의 결과 상태와 아웃박스 DONE 표시만이라도 다시 적는다(실패해도 로그만)."""
    try:
        if outbox_row_id is not None:
            outbox_row = db.get(DomainSideEffectOutbox, outbox_row_id)
            if outbox_row is not None:
                outbox_row.status = "DONE"
                outbox_row.completed_at = now_utc_naive()
        event = db.get(OrderEvent, event_id)
        if event is None:
            return
        event.payload = {**(event.payload or {}), "status": "sent" if error is None else "failed",
                         "error": error, "sender_source": sender_source, "record_error": True}
        flag_modified(event, "payload")
        db.commit()
    except Exception:
        db.rollback()
        logger.exception("[regional-auto-share] 이벤트 상태 재기록 실패 event=%s", event_id)


def auto_dedupe_key(order_id: int, round: int, transfer_marker: str) -> str:
    """주문 · 도면 회차 · 넘기기 표지 단위 중복 막기 열쇠(취소 뒤 다시 넘기면 표지가 달라진다)."""
    return f"regional_auto_share:{order_id}:r{round}:{transfer_marker}"


def enqueue_auto_bundle_send(db, order: Order, *, round: int, transfer_count: int,
                             trigger: str, transfer_marker: str) -> bool:
    """자동 발송 일을 아웃박스에 예약한다 — 커밋은 부르는 쪽이 한다.

    같은 주문 · 회차 · 넘긴 횟수로 이미 예약했으면 아무것도 하지 않고 ``False`` 를 돌려준다.

    Args:
        db: 세션(호출자 소유, 커밋하지 않는다).
        order: 대상 주문.
        round: 도면 회차(``drawing_round_info().round``).
        transfer_count: 이 회차에서 도면을 넘긴 횟수.
        trigger: ``drawing_transfer`` | ``admin_ask`` (``manual`` 은 예약할 일이 아니다).
        transfer_marker: 이번 넘기기를 알아보는 표지(필수). 워커가 보내기 직전 지금 값과 견준다.

    Returns:
        새로 예약했으면 ``True``, 이미 있으면 ``False``.
    """
    if trigger not in TRIGGERS or trigger == "manual":
        raise ValueError(f"unsupported trigger {trigger!r}")
    key = auto_dedupe_key(order.id, round, str(transfer_marker))
    exists = (db.query(DomainSideEffectOutbox.id)
              .filter(DomainSideEffectOutbox.effect_type == AUTO_EFFECT_TYPE,
                      DomainSideEffectOutbox.dedupe_key == key)
              .first())
    if exists is not None:
        return False
    try:
        # 겹쳐 들어온 두 요청이 같은 열쇠를 넣어도 호출자 트랜잭션은 살린다(SAVEPOINT).
        with db.begin_nested():
            event = OrderEvent(
                order_id=order.id, event_type=AUTO_REQUEST_EVENT_TYPE,
                payload={"round": int(round), "transfer_count": int(transfer_count),
                         "trigger": trigger, "transfer_marker": str(transfer_marker)})
            db.add(event)
            db.flush()
            enqueue_side_effect(
                db, source_domain="ORDER_EVENT", source_id=event.id,
                effect_type=AUTO_EFFECT_TYPE,
                payload={"order_id": order.id, "round": int(round),
                         "transfer_count": int(transfer_count), "trigger": trigger,
                         "transfer_marker": str(transfer_marker)},
                dedupe_key=key,
            )
    except IntegrityError:
        return False
    return True
