"""주문이 저장될 때 입금이 바뀐 것을 적는다."""

from __future__ import annotations

import logging
from typing import Any

from sqlalchemy import event, inspect as sa_inspect
from sqlalchemy.orm import Session

from foms.areas.order_rules.queries.payment_sync import load_committed_structured_data
from foms.areas.order_rules.service import date_sync
from foms.areas.order_rules.service.display_fields import erp_deposit_amount_from_structured
from foms.core.auth import event_actor_and_source
from foms.services.estimate_service import (
    _extract_discount_amount,
    _extract_free_input_amount,
    _extract_free_input_text,
)
from models import Order, OrderEvent

logger = logging.getLogger("foms.services.order_payment_sync")  # 운영 기록에 남는 이름을 옛것과 같게 둔다

#: 금액이 바뀐 이벤트의 이름. 어느 금액인지는 payload 의 ``field`` 에 적는다.
PAYMENT_CHANGED_EVENT = "PAYMENT_CHANGED"

#: diff 대상 payload ``field`` 값(트랜잭션당 field 별 정확히 1건).
PAYMENT_CHANGED_FIELDS: tuple[str, ...] = (
    "payment.deposit",
    "payment.discount",
    "payment.free_input",
    "payment.cash_receipt",
    "payment.balance_note",
    "payment.deposit_confirmed",
    "payment.balance_confirmed",
)

#: 자유입력 원문과 함께 기록할 파싱 합계 스냅샷 키(단독 diff 대상 아님).
_FREE_INPUT_AMOUNT_KEY = "payment.free_input_amount"

#: 두 번 기록하지 않으려고 ``Session.info`` 에 두는 표시.
_PAYMENT_EVENT_GUARD = "foms_payment_event_in_flush"

#: 트랜잭션 origin 스냅샷 캐시 키(``Session.info``).
_PAYMENT_ORIGIN_STATE = "foms_payment_origin_state"

#: 트랜잭션 단위 pending 이벤트 맵 키(``Session.info``).
_PAYMENT_EVENT_STATE = "foms_payment_event_state"


# --------------------------------------------------------------------------- #
# 값 추출·정규화
# --------------------------------------------------------------------------- #
def _payment_text_value(sd: dict[str, Any], key: str) -> str:
    """``payment`` → 레거시 ``payments`` 폴백으로 문자열 결제 필드를 읽는다.

    레거시 ``payments`` 블록은 값이 ``{"value"/"raw": ...}`` dict 로 들어 있을 수 있어
    클라이언트 resolver(``erpResolveCashReceipt``)와 같은 규칙으로 푼다. 미존재·``None``·
    빈 문자열은 전부 ``""`` 로 동일시한다(허위 변경 차단).

    Args:
        sd: 주문 ``structured_data`` 딕셔너리.
        key: ``cash_receipt`` · ``balance_note`` 등 payment 하위 키.

    Returns:
        정규화된 문자열(없으면 빈 문자열).
    """
    modern = sd.get("payment")
    if isinstance(modern, dict) and key in modern:
        return str(modern.get(key) or "").strip()
    legacy = sd.get("payments")
    if isinstance(legacy, dict):
        entry = legacy.get(key)
        if isinstance(entry, dict):
            return str(entry.get("value") or entry.get("raw") or "").strip()
        if entry not in (None, ""):
            return str(entry).strip()
    return ""


def _payment_bool_value(sd: dict[str, Any], key: str) -> bool:
    """확인 토글(bool)을 ``payment`` → 레거시 ``payments`` 폴백으로 읽는다.

    클라이언트 ``_erpBoolConfirmed`` 와 동일 규칙: ``True``/``1``/``"true"``/``"1"``/
    ``"yes"``/``"on"`` 만 참, 그 외(미존재·``None``·빈 문자열 포함)는 거짓.

    Args:
        sd: 주문 ``structured_data`` 딕셔너리.
        key: ``deposit_confirmed`` · ``balance_confirmed``.

    Returns:
        정규화된 bool.
    """
    raw: Any = None
    for block_key in ("payment", "payments"):
        block = sd.get(block_key)
        if isinstance(block, dict) and key in block:
            raw = block.get(key)
            break
    if raw is True or raw == 1:
        return True
    if isinstance(raw, str):
        return raw.strip().lower() in ("true", "1", "yes", "on")
    return False


def _payment_snapshot(sd: Any) -> dict[str, Any]:
    """감사 대상 금액 필드의 정규화 스냅샷을 만든다.

    금액 3종은 **기존 서버 extractor 를 재사용**한다 — 레거시 ``payments`` 블록·
    ``totals`` 폴백 처리가 이미 그 안에 있어서, 여기서 다시 구현하면 표시 금액과 감사 금액이
    갈린다. 숫자는 ``int`` 로 강제하고 ``None``/미존재는 ``0`` 으로 동일시한다.

    Args:
        sd: 주문 ``structured_data``(dict 가 아니면 빈 dict 로 취급).

    Returns:
        ``{field: 정규화 값}`` 스냅샷(``_FREE_INPUT_AMOUNT_KEY`` 병기 포함).
    """
    # 함수 지역 import: estimate_service·erp_display 는 서로를 지역 import 하는 구조라
    # 모듈 최상위에서 끌어오면 순환 import 가 된다(erp_display 선례와 동일).

    data: dict[str, Any] = sd if isinstance(sd, dict) else {}
    return {
        "payment.deposit": int(erp_deposit_amount_from_structured(data) or 0),
        "payment.discount": int(_extract_discount_amount(data) or 0),
        "payment.free_input": _extract_free_input_text(data),
        _FREE_INPUT_AMOUNT_KEY: int(_extract_free_input_amount(data) or 0),
        "payment.cash_receipt": _payment_text_value(data, "cash_receipt"),
        "payment.balance_note": _payment_text_value(data, "balance_note"),
        "payment.deposit_confirmed": _payment_bool_value(data, "deposit_confirmed"),
        "payment.balance_confirmed": _payment_bool_value(data, "balance_confirmed"),
    }


def _is_draft_structured_data(sd: Any) -> bool:
    """``meta.draft`` 가 truthy 인 draft 주문 스냅샷인지 판정한다.

    Args:
        sd: 주문 ``structured_data``.

    Returns:
        draft 면 True.
    """
    if not isinstance(sd, dict):
        return False
    meta = sd.get("meta")
    return bool(meta.get("draft")) if isinstance(meta, dict) else False


# --------------------------------------------------------------------------- #
# actor·세션 상태
# --------------------------------------------------------------------------- #
def _resolve_event_actor_and_source() -> tuple[int | None, str]:
    """이벤트 기록자(actor)와 쓰기 경로 힌트 — 바탕의 것을 머리말만 바꿔 쓴다."""
    return event_actor_and_source("[PaymentSync]", logger)


def _origin_state(session: Any) -> dict[int, dict[str, Any]]:
    """트랜잭션 최초(origin) payment 스냅샷 캐시를 얻는다.

    한 요청이 여러 번 flush 하면 2번째 flush 부터는 DB 에 이미 중간 값이 들어 있어 "이전 값"이
    중간 상태로 오염된다. 그래서 payment-dirty 를 처음 본 시점의 committed 값만 origin 으로
    고정하고 이후 flush 는 그 origin 과 비교한다. 커밋/롤백 시 비운다.

    Args:
        session: 현재 SQLAlchemy 세션.

    Returns:
        ``{order_id: {"draft": bool, "snapshot": dict}}``.
    """
    state = session.info.get(_PAYMENT_ORIGIN_STATE)
    if not isinstance(state, dict):
        state = {}
        session.info[_PAYMENT_ORIGIN_STATE] = state
    return state


def _pending_event_state(session: Any) -> dict[tuple[int, str], Any]:
    """트랜잭션 동안 ``(주문, field)`` 별 이벤트를 1건으로 합치기 위한 상태 맵.

    Args:
        session: 현재 SQLAlchemy 세션.

    Returns:
        ``{(order_id, field): OrderEvent}``.
    """
    state = session.info.get(_PAYMENT_EVENT_STATE)
    if not isinstance(state, dict):
        state = {}
        session.info[_PAYMENT_EVENT_STATE] = state
    return state


# --------------------------------------------------------------------------- #
# flush 파이프라인
# --------------------------------------------------------------------------- #
def _payment_dirty_orders(session: Any, order_cls: Any) -> list[Any]:
    """이번 flush 에서 ``structured_data`` 가 수정된 **기존** 주문만 고른다.

    생성(``session.new``)은 "이전 값"이 없으므로 대상이 아니다. ``structured_data`` 가
    깨끗한 주문은 배치 SELECT 자체를 유발하지 않는다(hot path 추가 쿼리 0).

    Args:
        session: 현재 flush 중인 세션.
        order_cls: ``Order`` 모델 클래스.

    Returns:
        payment diff 후보 주문 목록.
    """

    candidates: list[Any] = []
    for obj in session.dirty:
        if not isinstance(obj, order_cls) or getattr(obj, "id", None) is None:
            continue
        if obj in session.new:
            continue
        if "structured_data" in sa_inspect(obj).unmodified:
            continue
        candidates.append(obj)
    return candidates


def _event_payload(field: str, before: Any, after: Any, source: str, extra: dict | None) -> dict:
    """``PAYMENT_CHANGED`` payload 를 만든다.

    Args:
        field: :data:`PAYMENT_CHANGED_FIELDS` 중 하나.
        before: 트랜잭션 origin 값.
        after: 현재 값.
        source: 쓰기 경로 힌트(Flask endpoint 또는 ``"system"``).
        extra: 자유입력 파싱 합계 등 병기 키(없으면 None).

    Returns:
        payload 딕셔너리.
    """
    payload: dict[str, Any] = {
        "field": field,
        "from": before,
        "to": after,
        "source": source,
    }
    if extra:
        payload.update(extra)
    return payload


def _apply_field_change(
    session: Any,
    order_id: int,
    field: str,
    before: Any,
    after: Any,
    extra: dict | None = None,
) -> None:
    """field 1개의 변경을 pending 이벤트에 반영한다(생성·갱신·취소).

    같은 트랜잭션에서 이미 이벤트를 만들었으면 새로 추가하지 않고 ``to`` 만 갱신하고,
    값이 origin 으로 되돌아오면 이벤트를 취소한다(경로당 정확히 1건 · 허위 이벤트 0).

    Args:
        session: 현재 flush 중인 세션.
        order_id: 대상 주문 id.
        field: payload ``field`` 값.
        before: 트랜잭션 origin 값.
        after: 현재 값.
        extra: payload 병기 키.

    Returns:
        None.
    """
    state = _pending_event_state(session)
    key = (order_id, field)
    pending = state.get(key)

    if before == after:
        if pending is not None:
            date_sync._discard_pending_event(session, pending)
            state.pop(key, None)
        return

    actor_id, source = _resolve_event_actor_and_source()
    payload = _event_payload(field, before, after, source, extra)
    if pending is None:
        event = OrderEvent(
            order_id=order_id,
            event_type=PAYMENT_CHANGED_EVENT,
            payload=payload,
            created_by_user_id=actor_id,
        )
        session.add(event)
        state[key] = event
        return
    pending.payload = payload


def _diff_and_emit(session: Any, order_id: int, origin: dict[str, Any], current: dict[str, Any]) -> None:
    """origin ↔ 현재 스냅샷을 field 별로 비교해 이벤트를 반영한다.

    Args:
        session: 현재 flush 중인 세션.
        order_id: 대상 주문 id.
        origin: 트랜잭션 origin 스냅샷.
        current: 현재 스냅샷.

    Returns:
        None.
    """
    for field in PAYMENT_CHANGED_FIELDS:
        extra = None
        if field == "payment.free_input":
            # 적은 글 그대로 견준다. "배송비 : 30,000" 같은 글만으로는 얼마가 바뀌었는지 알기 어려워 합계도 함께 적는다.
            extra = {
                "from_amount": origin[_FREE_INPUT_AMOUNT_KEY],
                "to_amount": current[_FREE_INPUT_AMOUNT_KEY],
            }
        _apply_field_change(session, order_id, field, origin[field], current[field], extra)


def _run_payment_sync_flush(session: Any, order_cls: Any) -> None:
    """저장하는 주문의 금액이 바뀌었으면 ``PAYMENT_CHANGED`` 를 남긴다.

    :param session: 지금 flush 하는 세션.
    :param order_cls: ``Order`` 모델. 서로 부르며 꼬이지 않게 밖에서 받는다.
    """
    # 이 안에서 flush 가 또 돌아도 같은 변경을 두 번 기록하지 않게 한다.
    if session.info.get(_PAYMENT_EVENT_GUARD):
        return
    candidates = _payment_dirty_orders(session, order_cls)
    if not candidates:
        return

    origin_state = _origin_state(session)
    missing = [order.id for order in candidates if order.id not in origin_state]
    committed = load_committed_structured_data(session, missing)
    for order_id in missing:
        sd = committed.get(order_id)
        origin_state[order_id] = {
            "draft": _is_draft_structured_data(sd),
            "snapshot": _payment_snapshot(sd),
        }

    session.info[_PAYMENT_EVENT_GUARD] = True
    try:
        for order in candidates:
            origin = origin_state[order.id]
            current_sd = getattr(order, "structured_data", None)
            # 초안의 자동 저장은 남기지 않는다. 등록할 때의 값이 처음 값이다.
            if origin["draft"] or _is_draft_structured_data(current_sd):
                continue
            _diff_and_emit(session, order.id, origin["snapshot"], _payment_snapshot(current_sd))
    finally:
        session.info[_PAYMENT_EVENT_GUARD] = False


def _payment_before_flush(session: Any, flush_context: Any, instances: Any) -> None:
    _run_payment_sync_flush(session, Order)


def _payment_after_commit(session: Any) -> None:
    session.info.pop(_PAYMENT_ORIGIN_STATE, None)
    session.info.pop(_PAYMENT_EVENT_STATE, None)


def _payment_after_soft_rollback(session: Any, previous_transaction: Any) -> None:
    """롤백된 트랜잭션의 처음 값과 이벤트 참조를 버린다. 다음 트랜잭션으로 새어가면 안 된다."""
    session.info.pop(_PAYMENT_ORIGIN_STATE, None)
    session.info.pop(_PAYMENT_EVENT_STATE, None)


def register_payment_sync_listener() -> None:
    """입금이 바뀐 것을 적는 리스너를 건다. 두 번 불러도 한 번만 걸린다.

    ``PAYMENT_CHANGED`` 는 여기서만 남긴다. 저장하는 주소마다 따로 남기지 않는다.
    """
    for name, listener in (
        ("before_flush", _payment_before_flush),
        ("after_soft_rollback", _payment_after_soft_rollback),
        ("after_commit", _payment_after_commit),
    ):
        if not event.contains(Session, name, listener):
            event.listens_for(Session, name)(listener)
