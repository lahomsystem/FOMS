"""고객과 통화한 것을 주문에 적는다."""

from __future__ import annotations

import copy
import datetime
import hashlib
import json
import logging
from collections.abc import Callable
from typing import Any, List, Mapping, NamedTuple, Optional, Tuple

from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from foms.areas.order_detail.queries.call_log import find_order, resolve_by_name
from foms.areas.order_rules.service.mutation import (
    MutationResult,
    RevisionError,
    execute_order_mutation,
)
from foms.areas.order_rules.service.policy import POLICY_REGISTRY, evaluate_policy
from foms.core.auth import get_user_by_id, log_access
from foms.core.cache import (
    DASHBOARD_FAMILY_MEASUREMENT,
    DASHBOARD_FAMILY_ORDERS,
    invalidate_dashboard_families,
)
from foms.core.db import get_db
from foms.services.audit_message_display import describe_order_action
from foms.services.orders.audit_order_context import order_audit_context
from models import Order, OrderEvent

logger = logging.getLogger("foms.api.orders.call_log")
CALL_RESULTS = ("connected", "no_answer", "callback", "schedule_confirmed")
_CALLS_CAP = 50
_MEMO_MAX = 1000

#: 이벤트 종류 이름과 권한 정책 이름. 저장 영수증에도 같은 정책 이름이 남는다.
CALL_LOGGED_COMMAND = "CALL_LOGGED"
CALL_LOG_POLICY_ID = "ERP_EDIT"


def _parse_payload(
    data: dict,
) -> Tuple[Optional[str], str, Optional[str], Optional[str]]:
    """요청 본문을 읽어 (통화 결과, 메모, 실측일, 오류 글)을 돌려준다.

    오류 글이 있으면 400 이다. 실측일은 YYYY-MM-DD 만 받는다. 세 칸 말고는 읽지 않아
    주문 문서의 다른 칸은 이 길로 바꿀 수 없다.
    """
    result = data.get("result")
    if result not in CALL_RESULTS:
        return None, "", None, "유효하지 않은 통화 결과입니다."
    memo = (data.get("memo") or "")
    if not isinstance(memo, str):
        return None, "", None, "메모 형식이 올바르지 않습니다."
    memo = memo.strip()[:_MEMO_MAX]
    raw_date = (data.get("measurement_date") or "").strip()
    measurement_date: Optional[str] = None
    if raw_date:
        try:
            measurement_date = datetime.date.fromisoformat(raw_date).isoformat()
        except (ValueError, TypeError):
            return None, "", None, "실측일 형식이 올바르지 않습니다 (YYYY-MM-DD)."
    return result, memo, measurement_date, None


def _append_call(sd: dict, result: str, memo: str, user_id: Optional[int], by_name: str) -> dict:
    """sd['calls'] 끝에 통화 한 줄을 더하고 그 줄을 돌려준다. 50줄이 넘으면 오래된 것부터 버린다."""
    calls = sd.get("calls")
    if not isinstance(calls, list):
        calls = []
    calls.append(
        {
            "at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "by": user_id,
            "by_name": by_name,
            "result": result,
            "memo": memo,
        }
    )
    if len(calls) > _CALLS_CAP:
        calls = calls[-_CALLS_CAP:]
    sd["calls"] = calls
    return calls[-1]


def _mutation_hashes(
    order_id: int, result: str, memo: str, measurement_date: Optional[str]
) -> Tuple[str, str]:
    """(범위 해시, 내용 해시). 같은 재요청 열쇠로 다른 내용이 오면 알아채는 데 쓴다."""
    scope = hashlib.sha256(f"{CALL_LOG_POLICY_ID}:{order_id}".encode()).hexdigest()
    request_payload = json.dumps(
        {"result": result, "memo": memo, "measurement_date": measurement_date},
        sort_keys=True,
        ensure_ascii=False,
    )
    return scope, hashlib.sha256(request_payload.encode()).hexdigest()


class _CallWrite(NamedTuple):
    """주문 하나에 적을 통화 한 건."""

    order_id: int
    result: str
    memo: str
    measurement_date: Optional[str]
    user_id: Optional[int]


def log_call_response(
    order_id: int,
    user_id: Optional[int],
    username: Optional[str],
    read_payload: Callable[[], dict],
    read_header: Callable[[str], Optional[str]],
) -> Tuple[dict, int, Mapping[str, str]]:
    """통화 결과를 주문에 적고(실측일이 오면 함께 고친다) (답, 상태 번호, 머리글)을 돌려준다.

    본문은 {result, memo?, measurement_date?}. 머리글 ``If-Match`` 는 그 사이 다른 저장이
    있었는지 보고, ``Idempotency-Key`` 는 같은 요청이 다시 오면 처음 저장을 그대로 답한다.
    """
    db: Session = get_db()

    # 요청을 앞에서 막는 문지기가 꺼진 환경(시험 등)에서도 권한은 여기서 늘 본다.
    decision = evaluate_policy(POLICY_REGISTRY[CALL_LOG_POLICY_ID], get_user_by_id(user_id))
    if not decision.allowed:
        return _denied(decision.reason, decision.code, decision.status)

    result, memo, measurement_date, err = _parse_payload(read_payload())
    if err:
        return {"success": False, "error": err}, 400, {}

    order = find_order(db, order_id)
    if not order:
        return {"success": False, "error": "주문을 찾을 수 없습니다."}, 404, {}

    try:
        expected_versions = _expected_versions(order_id, read_header("If-Match"))
    except ValueError:
        return {"success": False, "error": "If-Match 형식이 올바르지 않습니다."}, 400, {}
    idempotency_key = (read_header("Idempotency-Key") or "").strip() or None

    call = _CallWrite(order_id, result, memo, measurement_date, user_id)
    by_name = resolve_by_name(db, user_id, username)
    captured: dict = {}
    try:
        outcome = _save_call(db, order, call, by_name, expected_versions, idempotency_key, captured)
    except RevisionError as rev:
        db.rollback()
        return {"success": False, "error": str(rev), "code": rev.error_code}, rev.status_code, {}
    except Exception as exc:  # noqa: BLE001 — 저장이 어디서 깨져도 되감고 500 으로 답한다
        db.rollback()
        logger.exception("[ORDERS] call-log 오류: %s", exc)
        return {"success": False, "error": "통화 결과를 저장하지 못했습니다. 잠시 뒤 다시 해 주세요."}, 500, {}

    _refresh_measurement_screens(measurement_date)
    return {"success": True, "data": _saved_data(db, order_id, outcome, captured)}, 200, outcome.headers


def _denied(reason: str, code: str, status: int) -> Tuple[dict, int, Mapping[str, str]]:
    """권한이 없을 때의 답."""
    body = {"success": False, "data": None, "error": reason, "message": reason, "code": code}
    return body, status, {}


def _expected_versions(order_id: int, header: Optional[str]) -> Optional[Mapping[int, int]]:
    """``If-Match`` 머리글의 판 번호. 비었으면 None, 숫자가 아니면 ValueError."""
    raw = (header or "").strip().strip('"')
    return {order_id: int(raw)} if raw else None


def _save_call(
    db: Session,
    order: Order,
    call: _CallWrite,
    by_name: str,
    expected_versions: Optional[Mapping[int, int]],
    idempotency_key: Optional[str],
    captured: dict,
) -> MutationResult:
    """통화 기록 · 이벤트 · 감사 줄을 한 번에 저장하고 커밋한다."""
    scope_hash, request_hash = _mutation_hashes(
        call.order_id, call.result, call.memo, call.measurement_date
    )

    def _mutate(sess: Session, orders: List[Order]) -> Mapping[int, List[str]]:
        """주문 줄을 잠근 채 통화 기록을 더한다. 주문 단계는 건드리지 않는다."""
        return _write_call(sess, orders[0], call, by_name, captured)

    outcome = execute_order_mutation(
        db,
        actor_user_id=call.user_id,
        policy_id=CALL_LOG_POLICY_ID,
        order_ids=[call.order_id],
        expected_versions=expected_versions,
        idempotency_key=idempotency_key,
        scope_hash=scope_hash,
        request_hash=request_hash,
        mutation=_mutate,
    )
    _record_audit(order, call)
    db.commit()
    return outcome


def _write_call(
    sess: Session, o: Order, call: _CallWrite, by_name: str, captured: dict
) -> Mapping[int, List[str]]:
    """주문 문서에 통화 한 줄을 더하고 이벤트를 남긴다. 답에 쓸 값은 captured 에 담는다."""
    sd = copy.deepcopy(o.structured_data) if isinstance(o.structured_data, dict) else {}
    last_call = _append_call(sd, call.result, call.memo, call.user_id, by_name)

    old_meas = ((sd.get("schedule") or {}).get("measurement") or {}).get("date")
    if call.measurement_date:
        _set_measurement_date(sd, call.measurement_date)

    o.structured_data = sd
    flag_modified(o, "structured_data")
    _add_events(sess, o.id, call, old_meas)

    captured["call"] = last_call
    captured["calls_count"] = len(sd["calls"])
    return {o.id: [f"ORDER_DETAIL:{o.id}", "ORDERS_INDEX"]}


def _set_measurement_date(sd: dict, measurement_date: str) -> None:
    """schedule.measurement.date 를 바꾼다. 중간 칸이 없거나 모양이 다르면 새로 만든다."""
    schedule = sd.get("schedule") if isinstance(sd.get("schedule"), dict) else {}
    meas = schedule.get("measurement") if isinstance(schedule.get("measurement"), dict) else {}
    meas["date"] = measurement_date
    schedule["measurement"] = meas
    sd["schedule"] = schedule


def _add_events(sess: Session, order_id: int, call: _CallWrite, old_meas: Any) -> None:
    """통화 이벤트를 남긴다. 실측일이 달라졌으면 날짜 변경 이벤트도 남긴다."""
    payload = {"result": call.result, "memo_len": len(call.memo), "measurement_date": call.measurement_date}
    sess.add(
        OrderEvent(
            order_id=order_id,
            event_type=CALL_LOGGED_COMMAND,
            payload=payload,
            created_by_user_id=call.user_id,
        )
    )
    if call.measurement_date and call.measurement_date != old_meas:
        sess.add(
            OrderEvent(
                order_id=order_id,
                event_type="MEASUREMENT_DATE_CHANGED",
                payload={"from": old_meas, "to": call.measurement_date},
                created_by_user_id=call.user_id,
            )
        )


def _record_audit(order: Order, call: _CallWrite) -> None:
    """감사 줄을 더한다. 커밋은 부른 쪽이 통화 기록과 함께 한다."""
    call_context = order_audit_context(order)
    log_access(
        describe_order_action(order_id=call.order_id, action="ORDER_CALL_LOGGED",
                              note=call.result, **call_context),
        call.user_id,
        auto_commit=False,
        action="ORDER_CALL_LOGGED", target_type="order", target_id=int(call.order_id),
        detail={"result": call.result, **call_context},
    )


def _refresh_measurement_screens(measurement_date: Optional[str]) -> None:
    """실측일을 함께 고쳤으면 실측 화면의 담아 둔 값도 비운다.

    통화 기록 자체는 어느 현황판 값에도 없다. 주문 · 현재 단계 값은 저장이 커밋될 때 이미
    비워진다. 실측일은 단계와 상관없이 실측 패널 · 목록에 들어갈지를 정해 따로 비운다.
    """
    try:
        if measurement_date:
            invalidate_dashboard_families(DASHBOARD_FAMILY_ORDERS, DASHBOARD_FAMILY_MEASUREMENT)
    except Exception as cache_exc:  # noqa: BLE001 — 이미 저장했으니 비우기 실패는 기록만 한다
        logger.warning("[ORDERS] call-log 캐시 무효화 실패: %s", cache_exc, exc_info=True)


def _saved_data(db: Session, order_id: int, outcome: MutationResult, captured: dict) -> dict:
    """성공 답의 data. 같은 요청이 다시 온 것이면 저장된 마지막 통화를 다시 읽어 담는다."""
    if outcome.replayed:
        fresh = find_order(db, order_id)
        calls = (fresh.structured_data or {}).get("calls") or []
        data = {"call": calls[-1] if calls else None, "calls_count": len(calls)}
    else:
        data = {"call": captured["call"], "calls_count": captured["calls_count"]}
    data["mutation_receipt"] = outcome.read_receipt_id
    return data
