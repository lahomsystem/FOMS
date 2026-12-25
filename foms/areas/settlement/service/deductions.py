"""정산 공제를 넣고 취소한다.

공제는 주문 문서의 `settlement.deductions` 에만 쌓인다. 취소해도 지우지 않고 취소 표시를 붙인다.
주문을 잠근 채로 고치고 주문 버전을 올린다. 저장(commit)은 부른 쪽이 한다.
"""

from __future__ import annotations

import copy
import hashlib
import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, TypedDict

from sqlalchemy.orm import Session, scoped_session

from foms.areas.settlement.queries.deductions import (
    active_user,
    add_event,
    add_security_line,
    lock_active_order,
)
from foms.areas.settlement.schemas import DEPARTMENTS
from foms.areas.settlement.service.order_money import valid_deductions
from foms.core.clock import now_kst, server_now
from foms.core.order_doc import editing, execute_order_mutation, read_doc
from foms.services.orders.erp_policy_constants import ORDER_SETTLEMENT_ALERT_TARGET_STATUSES
from foms.services.sales_commission.calc import COMPLETED_STAGES

if TYPE_CHECKING:
    from models import Order, User

__all__ = [
    "CHARGE_USER_NOT_FOUND_MSG",
    "DEPARTMENT_CODES",
    "DeductionError",
    "SavedDeduction",
    "issue_deduction",
    "void_deduction",
]

#: 공제를 물릴 수 있는 부서 코드.
DEPARTMENT_CODES = tuple(code for code, _name in DEPARTMENTS)
#: 없는 사람 · 그만둔 사람 · 다른 부서 사람에게 모두 같은 글을 쓴다. 번호를 바꿔 보내며 직원을 알아내지 못하게 한다.
CHARGE_USER_NOT_FOUND_MSG = "선택한 사람을 이 부서에서 찾을 수 없어요."
_VOID_REASON_MAX = 500
_LOGGED_REASON_MAX = 50
_CHARGE_KEYS = ("charge_to_user_id", "charge_to_name")


class DeductionError(Exception):
    """화면에 그대로 보여 줄 거절. `status` 는 답에 쓸 HTTP 코드다."""

    def __init__(self, message: str, status: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status = status


class SavedDeduction(TypedDict):
    """넣거나 취소한 공제 한 건, 고친 뒤의 정산 칸, 올라간 주문 버전."""

    deduction: dict[str, Any]
    settlement: dict[str, Any]
    mutation_version: int | None


@dataclass(frozen=True)
class _Kind:
    """넣기와 취소가 서로 다른 점."""

    policy_id: str
    event_type: str
    label: str
    reason_key: str
    payload: Callable[[dict[str, Any]], dict[str, Any]]


def issue_deduction(
    db: Session | scoped_session,
    *,
    order_id: int,
    actor: User,
    data: Mapping[str, Any],
    if_match: str | None = None,
) -> SavedDeduction:
    """공제 한 건을 넣는다. 넣을 수 없으면 `DeductionError`, 버전이 어긋나면 `RevisionError` 가 난다."""
    if actor.team == "CONSTRUCTION":
        raise DeductionError("시공팀은 비용 청구를 등록할 수 없습니다.", 403)
    order = _locked_order(db, order_id)
    if not _takes_deductions(order):
        raise DeductionError("완료·AS 건에만 비용 청구를 등록할 수 있습니다.")
    fields = _clean_fields(db, data)
    created_by = actor.name

    def add_entry(settlement: dict[str, Any]) -> dict[str, Any]:
        entry = {
            "id": _new_id(order_id, settlement["deductions"]),
            "department": fields["department"],
            "amount": fields["amount"],
            "reason": fields["reason"],
            "created_at": server_now().isoformat(),
            "created_by": created_by,
        }
        entry.update({key: fields[key] for key in _CHARGE_KEYS if fields[key] is not None})
        settlement["deductions"].append(entry)
        return entry

    return _change(db, _ISSUE, order_id, actor.id, fields, if_match, add_entry)


def void_deduction(
    db: Session | scoped_session,
    *,
    order_id: int,
    deduction_id: str,
    actor: User,
    reason: Any,
    if_match: str | None = None,
) -> SavedDeduction:
    """공제 한 건에 취소 표시를 붙인다. 오류는 `issue_deduction` 과 같다."""
    reason_text = _clean_void_reason(reason)
    wanted = str(deduction_id or "").strip()
    order = _locked_order(db, order_id)
    _entry_to_void(read_doc(order.structured_data).get("settlement"), wanted)
    actor_id = actor.id
    actor_name = str(actor.name) if actor.name is not None else "Unknown"

    def mark_voided(settlement: dict[str, Any]) -> dict[str, Any]:
        entry = _entry_to_void(settlement, wanted)
        entry.update(
            voided_at=now_kst().isoformat(),
            voided_by=actor_id,
            voided_by_name=actor_name,
            void_reason=reason_text,
        )
        return entry

    request = {"deduction_id": wanted, "reason": reason_text}
    return _change(db, _VOID, order_id, actor_id, request, if_match, mark_voided)


def _change(
    db: Session | scoped_session,
    kind: _Kind,
    order_id: int,
    actor_id: int,
    request: Mapping[str, Any],
    if_match: str | None,
    edit: Callable[[dict[str, Any]], dict[str, Any]],
) -> SavedDeduction:
    """정산 칸을 `edit` 으로 고치고 합계 · 주문 이력 · 보안 기록 · 주문 버전을 함께 맞춘다."""
    saved: dict[str, Any] = {}

    def mutate(session: Session | scoped_session, locked: list[Order]) -> dict[int, list[str]]:
        order = locked[0]
        with editing(order) as doc:
            settlement = _settlement_of(doc)
            entry = edit(settlement)
            doc["settlement"] = settlement
            _refresh_totals(doc)
            saved.update(deduction=copy.deepcopy(entry), settlement=copy.deepcopy(settlement))
        payload = kind.payload(entry)
        add_event(
            session,
            order_id=order_id,
            event_type=kind.event_type,
            payload=payload,
            actor_id=actor_id,
        )
        return {order.id: [f"ORDER_DETAIL:{order.id}", "ORDERS_INDEX"]}

    body = json.dumps(dict(request), sort_keys=True, ensure_ascii=False, default=str)
    outcome = execute_order_mutation(
        db,
        actor_user_id=actor_id,
        policy_id=kind.policy_id,
        order_ids=[order_id],
        expected_versions=_expected_versions(order_id, if_match),
        scope_hash=_sha256(f"{kind.policy_id}:{order_id}"),
        request_hash=_sha256(body),
        mutation=mutate,
    )
    entry = saved["deduction"]
    add_security_line(db, actor_id, _security_message(kind, order_id, entry))
    return {
        "deduction": entry,
        "settlement": saved["settlement"],
        "mutation_version": _saved_version(outcome.body, order_id),
    }


def _locked_order(db: Session | scoped_session, order_id: int) -> Order:
    order = lock_active_order(db, order_id)
    if order is None:
        raise DeductionError("주문을 찾을 수 없습니다.", 404)
    return order


def _takes_deductions(order: Order) -> bool:
    """공제를 넣을 수 있는 주문인지. 상태가 완료 · AS 이거나, 단계가 CS 또는 완료여야 한다."""
    if order.status in ORDER_SETTLEMENT_ALERT_TARGET_STATUSES:
        return True
    return str(order.erp_stage_code or "").strip().upper() in COMPLETED_STAGES


def _clean_fields(db: Session | scoped_session, data: Mapping[str, Any]) -> dict[str, Any]:
    """요청에서 공제 내용을 꺼내 검사한다. 금액은 늘 0 이하로 바꾼다."""
    department = str(data.get("department") or "").strip().upper()
    if department not in DEPARTMENT_CODES:
        raise DeductionError(f"귀속 대상이 올바르지 않습니다. ({', '.join(DEPARTMENT_CODES)})")
    amount = _clean_amount(data.get("amount"))
    reason = str(data.get("reason") or "").strip()
    if not reason:
        raise DeductionError("사유를 입력해주세요.")
    user = _charged_user(db, data.get("charge_to_user_id"), department)
    if department == "SALES" and user is None:
        raise DeductionError("영업 귀속 차감은 사람을 골라야 해요.")
    name = user.name if user is not None else None
    return {
        "department": department,
        "amount": amount,
        "reason": reason,
        "charge_to_user_id": user.id if user is not None else None,
        "charge_to_name": str(name) if name is not None else None,
    }


def _clean_amount(raw: Any) -> int:
    if raw is None:
        raise DeductionError("청구 금액을 입력해주세요.")
    try:
        return -abs(int(raw))
    except (TypeError, ValueError):
        raise DeductionError("청구 금액을 숫자로 입력해주세요.") from None


def _charged_user(db: Session | scoped_session, raw: Any, department: str) -> User | None:
    """공제를 물 사람. 고르지 않았거나 고객이 무는 공제면 None 이다."""
    if raw in (None, "") or department == "CUSTOMER":
        return None
    try:
        user_id = int(raw)
    except (TypeError, ValueError):
        raise DeductionError("귀속 인원이 올바르지 않습니다.") from None
    user = active_user(db, user_id)
    if user is None or (user.team or "").strip().upper() != department:
        raise DeductionError(CHARGE_USER_NOT_FOUND_MSG)
    return user


def _clean_void_reason(raw: Any) -> str:
    text = raw.strip() if isinstance(raw, str) else ""
    if not text:
        raise DeductionError("취소 사유를 적어 주세요.")
    if len(text) > _VOID_REASON_MAX:
        raise DeductionError(f"취소 사유는 {_VOID_REASON_MAX}자까지 적을 수 있어요.")
    return text


def _entry_to_void(settlement: Any, deduction_id: str) -> dict[str, Any]:
    """번호가 같은 공제 가운데 아직 취소하지 않은 첫 건."""
    entries = settlement.get("deductions") if isinstance(settlement, dict) else None
    matches = [
        entry
        for entry in entries or []
        if isinstance(entry, dict) and str(entry.get("id")) == deduction_id
    ]
    if not matches:
        raise DeductionError("차감 기록을 찾을 수 없어요.", 404)
    for entry in matches:
        if not entry.get("voided_at"):
            return entry
    raise DeductionError("이미 취소한 차감이에요.", 409)


def _settlement_of(doc: dict[str, Any]) -> dict[str, Any]:
    """문서의 정산 칸. 없거나 모양이 틀리면 아직 청구한 것이 없는 새 칸을 준다."""
    settlement = doc.get("settlement")
    if not isinstance(settlement, dict):
        return {"status": "PENDING", "base_cost": None, "deductions": [], "final_cost": None}
    if not isinstance(settlement.get("deductions"), list):
        settlement["deductions"] = []
    return settlement


def _refresh_totals(doc: dict[str, Any]) -> None:
    """상태와 최종 비용을 취소하지 않은 공제만으로 다시 맞춘다."""
    settlement = doc["settlement"]
    valid = valid_deductions(doc)
    settlement["status"] = "ISSUE_RAISED" if valid else "PENDING"
    base = settlement.get("base_cost")
    if isinstance(base, int | float) and not isinstance(base, bool):
        amounts = [entry.get("amount") for entry in valid]
        settlement["final_cost"] = base + sum(a for a in amounts if isinstance(a, int | float))


def _new_id(order_id: int, entries: list[Any]) -> str:
    """`DED-주문-밀리초`. 이미 있는 번호면 1씩 올린다."""
    taken = {str(entry.get("id")) for entry in entries if isinstance(entry, dict)}
    stamp = int(server_now().timestamp() * 1000)
    while f"DED-{order_id}-{stamp}" in taken:
        stamp += 1
    return f"DED-{order_id}-{stamp}"


def _expected_versions(order_id: int, if_match: str | None) -> dict[int, int] | None:
    """화면이 보고 있던 주문 버전. 보내지 않았거나 숫자가 아니면 따지지 않는다."""
    text = str(if_match or "").strip().strip('"')
    return {order_id: int(text)} if text.isdigit() else None


def _saved_version(body: Mapping[str, Any] | None, order_id: int) -> int | None:
    for resource in (body or {}).get("resources") or []:
        if resource.get("order_id") == order_id:
            return resource.get("resulting_version")
    return None


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _security_message(kind: _Kind, order_id: int, entry: dict[str, Any]) -> str:
    message = f"주문 #{order_id} {kind.label}: {entry.get('department')}"
    if entry.get("charge_to_name"):
        message += f" {entry['charge_to_name']}({entry.get('charge_to_user_id')})"
    return f"{message} {entry.get('amount')}원 - {entry[kind.reason_key][:_LOGGED_REASON_MAX]}"


def _issued_payload(entry: dict[str, Any]) -> dict[str, Any]:
    payload = {key: entry[key] for key in ("department", "amount", "reason", "created_by")}
    payload["deduction_id"] = entry["id"]
    payload.update({key: entry[key] for key in _CHARGE_KEYS if key in entry})
    return payload


def _voided_payload(entry: dict[str, Any]) -> dict[str, Any]:
    payload = {
        "deduction_id": str(entry.get("id")),
        "amount": entry.get("amount"),
        "department": entry.get("department"),
        "reason": entry["void_reason"],
    }
    if entry.get("charge_to_user_id") is not None:
        payload["charge_to_user_id"] = entry["charge_to_user_id"]
    return payload


_ISSUE = _Kind("FINANCE_MUTATION", "SETTLEMENT_ISSUE_RAISED", "비용 청구", "reason", _issued_payload)
_VOID = _Kind(
    "SALES_COMMISSION_WRITE", "SETTLEMENT_DEDUCTION_VOIDED", "차감 취소", "void_reason", _voided_payload
)
