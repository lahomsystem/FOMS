"""주문 한 건의 알림톡을 한 번만 보낸다."""

from __future__ import annotations

import logging
from typing import Any, Optional

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker  # noqa: FOMS1 — 요청 밖 워커도 쓰고 주문 저장과 따로 커밋해, 바탕의 요청 세션을 못 쓴다

from foms.areas.alimtalk.schemas.template import (
    _korean_dates,
    _node,
    _valid_dates,
    build_dedupe_key,
    build_variables,
    extract_valid_phone,
    normalize_measure_schedule,
)
from foms.areas.alimtalk.service.history import (
    _EVENT_FAILED,
    _RECORDED_SKIP_REASONS,
    _already_sent,
    _record_history,
    _record_skip,
    _resolve_sender_name,
    _write_structured,
)
from foms.areas.alimtalk.service.provider import (
    _classify_error,
    _env,
    _env_flag,
    _mask_phone,
    _solapi_send,
    brand_config,
    is_configured,
    resolve_brand,
    sender_phone,
)
from foms.core.db import engine
from foms.services.auth.partner_scope import is_partner_order, is_partner_sd
from foms.services.sidefx_outbox import enqueue_side_effect
from models import Order, OrderEvent

logger = logging.getLogger("foms.services.kakao_alimtalk")

#: outbox effect_type. dedupe unique 의 첫 축이라 값 변경 = 멱등 이력 단절.
ALIMTALK_EFFECT_TYPE = "ALIMTALK_SEND"

#: outbox one-of FK 매트릭스에서 이 side effect 가 매달리는 도메인.
_SIDEFX_SOURCE_DOMAIN = "ORDER_EVENT"

#: 협력사 주문 — 고객 연락은 협력사 몫이라 우리는 보내지 않는다. 재시도·이력 대상이
#: 아니다(:data:`_RETRYABLE_SEND_ERRORS`·:data:`_RECORDED_SKIP_REASONS` 에 넣지 않는다).
PARTNER_ORDER_REASON = "partner_order"
_session_factory = sessionmaker(bind=engine)


def _is_draft_order(order: Order, sd: dict) -> bool:
    """ERP draft(임시 저장) 주문 여부 — ``Order.erp_draft_filter`` 와 같은 판정."""
    if str(getattr(order, "status", "") or "").upper() == "DRAFT":
        return True
    return bool(_node(sd, "meta").get("draft"))


def _is_deleted_order(order: Order) -> bool:
    """휴지통(soft delete) 주문 여부 — ``Order.not_deleted_filter`` 와 같은 판정.

    수동 API 는 ``Order.active_filter()`` 로 삭제 주문을 이미 404 로 막는다
    (``foms/api/kakao/__init__.py`` ``_load_order``). 자동 경로에는 그 축이 없어서
    휴지통 주문을 저장해도 안내가 나갔다 — 두 경로의 판정을 같게 맞춘다.

    Args:
        order: 판정할 주문.

    Returns:
        ``status == 'DELETED'`` 이거나 ``deleted_at`` 이 채워져 있으면 True.
    """
    if str(getattr(order, "status", "") or "").upper() == "DELETED":
        return True
    return getattr(order, "deleted_at", None) is not None


def _sd_ineligible_reason(sd: dict, *, order_draft: bool = False) -> str | None:
    """order 행과 무관한 sd 축 자격 판정 — 주문 경로·초안 경로의 **공통 정본**.

    판정 순서 = 설정 → (draft) → 일정 → 전화 → 브랜드 프로필. order 축(존재·삭제·draft)은
    호출자가 판정해 ``order_draft`` 플래그로만 넘긴다 — 두 경로가 판정 로직을 두 벌로
    갈라 갖지 않게 하기 위함이다. 일정 판정은 order_id 를 요구하지 않는
    :func:`normalize_measure_schedule` 로 한다(``build_dedupe_key`` 와 같은 조건).

    Args:
        sd: 주문/초안 structured_data.
        order_draft: 호출자가 판정한 'ERP 임시저장 주문' 여부(초안 경로는 항상 False).

    Returns:
        미자격 사유 코드. 자격이면 ``None``.
    """
    # 외부 협력사 주문의 고객에게는 우리가 보내지 않는다(협력사가 따로 연락한다). 설정보다 먼저 본다: 미설정(재시도 대상)으로 떨어지면 워커가 다시 보낸다.
    if is_partner_sd(sd):
        return PARTNER_ORDER_REASON
    if not is_configured(resolve_brand(sd)):
        return "not_configured"
    if order_draft:
        return "not_eligible"
    if normalize_measure_schedule(sd) is None:
        return "not_eligible"
    if extract_valid_phone(sd) is None:
        return "no_valid_phone"
    if brand_config(resolve_brand(sd)) is None:
        return "brand_profile_missing"
    return None


def _ineligible_reason(order: Order | None, sd: dict) -> str | None:
    """발송 미자격 사유 코드를 반환한다(자격이면 ``None``).

    판정 순서 = 존재·삭제 → 설정 → draft → 일정 → 전화 → 브랜드 프로필. diff 비교는 쓰지
    않는다 (draft autosave 가 이전 sd 를 선점하는 함정 회피).

    삭제 주문은 수동 API 와 같은 코드(``order_not_found``)를 돌려준다 — 사용자에게는 "발송
    대상이 아니다"로 같은 뜻이고, 화면 3곳의 사유 문구 맵에 이미 있는 코드다. 이 코드는
    :data:`_RECORDED_SKIP_REASONS` 에 없으므로 이력도 남기지 않고 슬롯도 쓰지 않는다.
    """
    if order is None:
        return "order_not_found"
    if _is_deleted_order(order):
        return "order_not_found"
    # 주문 행의 협력사 칸이 정본이다(sd 표식은 저장 경로에서 빠질 수 있다).
    if is_partner_order(order):
        return PARTNER_ORDER_REASON
    return _sd_ineligible_reason(sd, order_draft=_is_draft_order(order, sd))


def draft_ineligible_reason(sd: dict) -> str | None:
    """order 행이 없는 초안(마법사) sd 의 발송 자격을 판정한다.

    주문 경로와 **같은 정본**(:func:`_sd_ineligible_reason`)을 쓴다 — 초안 화면과 주문
    화면이 같은 sd 에 대해 서로 다른 사유를 말하지 않게 하기 위함이다.
    order 축(존재·삭제·draft·order_id 기반 멱등키)은 초안에 없으므로 판정하지 않는다.

    Args:
        sd: 초안 payload 를 변환한 structured_data.

    Returns:
        ``not_configured`` / ``not_eligible`` / ``no_valid_phone`` /
        ``brand_profile_missing`` 중 하나. 자격이면 ``None``.
    """
    return _sd_ineligible_reason(sd)


def _dispatch(sd: dict) -> tuple[str | None, str | None]:
    """자격을 통과한 주문 sd 로 실제 발송한다.

    Returns:
        ``(message_id, error)`` — 성공이면 error 가 None, 실패면 message_id 가 None.
    """
    phone = extract_valid_phone(sd) or ""
    brand = resolve_brand(sd)
    config = brand_config(brand) or {}
    try:
        message_id = _solapi_send(
            to=phone,
            from_=sender_phone(brand),
            pf_id=config["pf_id"],
            template_id=config["template_id"],
            variables=build_variables(sd),
        )
    except Exception as exc:  # noqa: BLE001 — 벤더 예외는 삼키지 않고 코드로 분류해 이력에 남긴다
        code = _classify_error(exc)
        logger.warning("알림톡 발송 실패 (to=%s, error=%s): %s", _mask_phone(phone), code, exc)
        return None, code
    logger.info("알림톡 발송 성공 (to=%s, message_id=%s)", _mask_phone(phone), message_id)
    return message_id, None


def send_alimtalk_in_session(
    session: Session,
    order: Order,
    *,
    manual_by: Optional[int] = None,
    dedupe_key: Optional[str] = None,
    event_id: Optional[int] = None,
) -> dict:
    """자격 판정·발송·이력을 ``session`` 안에서 수행한다(커밋은 호출자).

    Args:
        session: 호출자 세션(SIDEFX worker 또는 수동 API 세션).
        order: 그 세션에 attach 된 주문.
        manual_by: 수동 발송자 user id(자동이면 None).
        dedupe_key: 이력 멱등키(생략 시 자동 키).
        event_id: 자동 경로 앵커 OrderEvent id.

    Returns:
        ``{'sent': bool, 'error': str | None}``.
    """
    sd = order.structured_data or {}
    key = dedupe_key or build_dedupe_key(int(order.id), sd)
    if _already_sent(order, key, manual=manual_by is not None):
        return {"sent": True, "error": None}
    error = _ineligible_reason(order, sd)
    message_id = None
    if error is None:
        message_id, error = _dispatch(sd)
    _record_history(
        session, order, dedupe_key=key, message_id=message_id,
        error=error, sent_by=manual_by, event_id=event_id,
    )
    return {"sent": error is None, "error": error}


def send_alimtalk(
    order_id: int,
    *,
    manual_by: Optional[int] = None,
    dedupe_key: Optional[str] = None,
    event_id: Optional[int] = None,
) -> dict:
    """주문을 재조회해 자격 판정 → 발송 → 이력 기록까지 한 트랜잭션으로 처리한다.

    Args:
        order_id: 주문 id.
        manual_by: 수동 발송자 user id(자동이면 None — 감사 기록용).
        dedupe_key: 이력에 남길 멱등키(생략 시 자동 키를 재계산).
        event_id: 자동 경로가 선점 단계에서 만든 앵커 OrderEvent id.

    Returns:
        ``{'sent': bool, 'error': str | None}`` — error 는 :func:`_classify_error` 의 분류 코드.
    """
    session = _session_factory()
    try:
        order = session.get(Order, order_id)
        if order is None:
            logger.warning("알림톡 발송 대상 주문 없음 (order_id=%s)", order_id)
            return {"sent": False, "error": "order_not_found"}
        result = send_alimtalk_in_session(
            session, order, manual_by=manual_by,
            dedupe_key=dedupe_key, event_id=event_id,
        )
        session.commit()
        return result
    finally:
        session.close()


def _reserve_dedupe(order_id: int) -> tuple[int, int] | None:
    """자동 발송 슬롯을 선점한다 — 앵커 OrderEvent + outbox 행을 별도 tx 로 insert.

    앵커 이벤트는 발송 **전**에 만들어야 하므로(outbox one-of FK 가 ORDER_EVENT 도메인
    이라 order_event_id 필수) ``ALIMTALK_FAILED(in_flight)`` 로 시작하고 발송 성공 시
    :func:`_record_history` 가 ``ALIMTALK_SENT`` 로 승격한다 — 중간에 프로세스가 죽어도
    '보냈다'고 남지 않는다.

    자격 판정은 **선점 전**에 끝낸다 — 전화번호 불량·브랜드 프로필 미구성으로 못 보낼
    건이 슬롯을 소진하면 원인을 고쳐도 같은 일정이 영구 차단되기 때문이다(:data:
    `_RECORDED_SKIP_REASONS`).

    Returns:
        ``(outbox_id, event_id)``. 미자격이거나 같은 일정으로 이미 보냈으면 ``None``.
    """
    session = _session_factory()
    try:
        order = session.get(Order, order_id)
        sd = (order.structured_data or {}) if order is not None else {}
        reason = _ineligible_reason(order, sd)
        if reason is not None:
            if reason in _RECORDED_SKIP_REASONS:
                _record_skip(session, order, reason)  # 슬롯 미소진 — 원인 해소 후 재시도
                session.commit()
            return None
        dedupe_key = build_dedupe_key(order_id, sd)
        event = OrderEvent(
            order_id=order_id,
            event_type=_EVENT_FAILED,
            payload={"error": "in_flight", "dedupe_key": dedupe_key},
        )
        session.add(event)
        session.flush()  # event.id 확보(outbox one-of FK 참조)
        row = enqueue_side_effect(
            session,
            source_domain=_SIDEFX_SOURCE_DOMAIN,
            source_id=event.id,
            effect_type=ALIMTALK_EFFECT_TYPE,
            payload={"order_id": order_id, "kind": "measure"},
            dedupe_key=dedupe_key,
            provider_idempotency_key=dedupe_key,
        )
        session.commit()
        return row.id, event.id
    except IntegrityError:
        session.rollback()
        logger.info("알림톡 자동 발송 중복 차단 (order_id=%s)", order_id)
        return None
    finally:
        session.close()


def maybe_send_measure_alimtalk(order_id: int) -> None:
    """실측 예약 알림톡 자동 발송 진입점 — 주문 저장 **커밋 후** 호출 전용.

    킬스위치·설정 게이트 → outbox 선점(중복 차단). 실제 Solapi 호출은 SIDEFX
    ``ALIMTALK_SEND`` handler 가 한다. 주문 저장을 막지 않도록 예외는 로그만 남긴다.

    Args:
        order_id: 방금 저장된 주문 id.
    """
    try:
        if not _env_flag("FOMS_ALIMTALK_AUTO_ENABLED") or not is_configured():
            return
        _reserve_dedupe(order_id)
    except Exception:  # 주문 저장 경로 비차단 — 실패는 로그로만 남긴다
        logger.exception("알림톡 자동 발송 처리 실패 (order_id=%s)", order_id)


def send_alimtalk_for_sd(sd: dict, *, sent_by: int | None, dedupe_key: str) -> dict:
    """``Order`` 행 없이 초안 sd 로 실측 예약 안내를 발송한다.

    **DB 를 전혀 만지지 않는다** — 이력 기록·OrderEvent·감사는 호출자 몫이다
    (초안 이력은 ``OrderDraft.send_history`` 에 굳힌다).

    Args:
        sd: 초안 payload 를 변환한 structured_data.
        sent_by: 수동 발송자 user id(추적용).
        dedupe_key: 호출자가 만든 멱등키(:func:`build_draft_dedupe_key`) — 이력에 남길
            값이며 이 함수는 저장하지 않고 로그에만 쓴다.

    Returns:
        ``{'sent': bool, 'error': str | None, 'message_id': str | None}``.
        자격 미달이면 ``_dispatch`` 를 호출하지 않고 사유 코드를 error 로 돌려준다.
    """
    reason = draft_ineligible_reason(sd)
    if reason is not None:
        logger.info(
            "알림톡 초안 발송 미자격 (sent_by=%s, dedupe_key=%s, reason=%s)",
            sent_by, dedupe_key, reason,
        )
        return {"sent": False, "error": reason, "message_id": None}
    message_id, error = _dispatch(sd)
    logger.info(
        "알림톡 초안 발송 결과 (sent_by=%s, dedupe_key=%s, error=%s)",
        sent_by, dedupe_key, error,
    )
    return {"sent": error is None, "error": error, "message_id": message_id}


env = _env
korean_dates = _korean_dates
valid_dates = _valid_dates
classify_error = _classify_error
mask_phone = _mask_phone
is_draft_order = _is_draft_order
is_deleted_order = _is_deleted_order
resolve_sender_name = _resolve_sender_name
write_structured = _write_structured


def open_session() -> Session:
    """보내기 · 이력 쓰기용 새 세션 — :func:`send_alimtalk` 과 같은 세션 공장(:data:`_session_factory`)."""
    return _session_factory()


def send_template(**kwargs: Any) -> str | None:
    """Solapi 알림톡 한 통 — :func:`_solapi_send` 를 부를 때마다 찾아 부른다(시험이 바꿔 끼우는 한 곳 그대로)."""
    return _solapi_send(**kwargs)
