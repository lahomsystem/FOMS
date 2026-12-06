"""도면+계약서 알림톡을 로그인 세션 없이 보내는 길 — 지방 주문 자동 발송과 관리자 확인 발송.

주문 화면 [도면+계약서 발송] 단추(``POST /api/share/create`` → ``POST /api/share/send-alimtalk``)가 하는 일을
``session``·``url_for`` 없이 한 번에 한다. 서식 고르기·번호 고르기·선점 기록·발송·결과 기록은
``foms.api.share`` 의 부품을 그대로 쓰므로 단추와 같은 알림톡이 나간다(body 는 빈 값으로 본 것과 같다:
상담 먼저 기본, 쪼개기 없음, 받는 번호 바꾸기 없음).

라우트가 아니지만 ``foms/api`` 에 둔다 — 서비스는 API 를 import 하지 않는 규칙이고, 발신번호 규칙 같은
부품이 ``foms.api.share`` 에 있다(앞선 예 ``share_sms_fallback``).

* :func:`send_bundle_alimtalk` — 지금 보낸다(웹이든 워커든).
* :func:`enqueue_auto_bundle_send` — 도면 넘기기 커밋 뒤에 부를 예약. 워커가 :func:`handle_regional_auto_share` 로 보낸다.

기존 두 라우트(``api_share_create``·``api_share_send_alimtalk``)는 이 몫으로 합치지 않았다 — 행 잠금 순서를
소스 문자열로 지키는 시험과 라우트 응답 코드에 기대는 시험이 많아 라우트 동작을 바꾸지 않는 쪽을 택했다.
설계서: ``docs/specs/2026-12-06-regional-drawing-auto-share_SPEC.md``.
"""

from __future__ import annotations

import logging
import time
from typing import Any, Optional

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from foms.api import share as share_api
from foms.services import kakao_alimtalk as ka
from foms.services import order_share as share_service
from foms.services import share_consult
from foms.services.audit_message_display import describe_order_action
from foms.services.auth.partner_scope import is_partner_order
from foms.services.datetime_kst import now_utc_naive
from foms.services.orders.audit_order_context import order_audit_context
from foms.services.orders.drawing_customer_send import resolve_send_phone, send_event_tags
from foms.services.orders.revision import lock_order_row
from foms.services.sidefx_outbox import enqueue_side_effect
from foms.web.auth import log_access
from models import DomainSideEffectOutbox, Order, OrderEvent

logger = logging.getLogger(__name__)

__all__ = [
    "AUTO_EFFECT_TYPE",
    "AUTO_REQUEST_EVENT_TYPE",
    "TRIGGERS",
    "enqueue_auto_bundle_send",
    "handle_regional_auto_share",
    "send_bundle_alimtalk",
]

#: 보내는 계기. ``manual`` 은 사람이 단추로 보낸 것, 나머지는 자동 · 관리자 확인 발송이다.
TRIGGERS = ("manual", "drawing_transfer", "admin_ask")
#: sidefx 아웃박스 effect_type — 워커 처리기 등록 이름.
AUTO_EFFECT_TYPE = "REGIONAL_AUTO_SHARE"
#: 아웃박스 행이 매달릴 주문 이벤트(source_domain=ORDER_EVENT 는 이벤트 행이 필요하다).
AUTO_REQUEST_EVENT_TYPE = "REGIONAL_AUTO_SHARE_REQUEST"


def _label(code: Optional[str]) -> str:
    """오류 코드의 한글 라벨. 라벨 쪽이 없거나 터지면 코드를 그대로 쓴다."""
    try:
        from foms.services.orders.regional_auto_share import error_label
        return str(error_label(code))
    except Exception:  # noqa: BLE001 — 라벨은 보기용이라 실패해도 코드로 대신한다
        logger.exception("[regional-auto-share] 오류 라벨 실패 code=%s", code)
        return str(code)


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
            **send_event_tags(order.structured_data, {}),
        }
        if outbox_id is not None:
            payload["outbox_id"] = int(outbox_id)
        tail = _phone_tail(to_phone)
        if tail:
            payload["phone_tail"] = tail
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
    db = session if session is not None else db_session

    order = (db.query(Order).filter(Order.id == order_id, Order.active_filter()).one_or_none())
    if order is None:
        return _result(False, "skipped", "order_not_found")
    # PARTNER-02: 협력사 주문 고객에게는 우리가 보내지 않는다(협력사가 따로 연락 — 2026-10-08 결정).
    if is_partner_order(order):
        return _result(False, "skipped", ka.PARTNER_ORDER_REASON)

    body: dict[str, Any] = {}
    to_phone, _override, phone_err = resolve_send_phone(order.structured_data, body)
    if phone_err:
        eid = (_record_early_failure(db, order, trigger=trigger, error=phone_err,
                                     outbox_id=outbox_id, to_phone=None)
               if trigger != "manual" else None)
        return _result(False, "skipped", phone_err, eid)

    brand = ka.resolve_brand(order.structured_data or {})
    pf_id = ka._env(f"SOLAPI_PF_ID_{brand}")
    kind = "bundle"
    use_consult = bool(share_consult.consult_template_id(brand))
    use_both = (not use_consult) and bool(share_api._both_template_id(brand))
    if use_consult:
        template_id = share_consult.consult_template_id(brand)
    elif use_both:
        template_id = share_api._both_template_id(brand)
    else:
        template_id = ka._env(f"SOLAPI_TEMPLATE_SHARE_ID_{brand}")
    from_phone, sender_source = share_api._resolve_sender(order, brand)
    if not (pf_id and template_id and from_phone):
        eid = (_record_early_failure(db, order, trigger=trigger, error="not_configured",
                                     outbox_id=outbox_id, to_phone=to_phone)
               if trigger != "manual" else None)
        return _result(False, "skipped", "not_configured", eid)

    # --- 공유 링크 발급(api_share_create 와 같은 규칙: bundle = 계약서 스냅샷 동반) ---
    try:
        snapshot = share_service.build_estimate_snapshot(order)
        row, token = share_service.create_share_token(
            db, order.id, kind, created_by_user_id=actor_user_id, snapshot=snapshot)
    except share_service.SnapshotTooLargeError:
        return _snapshot_too_large(db, order, trigger, outbox_id, to_phone)
    # commit 대신 flush — 관리자 라우트가 잡은 주문 행 잠금을 in_flight 선점 commit 까지 이어 간다.
    # 중간 commit 이 잠금을 풀면 [다시 보내기] 두 번째 요청이 아직 'failed' 를 보고 통과한다.
    db.flush()
    context = order_audit_context(order)
    # 감사에는 토큰 원문·URL 을 남기지 않는다(감사 원장에 bearer 자격 축적 금지).
    log_access(
        describe_order_action(order_id=order.id, action="SHARE_LINK_CREATED", note=kind, **context),
        actor_user_id,
        action="SHARE_LINK_CREATED", target_type="order", target_id=int(order.id),
        detail={"share_id": row.id, "kind": kind, "expires_at": row.expires_at.isoformat(),
                "trigger": trigger, **context},
        auto_commit=False,
        db=db,
    )

    pair_ids: dict[str, int] = {}
    consult_tags: dict[str, Any] = {}
    if use_consult:
        code = share_consult.new_code()
        variables = share_api._share_consult_variables(order, kind=kind, code=code, brand=brand)
        consult_tags = {"consult": share_consult.build_consult_record(
            order_id=order.id, code=code, kind=kind, split=False)}
    elif use_both:
        try:
            drawing_row, drawing_token, estimate_row, estimate_token = share_api._issue_pair_tokens(
                order, session=db)
        except share_service.SnapshotTooLargeError:
            return _snapshot_too_large(db, order, trigger, outbox_id, to_phone)
        variables = share_api._share_both_variables(
            order, drawing_token=drawing_token, estimate_token=estimate_token, brand=brand)
        pair_ids = {"drawing_share_id": drawing_row.id, "estimate_share_id": estimate_row.id}
    else:
        variables = share_api._share_alimtalk_variables(order, kind=kind, token=token, brand=brand)

    # --- 선점 insert (단추와 같은 계약 — 벤더 호출 전 commit) ---
    bucket = int(time.time()) // share_api._SMS_BUCKET_SECONDS
    payload: dict[str, Any] = {
        "share_id": row.id, "kind": kind, "status": "in_flight", "sent_by": actor_user_id,
        **send_event_tags(order.structured_data, body), **pair_ids, **consult_tags,
    }
    if trigger != "manual":
        payload["auto"] = {"trigger": trigger}
    if outbox_id is not None:
        payload["outbox_id"] = int(outbox_id)
    tail = _phone_tail(to_phone)
    if tail:
        payload["phone_tail"] = tail
    event = OrderEvent(order_id=order.id, event_type="SHARE_ALIMTALK", payload=payload,
                       created_by_user_id=actor_user_id)
    try:
        db.add(event)
        db.flush()
        outbox_row = enqueue_side_effect(
            db,
            source_domain="ORDER_EVENT",
            source_id=event.id,
            effect_type="SHARE_ALIMTALK",
            # 토큰 원문 미격납(bearer) — 동기 전용, 워커 재발송 금지(단추와 같은 계약).
            payload={"share_id": row.id, "order_id": order.id, "sync_only": True},
            dedupe_key=f"share_alimtalk:{row.id}:{bucket}",
        )
        db.commit()
    except IntegrityError:
        db.rollback()
        return _result(False, "skipped", "duplicate_send")
    event_id = int(event.id)
    outbox_row_id = int(outbox_row.id)  # 뒤 기록이 깨져 rollback 해도 DONE 표시를 되살릴 수 있게 미리 잡는다

    # --- 동기 발송 — 알림톡 실패 시 Solapi failover 가 from_ 번호로 SMS 대체발송(상담 먼저는 끔) ---
    error: Optional[str] = None
    message_id: Optional[str] = None
    try:
        message_id = ka._solapi_send(to=to_phone, from_=from_phone, pf_id=pf_id,
                                     template_id=template_id, variables=variables,
                                     **({"disable_sms": True} if use_consult else {}))
    except Exception as exc:  # 벤더/네트워크 실패 분류 — 조용한 실패 금지
        error = ka._classify_error(exc)
        logger.warning("도면+계약서 알림톡 발송 실패: share_id=%s trigger=%s source=%s error=%s (%s)",
                       row.id, trigger, sender_source, error, exc)

    record_error = False
    try:
        event.payload = {**(event.payload or {}), "status": "sent" if error is None else "failed",
                         "error": error, "sender_source": sender_source}
        if use_consult and message_id:
            event.payload["consult"] = {**event.payload["consult"], "message_id": message_id}
        flag_modified(event, "payload")
        outbox_row.status = "DONE"
        outbox_row.completed_at = now_utc_naive()
        # 발송 흔적(화면 칩) — sd 를 통째로 되쓰므로 바로 앞에서 행을 잠근다(§4.6).
        lock_order_row(db, order.id)
        ka.record_share_history(db, order, kind=kind, channel="alimtalk",
                                share_id=row.id, error=error, sent_by=actor_user_id)
        db.commit()
    except Exception:  # noqa: BLE001 — 벤더 발송은 이미 끝났다. 뒤 기록 실패로 예외를 올리지 않는다
        db.rollback()
        record_error = True
        logger.exception("[regional-auto-share] 발송 뒤 기록 실패 order=%s event=%s", order_id, event_id)
        _save_status_only(db, event_id, error, sender_source, outbox_row_id)

    try:
        log_access(
            describe_order_action(order_id=order_id, action="SHARE_ALIMTALK_SENT",
                                  note=None if error is None else f"실패: {error}", **context),
            actor_user_id,
            action="SHARE_ALIMTALK_SENT", target_type="order", target_id=int(order_id),
            detail={"share_id": row.id, "kind": kind, "sent": error is None, "error": error,
                    "to": ka._mask_phone(to_phone), "trigger": trigger,
                    "template": ("share_consult" if use_consult
                                 else "share_both" if use_both else "share"),
                    "sender_source": sender_source, **pair_ids, **context},
            db=db,
        )
    except Exception:  # noqa: BLE001 — 감사 기록 실패가 발송 결과를 바꾸면 안 된다
        db.rollback()
        record_error = True
        logger.exception("[regional-auto-share] 발송 감사 기록 실패 order=%s", order_id)
    return _result(error is None, "sent" if error is None else "failed", error, event_id,
                   record_error=record_error)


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
    except Exception:  # noqa: BLE001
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


def _notify_failed(session, order_id: int, error_code: str) -> None:
    """관리자에게 못 보냄을 알린다. 알림 쪽이 아직 없거나 터져도 발송 결과는 그대로 둔다."""
    try:
        from foms.services.orders.regional_auto_share import notify_admin_send_failed
    except ImportError:
        logger.warning("[regional-auto-share] notify_admin_send_failed 없음 — 로그만 남김 order=%s error=%s",
                       order_id, error_code)
        return
    try:
        order = session.get(Order, order_id)
        if order is not None:
            notify_admin_send_failed(session, order, error_code)
    except Exception:  # noqa: BLE001 — 알림 실패가 발송 기록을 깨면 안 된다. 로그로 남긴다.
        logger.exception("[regional-auto-share] 관리자 알림 실패 order=%s error=%s", order_id, error_code)


def handle_regional_auto_share(row: DomainSideEffectOutbox) -> None:
    """sidefx 워커 처리기 — ``REGIONAL_AUTO_SHARE`` 행 하나를 보낸다.

    알림톡은 한 번 나가면 되돌릴 수 없으므로 발송 단계의 실패는 재시도하지 않는다(재시도가 고객에게
    같은 알림톡을 두 번 보낼 수 있다). 실패(``ok`` False)와 예외는 모두 관리자 알림으로 알린다.
    """
    session = Session.object_session(row)
    if session is None:
        raise RuntimeError(f"outbox row {row.id} is not attached to a session")
    payload = row.payload if isinstance(row.payload, dict) else {}
    try:
        order_id = int(payload["order_id"])
    except (KeyError, TypeError, ValueError):
        logger.warning("[regional-auto-share] order_id 없음 (id=%s) — 건너뜀", row.id)
        return
    trigger = str(payload.get("trigger") or "drawing_transfer")
    if trigger not in TRIGGERS or trigger == "manual":
        trigger = "drawing_transfer"
    try:
        if _guard_before_send(session, row, order_id, payload):
            return
        result = send_bundle_alimtalk(order_id, actor_user_id=None, trigger=trigger,
                                      session=session, outbox_id=int(row.id))
    except Exception:  # noqa: BLE001 — 발송 도중 예외는 재시도하지 않고 알린다(이중 발송 방지)
        session.rollback()
        logger.exception("[regional-auto-share] 발송 중 예외 order=%s", order_id)
        record_failure_after_rollback(session, order_id, trigger=trigger, error="send_exception",
                                      outbox_id=int(row.id))
        _notify_failed(session, order_id, "send_exception")
        return
    if result.get("record_error") and result["ok"]:
        logger.warning("[regional-auto-share] 보냈으나 기록 실패 order=%s — 관리자 알림 생략", order_id)
        return
    if not result["ok"]:
        logger.warning("[regional-auto-share] 못 보냄 order=%s status=%s error=%s",
                       order_id, result["status"], result["error"])
        _notify_failed(session, order_id, str(result["error"] or "unknown"))


def _own_events(session, order_id: int, outbox_id: int) -> list[OrderEvent]:
    """이 아웃박스 행으로 남긴 SHARE_ALIMTALK 이벤트(주문 이벤트 수가 적어 파이썬에서 거른다)."""
    events = (session.query(OrderEvent)
              .filter(OrderEvent.order_id == order_id, OrderEvent.event_type == "SHARE_ALIMTALK")
              .order_by(OrderEvent.id).all())
    return [e for e in events if isinstance(e.payload, dict) and e.payload.get("outbox_id") == outbox_id]


def _has_sent_bundle(session, order_id: int) -> bool:
    events = (session.query(OrderEvent)
              .filter(OrderEvent.order_id == order_id, OrderEvent.event_type == "SHARE_ALIMTALK").all())
    return any(isinstance(e.payload, dict) and e.payload.get("kind") == "bundle"
               and e.payload.get("status") == "sent" for e in events)


def _marker_changed(order: Order, payload: dict[str, Any]) -> bool:
    """예약할 때 적은 표지가 지금 값과 다른가. 표지 함수가 아직 없으면 확인하지 않는다."""
    booked = payload.get("transfer_marker")
    if booked is None:
        return False
    try:
        from foms.services.orders.regional_auto_share import current_transfer_marker
    except ImportError:
        return False
    return current_transfer_marker(order) != booked


def _guard_before_send(session, row: DomainSideEffectOutbox, order_id: int,
                       payload: dict[str, Any]) -> bool:
    """보내기 직전 다시 확인한다. 보내지 않고 건너뛸 일이면 ``True``.

    건너뛰어도 관리자 실패 알림은 보내지 않는다. 같은 행으로 이미 나갔거나 나가던 중이면
    고객에게 다시 보내지 않는다(나가던 중이던 것은 ``unknown_after_crash`` 실패로 바꾸고 알린다).
    """
    prior = _own_events(session, order_id, int(row.id))
    if any(e.payload.get("status") == "sent" for e in prior):
        logger.info("[regional-auto-share] 이미 보냄 row=%s — 건너뜀", row.id)
        return True
    stuck = [e for e in prior if e.payload.get("status") == "in_flight"]
    if stuck:
        for e in stuck:
            e.payload = {**e.payload, "status": "failed", "error": "unknown_after_crash"}
            flag_modified(e, "payload")
        session.commit()
        logger.error("[regional-auto-share] 발송 중 멈춘 흔적 row=%s order=%s — 다시 보내지 않음",
                     row.id, order_id)
        _notify_failed(session, order_id, "unknown_after_crash")
        return True
    if prior:  # 이 행으로 이미 실패를 남겼다 — 다시 시도하지 않는다
        return True
    from foms.services.orders import regional_auto_share as ras
    order = session.query(Order).filter(Order.id == order_id, Order.active_filter()).one_or_none()
    if (not ras.is_enabled(session) or order is None
            or not bool(getattr(order, "is_regional", False)) or is_partner_order(order)):
        logger.info("[regional-auto-share] 대상 아님·스위치 꺼짐 order=%s — 건너뜀", order_id)
        return True
    if _has_sent_bundle(session, order_id):
        logger.info("[regional-auto-share] 이미 보낸 도면+계약서 있음 order=%s — 건너뜀", order_id)
        return True
    if _marker_changed(order, payload):
        logger.info("[regional-auto-share] 넘기기 표지 바뀜 order=%s — 건너뜀", order_id)
        return True
    return False
