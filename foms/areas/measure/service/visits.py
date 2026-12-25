"""실측 '다녀옴' 표시를 저장한다."""

from __future__ import annotations

import copy
import hashlib
import json
import logging
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from foms.areas.measure.schemas.visit_marks import apply_visit_mark, is_visit_marked, visit_entry
from foms.core.cache import DASHBOARD_FAMILY_MEASUREMENT, invalidate_dashboard_families
from foms.services.audit_message_display import describe_order_action
from foms.services.audit_writer import normalize_security_detail
from foms.services.datetime_kst import now_kst
from foms.services.orders.audit_order_context import order_audit_context
from foms.services.orders.revision import RevisionError, execute_order_mutation
from models import Order, OrderEvent, SecurityLog

logger = logging.getLogger(__name__)

MEASUREMENT_VISIT_POLICY_ID = "ERP_EDIT"
MEASUREMENT_VISIT_MARKED = "MEASUREMENT_VISIT_MARKED"
MEASUREMENT_VISIT_UNMARKED = "MEASUREMENT_VISIT_UNMARKED"


@dataclass(frozen=True)
class VisitMark:
    """주문 하나의 어느 날 '다녀옴'을 켜거나 끄는 부탁.

    Attributes:
        expected_versions: 고치는 사람이 보고 있던 주문의 판 번호. 그사이 바뀌었으면 저장하지 않는다.
        idempotency_key: 같은 부탁이 두 번 와도 한 번만 저장하게 하는 열쇠.
    """

    order_id: int
    date_iso: str
    done: bool
    user_id: int | None
    by_name: str
    expected_versions: dict[int, int] | None
    idempotency_key: str | None


@dataclass(frozen=True)
class Saved:
    """답에 담을 값과, 답에 붙일 머리글."""

    data: dict[str, Any]
    headers: dict[str, str]


class VisitNotSavedError(Exception):
    """저장하다 뜻밖의 오류가 나서 되돌렸다. 까닭은 ``__cause__`` 에 있다."""


class _NoVisitChange(Exception):
    """잠금 아래에서 다시 보니 이미 요청 상태였다(경합) — 쓰기 없이 되감고 ``changed:false`` 로 끝낸다."""

    def __init__(self, sd: Any) -> None:
        super().__init__("measurement visit already in requested state")
        self.sd = sd


def mark_visit(db: Session, order: Order, mark: VisitMark) -> Saved:
    """'다녀옴'을 저장한다. 이미 그 상태면 아무것도 쓰지 않는다.

    Raises:
        RevisionError: 판 번호가 어긋났거나 같은 열쇠로 다른 내용을 보냈다. 이미 되돌린 뒤다.
        VisitNotSavedError: 저장하다 오류가 났다. 이미 되돌린 뒤다. 저장 앞뒤로 읽다가 난 오류는 그대로 올라간다.
    """
    versions = mark.expected_versions
    # 저장 함수는 부르기만 해도 판 번호가 오른다. 바뀔 것이 없으면 잠그기 전에 끝낸다.
    # 판 번호가 어긋났을 때는 끝내지 않고 저장 함수로 보내 409 를 받게 한다.
    version_fits = versions is None or order.mutation_version == versions[mark.order_id]
    if version_fits and is_visit_marked(order.structured_data, mark.date_iso) == mark.done:
        return _unchanged(order.structured_data, mark)

    # 잠그기 전에 읽은 값을 비운다. 그대로 두면 그사이 남이 고친 것을 낡은 값으로 덮어쓴다.
    db.expire(order)
    written: dict = {}
    scope_hash, request_hash = _mutation_hashes(mark.order_id, mark.date_iso, mark.done)
    try:
        outcome = execute_order_mutation(
            db,
            actor_user_id=mark.user_id,
            policy_id=MEASUREMENT_VISIT_POLICY_ID,
            order_ids=[mark.order_id],
            expected_versions=versions,
            idempotency_key=mark.idempotency_key,
            scope_hash=scope_hash,
            request_hash=request_hash,
            mutation=lambda session, orders: _change(session, orders[0], mark, written),
        )
        db.commit()
    except _NoVisitChange as same:
        db.rollback()
        return _unchanged(same.sd, mark)
    except RevisionError:
        db.rollback()
        raise
    except Exception as error:
        db.rollback()
        raise VisitNotSavedError from error

    _invalidate_measurement_caches()
    sd, done = (written.get("sd"), mark.done) if not outcome.replayed else _read_again(db, mark)
    data = _visit_data(sd, mark.date_iso, done, changed=True, receipt=outcome.read_receipt_id)
    return Saved(data, dict(outcome.headers))


def _unchanged(sd: Any, mark: VisitMark) -> Saved:
    return Saved(_visit_data(sd, mark.date_iso, mark.done, changed=False, receipt=None), {})


def _read_again(db: Session, mark: VisitMark) -> tuple[Any, bool]:
    """같은 열쇠로 다시 온 부탁. 보낸 값이 아니라 지금 저장된 상태를 돌려준다."""
    db.expire_all()
    order = db.query(Order).filter(Order.id == mark.order_id).first()
    sd = order.structured_data if order else None
    return sd, is_visit_marked(sd, mark.date_iso)


def _change(session: Session, order: Order, mark: VisitMark, written: dict) -> Mapping[int, list[str]]:
    """잠근 주문에서 그 날짜의 표시만 고친다."""
    sd = copy.deepcopy(order.structured_data) if isinstance(order.structured_data, dict) else {}
    changed = apply_visit_mark(
        sd, mark.date_iso, mark.done,
        at_iso=now_kst().isoformat(timespec="seconds"), by_user_id=mark.user_id, by_name=mark.by_name,
    )
    if not changed:
        raise _NoVisitChange(order.structured_data)
    order.structured_data = sd
    flag_modified(order, "structured_data")
    session.add(OrderEvent(
        order_id=order.id,
        event_type=MEASUREMENT_VISIT_MARKED if mark.done else MEASUREMENT_VISIT_UNMARKED,
        payload={"date": mark.date_iso},
        created_by_user_id=mark.user_id,
    ))
    _add_audit(session, order=order, user_id=mark.user_id, date_iso=mark.date_iso, done=mark.done)
    written["sd"] = sd
    return {order.id: [f"ORDER_DETAIL:{order.id}", "ORDERS_INDEX"]}


def _mutation_hashes(order_id: int, date_iso: str, done: bool) -> tuple:
    """(scope_hash, request_hash) — receipt 저장·같은 키 다른 본문 감지용 sha256."""
    scope = hashlib.sha256(
        f"{MEASUREMENT_VISIT_POLICY_ID}:MEASUREMENT_VISIT:{order_id}".encode()
    ).hexdigest()
    body = json.dumps({"date": date_iso, "done": done}, sort_keys=True)
    return scope, hashlib.sha256(body.encode()).hexdigest()


def _visit_data(sd: Any, date_iso: str, done: bool, *, changed: bool, receipt: Any) -> dict:
    entry = visit_entry(sd, date_iso) if done else None
    return {
        "date": date_iso,
        "done": done,
        "at": (entry or {}).get("at"),
        "by_name": (entry or {}).get("by_name"),
        "changed": changed,
        "mutation_receipt": receipt,
    }


def _add_audit(sess: Any, *, order: Order, user_id: Any, date_iso: str, done: bool) -> None:
    """감사행을 본 트랜잭션에 싣는다(업무 변경이 되감기면 감사도 함께 되감긴다)."""
    ctx = order_audit_context(order)
    detail = normalize_security_detail({"date": date_iso, "done": done, **ctx})
    if done:
        message = describe_order_action(
            order_id=order.id, action="ORDER_MEASUREMENT_VISIT_MARKED", note=date_iso, **ctx
        )
        sess.add(SecurityLog(
            user_id=user_id, message=message, action="ORDER_MEASUREMENT_VISIT_MARKED",
            target_type="order", target_id=int(order.id), detail=detail,
        ))
    else:
        message = describe_order_action(
            order_id=order.id, action="ORDER_MEASUREMENT_VISIT_UNMARKED", note=date_iso, **ctx
        )
        sess.add(SecurityLog(
            user_id=user_id, message=message, action="ORDER_MEASUREMENT_VISIT_UNMARKED",
            target_type="order", target_id=int(order.id), detail=detail,
        ))


def _invalidate_measurement_caches() -> None:
    try:
        invalidate_dashboard_families(DASHBOARD_FAMILY_MEASUREMENT)
    except Exception:  # noqa: BLE001 — 담아 둔 화면을 비우지 못해도 저장은 이미 끝났다
        logger.warning("[ORDERS] measurement-visit 캐시 무효화 실패", exc_info=True)
