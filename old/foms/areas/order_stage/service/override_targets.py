"""AS 나 지우기처럼 단계가 아닌 곳으로 보내는 경우를 처리한다."""

from __future__ import annotations

import hashlib
import inspect
import json
from typing import Any, Callable, Mapping, Optional

from foms.areas.order_rules.service.cs_complete import complete_order_as_cs
from foms.areas.order_rules.service.items_construction_gate import ITEMS_CONSTRUCTION_OPEN, items_open_body
from foms.areas.order_rules.service.mutation import RevisionError
from foms.areas.order_rules.service.stage_moves import (
    AS_TARGET_TO_AXIS,
    MAIN_PIPELINE_CODES,
    as_overlay_status,
    classify_stage_move,
    current_stage_for_order,
    normalize_override_target,
)
from foms.areas.order_rules.service.state_axes import read_deleted, read_main_stage
from foms.areas.order_stage.service.admin_override import (
    GATE_OVERRIDE_TARGET,
    Answer,
    record_admin_override_event,
)
from foms.areas.order_trash.service.trash_mirror import soft_delete_with_trash_mirror
from foms.services.orders.as_axis_read import read_as_status
from foms.services.orders.as_cycle_service import (
    ASCycleError,
    AS_COMPLETED,
    AS_IN_PROGRESS,
    AS_RECEIVED,
    complete_as_cycle,
    register_as_cycle,
    reopen_as_cycle,
    start_as_cycle,
)

#: 목표 갈래.
KIND_MAIN = "MAIN"
KIND_AS = "AS"
KIND_DELETE = "DELETE"

OVERRIDE_TARGET_MESSAGE = (
    "AS·삭제로 강제 변경하려면 관리자 권한과 사유가 필요합니다."
)

BAD_TARGET_MESSAGE = (
    "메인 파이프라인 단계만 강제 변경할 수 있습니다. (AS·삭제는 관리자 권한이 필요합니다.)"
)

AS_NO_PATH_MESSAGE = (
    "진행 중인 AS 는 접수로 되돌릴 수 없습니다. AS 를 완료한 뒤 다시 접수하세요."
)

IF_MATCH_UNSUPPORTED_MESSAGE = (
    "AS 목표는 아직 If-Match 를 지킬 수 없습니다. If-Match 없이 다시 보내세요."
)
CS_COMPLETE_ADMIN_HINT = "강제 완료는 관리자 권한이 필요합니다."


class OverrideTargetError(Exception):
    """본 단계 밖의 목표(AS · 삭제)로 보내기가 거절됐다. HTTP 상태 번호와 오류 코드를 함께 담는다."""

    def __init__(self, message: str, *, status: int = 400, code: str = "OVERRIDE_TARGET"):
        super().__init__(message)
        self.status = status
        self.code = code

    def response(self) -> Answer:
        """화면에 줄 ``(본문, 상태 번호)``."""
        return _refusal(self.code, str(self), self.status)


def _refusal(code: str, text: str, status: int) -> Answer:
    """거절 답. ``error`` 와 ``message`` 를 둘 다 싣는다."""
    return {"success": False, "code": code, "message": text, "error": text}, status


def classify_override_target(raw: Any) -> tuple[Optional[str], Optional[str]]:
    """``to_stage`` 를 (목표 코드, 갈래) 로 나눈다.

    Args:
        raw: 요청에 온 ``to_stage`` 값 그대로.

    Returns:
        (코드, ``MAIN``/``AS``/``DELETE``). 알 수 없는 목표면 ``(None, None)``.
    """
    code = normalize_override_target(raw)
    if code is None:
        return None, None
    if code in MAIN_PIPELINE_CODES:
        return code, KIND_MAIN
    if code in AS_TARGET_TO_AXIS:
        return code, KIND_AS
    return code, KIND_DELETE


def as_axis_same(order: Any, to_code: Any) -> bool:
    """고른 AS 상태가 지금 AS 상태와 같은지 본다. 같으면 부르는 쪽이 400 으로 답한다.

    본 단계로 견주면 안 된다. 단계가 실측인 AS 접수 건이 '다름'으로 나와 AS 를 한 번 더 연다.

    Args:
        order: 대상 주문.
        to_code: 목표 코드(``AS_RECEIVED``/``AS``/``AS_COMPLETED``).

    Returns:
        지금 AS 상태와 목표가 같으면 True. AS 목표가 아니면 False.
    """
    wanted = AS_TARGET_TO_AXIS.get(str(to_code or "").strip().upper())
    if not wanted:
        return False
    return read_as_status(order) == wanted


def _body_hash(data: Mapping[str, Any]) -> str:
    """요청 본문을 줄인 값. 같은 열쇠로 다른 내용이 왔는지 가릴 때 쓴다."""
    canonical = json.dumps(dict(data or {}), sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _as_scope_hash(order_id: int, to_code: str) -> str:
    """어느 주문을 어떤 AS 상태로 바꾸는 요청인지 줄인 값."""
    return hashlib.sha256(
        f"ADMIN_OVERRIDE_AS:{order_id}:{to_code}".encode("utf-8")
    ).hexdigest()


def _as_commands_accept_expected_version() -> bool:
    """AS 명령 넷이 모두 ``expected_version`` 을 받는지 본다.

    하나라도 못 받으면 판 번호가 온 요청을 거절한다. 번호를 말없이 버리지 않는다.
    """
    return all(
        "expected_version" in inspect.signature(fn).parameters
        for fn in (register_as_cycle, start_as_cycle, complete_as_cycle, reopen_as_cycle)
    )


def _as_plan(current: str, to_code: str, reason: str, from_stage: str) -> list[tuple[Callable, dict]]:
    """지금 AS 상태에서 목표까지 가는 명령을 한두 개 고른다.

    Args:
        current: 지금 AS 상태(``NONE``/``RECEIVED``/``IN_PROGRESS``/``COMPLETED``).
        to_code: 목표 코드(``AS_RECEIVED``/``AS``/``AS_COMPLETED``).
        reason: 관리자가 적은 사유. 명령에 그대로 넘긴다.
        from_stage: 지금 본 단계. 설명 글에만 쓴다.

    Returns:
        차례대로 부를 ``[(함수, 넘길 값), ...]``.

    Raises:
        OverrideTargetError: 이미 그 상태거나(400) 거기로 갈 길이 없을 때(409 ``AS_NO_PATH``).
    """
    register = (register_as_cycle, {"as_content": f"[관리자 강제 단계 변경] {reason}"})
    start = (
        start_as_cycle,
        {"reason": reason, "description": f"관리자 강제 단계 변경({from_stage or '-'}→AS)"},
    )
    complete_any = (complete_as_cycle, {"note": reason, "allow_from": (AS_RECEIVED, AS_IN_PROGRESS)})
    complete = (complete_as_cycle, {"note": reason})
    reopen = (reopen_as_cycle, {"reason": reason})

    if AS_TARGET_TO_AXIS.get(to_code) == current:
        raise OverrideTargetError("현재와 동일한 AS 상태로는 변경할 수 없습니다.", status=400)

    if to_code == "AS_RECEIVED":
        if current == "NONE":
            return [register]
        if current == AS_COMPLETED:
            return [reopen]
        # IN_PROGRESS → 접수 되돌리기는 AS 상태기계에 명령이 없다(권한 문제가 아니다).
        raise OverrideTargetError(AS_NO_PATH_MESSAGE, status=409, code="AS_NO_PATH")
    if to_code == "AS":
        if current == "NONE":
            return [register, start]
        if current == AS_RECEIVED:
            return [start]
        return [reopen, start]
    # AS_COMPLETED
    if current == "NONE":
        return [register, complete_any]
    if current == AS_RECEIVED:
        return [complete_any]
    return [complete]


def apply_as_target(
    db: Any,
    order: Any,
    *,
    to_code: str,
    override: Any,
    expected_version: Optional[int],
    data: Mapping[str, Any],
) -> dict[str, Any]:
    """주문을 고른 AS 상태로 옮긴다. 커밋은 부르는 쪽 몫이다.

    Args:
        db: 활성 DB 세션.
        order: 대상 주문.
        to_code: 목표 코드.
        override: 성립한 :class:`~foms.services.orders.admin_override.AdminOverride`.
        expected_version: If-Match ``mutation_version``(없으면 None).
        data: 요청 본문. 같은 요청이 또 왔는지 가릴 때 쓴다.

    Returns:
        ``{"from", "to", "axis"}`` 변경 요약.

    Raises:
        OverrideTargetError: 이미 그 상태거나, 갈 길이 없거나, 판 번호를 받지 못할 때.
        ASCycleError · RevisionError: AS 명령이나 판 번호가 어긋날 때. 부르는 쪽이 되감고 답으로 바꾼다.
    """
    supports_version = _as_commands_accept_expected_version()
    if expected_version is not None and not supports_version:
        raise OverrideTargetError(
            IF_MATCH_UNSUPPORTED_MESSAGE, status=409, code="IF_MATCH_UNSUPPORTED_TARGET"
        )
    order_id = int(order.id)
    current = read_as_status(order)
    plan = _as_plan(current, to_code, override.reason, read_main_stage(order) or "")
    scope_hash = _as_scope_hash(order_id, to_code)
    request_hash = _body_hash(data)
    for index, (func, kwargs) in enumerate(plan):
        extra = {}
        if supports_version and index == 0 and expected_version is not None:
            extra["expected_version"] = expected_version
        func(
            db,
            order_id=order_id,
            actor_user_id=override.actor_id,
            scope_hash=scope_hash,
            request_hash=request_hash,
            **kwargs,
            **extra,
        )
    return {"from": current, "to": to_code, "axis": KIND_AS}


def apply_delete_target(
    db: Any,
    order: Any,
    *,
    override: Any,
    expected_version: Optional[int],
    bulk: bool = False,
    audit_sink: Optional[Callable[..., Any]] = None,
) -> dict[str, Any]:
    """주문을 지워 휴지통에 넣는다. 커밋은 부르는 쪽 몫이다.

    이미 지운 주문은 404 로 거절한다. ``RevisionError`` 는 그대로 올려 보내고, 되감을지는 부르는 쪽이 정한다.

    ``audit_sink`` 는 감사 줄을 남기는 함수(``foms.core.auth.log_access``)다. ``None`` 이면 감사 줄만
    빠지고 주문 이력의 ``ORDER_SOFT_DELETED`` 는 남는다.
    """
    if read_deleted(order) != "NONE":
        raise OverrideTargetError("주문을 찾을 수 없습니다.", status=404, code="NOT_FOUND")
    before = read_main_stage(order) or str(getattr(order, "status", "") or "")
    soft_delete_with_trash_mirror(
        db,
        order_id=int(order.id),
        actor_user_id=override.actor_id,
        reason=override.reason,
        expected_version=expected_version,
        bulk=bulk,
        audit_sink=audit_sink,
    )
    return {"from": before, "to": "DELETED", "axis": KIND_DELETE}


def run_extended_target(
    db: Any,
    order: Any,
    *,
    kind: str,
    to_code: str,
    override: Any,
    expected_version: Optional[int],
    data: Mapping[str, Any],
    route: str,
    bulk: bool = False,
    audit_sink: Optional[Callable[..., Any]] = None,
) -> dict[str, Any]:
    """주문 한 건을 AS 상태로 옮기거나 지우고, 주문 이력에 ``ADMIN_OVERRIDE_USED`` 를 남긴다.

    Returns:
        ``{"order_id", "from", "to", "axis"}``.
    """
    if kind == KIND_AS:
        summary = apply_as_target(
            db, order, to_code=to_code, override=override,
            expected_version=expected_version, data=data,
        )
    else:
        summary = apply_delete_target(
            db, order, override=override, expected_version=expected_version, bulk=bulk,
            audit_sink=audit_sink,
        )
    record_admin_override_event(
        db,
        order,
        override=override,
        gates=[GATE_OVERRIDE_TARGET],
        route=route,
        axis=summary["axis"],
        from_value=summary["from"],
        to_value=summary["to"],
        bulk=bulk,
    )
    return {"order_id": int(order.id), **summary}


def complete_via_cs(
    db: Any, order: Any, *, user: Any, user_id: Any, data: Mapping[str, Any], override: Any,
    expected_version: Optional[int], route: str, bulk: bool = False,
) -> tuple[Optional[dict[str, Any]], Optional[Answer]]:
    """주문을 CS 완료 서비스로 완료한다. 완료하는 길은 이것 하나다.

    ``admin_override`` 가 없으면 CS 확인에 그대로 걸린다. 시공이 안 끝난 제품이 있으면 본문에
    ``close_remaining_items: true`` 가 있어야 그 제품들을 끝난 것으로 찍고 넘어간다.

    Returns:
        (성공 요약, 거절 답) — 한쪽은 항상 None.
    """
    punched: list = []
    from_stage = read_main_stage(order) or str(getattr(order, "status", "") or "")
    failed = complete_order_as_cs(
        db, order, actor_user=user, actor_user_id=user_id, body=dict(data or {}), idempotency_key=None,
        override=override, punched=punched, expected_version=expected_version,
        close_remaining_items=(data or {}).get("close_remaining_items") is True,
    )
    if failed is not None:
        return None, _explain_refusal(failed, order, override=override, bulk=bulk)
    if override is not None and punched:
        record_admin_override_event(
            db, order, override=override, gates=punched, route=route,
            axis="MAIN", from_value=from_stage, to_value="COMPLETED", bulk=bulk,
        )
    return (
        {"order_id": int(order.id), "from": from_stage, "to": "COMPLETED", "axis": "MAIN",
         "punched": punched},
        None,
    )


def _explain_refusal(failed: Answer, order: Any, *, override: Any, bulk: bool) -> Answer:
    """CS 완료 거절 답을 강제 변경 화면에 맞춘다.

    남은 제품 문지기는 관리자 뚫기로 못 넘으니 권한 안내를 붙이지 않는다. 일괄이면 어느 주문인지
    글 앞에 번호를 단다. 다른 거절은 뚫기를 켜지 않았을 때만 권한 안내를 덧붙인다.
    """
    if _failure_code(failed) == ITEMS_CONSTRUCTION_OPEN:
        return (items_open_body(order, bulk=True), 409) if bulk else failed
    return _with_admin_hint(failed) if override is None else failed


def split_override_targets(
    orders: list, to_code: str, kind: str, *, include_as: bool = False
) -> tuple[list, list[int], list]:
    """여러 건 가운데 이미 그 상태인 주문과 AS 표시가 있는 주문을 골라낸다.

    이미 그 상태인지는 목표에 맞춰 본다. AS 목표는 AS 상태로(:func:`as_axis_same`), 삭제는 지웠는지로,
    나머지는 본 단계로 견준다. 모두 본 단계로 견주면 단계가 실측인 AS 접수 건에 AS 를 한 번 더 연다.

    AS 표시가 있는 주문을 빼는 것은 그 표시가 지워지지 않게 하려는 것이다. AS 목표는 그 표시를
    바꾸는 일이라 ``include_as`` 와 상관없이 늘 넣는다.

    Args:
        orders: 요청 순서대로 정렬된 대상 주문 목록.
        to_code: 정규화된 목표 코드.
        kind: 목표 갈래(``MAIN``/``AS``/``DELETE``).
        include_as: 본 단계 · 삭제 목표에서 AS 표시가 있는 주문도 넣을지.

    Returns:
        (변경 대상, 동일 상태로 건너뛴 id, AS 로 제외한 ``{order_id, status}`` 목록).
    """
    change: list = []
    skipped: list[int] = []
    skipped_as: list[dict[str, Any]] = []
    for order in orders:
        if kind == KIND_AS:
            same = as_axis_same(order, to_code)
        elif kind == KIND_DELETE:
            same = read_deleted(order) != "NONE"
        else:
            same = classify_stage_move(current_stage_for_order(order), to_code) == "same"
        if same:
            skipped.append(int(order.id))
            continue
        overlay = as_overlay_status(order)
        if overlay and not include_as and kind != KIND_AS:
            skipped_as.append({"order_id": int(order.id), "status": overlay})
            continue
        change.append(order)
    return change, skipped, skipped_as


def map_target_exception(exc: Exception) -> Optional[Answer]:
    """AS · 삭제로 옮기다 난 예외를 답으로 바꾼다.

    AS 명령을 쓸 수 없는 상태면 400 이다. 판 번호가 어긋났거나 주문이 없으면 예외가 든 번호를
    그대로 준다. 다른 사람이 먼저 고친 주문은 관리자도 덮어쓰지 못한다.

    Returns:
        ``(본문, 상태 번호)``. 우리가 아는 예외가 아니면 None(호출부가 다시 올린다).
    """
    if isinstance(exc, OverrideTargetError):
        return exc.response()
    if isinstance(exc, ASCycleError):
        return _refusal("AS_COMMAND_REJECTED", str(exc), 400)
    if isinstance(exc, RevisionError):
        return _refusal(exc.error_code, str(exc), exc.status_code)
    return None


def _failure_code(failed: Answer) -> str:
    """거절 답 본문의 ``code``(없으면 빈 글자)."""
    return str(failed[0].get("code") or "")


def _with_admin_hint(failed: Answer) -> Answer:
    """CS 완료 거절 답의 문구 끝에 관리자 권한 안내를 덧붙인다(상태 번호 불변)."""
    body, status = failed
    text = str(body.get("message") or body.get("error") or "").strip()
    joined = f"{text} {CS_COMPLETE_ADMIN_HINT}".strip()
    return {**body, "message": joined, "error": joined}, status
