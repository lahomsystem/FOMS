"""관리자가 막힌 문을 열고 지나갈 때의 답을 만든다."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, Callable, Mapping, Optional

from foms.areas.order_rules.service.stage_moves import (
    AS_OVERLAY_BLOCK_MESSAGE,
    classify_stage_move,
    current_stage_for_order,
)
from foms.areas.order_stage.service.admin_override import GATE_OVERRIDE_TARGET, Answer
from foms.areas.order_stage.service.override_targets import (
    KIND_DELETE,
    KIND_MAIN,
    OVERRIDE_TARGET_MESSAGE,
    OverrideTargetError,
    complete_via_cs,
    map_target_exception,
    run_extended_target,
)
from foms.areas.order_trash.service.trash_mirror import invalidate_trash_caches

logger = logging.getLogger("foms.api.orders.stage_override_admin")  # 운영 기록에 남는 이름을 옛것과 같게 둔다


def parse_if_match(raw: Optional[str]) -> tuple[Optional[int], bool]:
    """``If-Match`` 머리글에서 판 번호를 읽는다.

    Args:
        raw: ``If-Match`` 헤더 원문(따옴표 포함 가능) 또는 None.

    Returns:
        (version, ok) — 헤더가 없으면 (None, True), 형식 오류면 (None, False).
    """
    cleaned = (raw or "").strip().strip('"')
    if not cleaned:
        return None, True
    try:
        return int(cleaned), True
    except ValueError:
        return None, False


#: 사유가 비었을 때의 글. 본 단계로 옮길 때(:func:`foms.areas.order_rules.service.stage_moves.apply_stage_override`)와
#: 같은 글자 · 같은 번호를 쓴다. 어느 쪽으로 옮기든 화면이 똑같이 다뤄야 한다.
REASON_REQUIRED_MESSAGE = "사유를 입력하세요."

#: 이미 그 단계일 때의 글. 여러 건 쪽(:func:`split_override_targets`)과 판정도 글자도 같다.
SAME_STAGE_MESSAGE = "현재와 동일한 단계로는 변경할 수 없습니다."


def _plain_reject(message: str) -> Answer:
    """본 단계로 옮길 때와 같은 모양의 400 거절. ``code`` 가 없어 화면이 다시 보내지 않는다."""
    return {"success": False, "error": message, "message": message}, 400


def reason_missing_response(data: Mapping[str, Any]) -> Optional[Answer]:
    """AS · 삭제 · 완료로 보내는 요청의 빈 사유를 맨 먼저 거른다. 뚫기인지는 보지 않는다.

    AS·삭제 목표는 ``admin_override`` 가 필수라 사유가 이미 보장되지만, ``COMPLETED``
    목표는 뚫기 없이도 들어올 수 있어 사유 검사가 비어 있었다. 검사를 한 자리에 둔다.

    Returns:
        사유가 비면 ``(본문, 400)``, 아니면 None.
    """
    if not str(data.get("reason") or "").strip():
        return _plain_reject(REASON_REQUIRED_MESSAGE)
    return None


def _extended_single_payload(summary: dict[str, Any], *, kind: str, order: Any, reason: str) -> dict[str, Any]:
    """성공한 답의 ``data``. 본 단계로 옮길 때의 답과 같은 이름을 쓴다."""
    mode = (
        classify_stage_move(summary["from"], summary["to"])
        if kind == KIND_MAIN
        else "admin_override"
    )
    return {
        "order_id": summary["order_id"],
        "from": summary["from"],
        "to": summary["to"],
        "mode": mode,
        "reason": reason,
        "status": str(getattr(order, "status", "") or ""),
        "mutation_version": getattr(order, "mutation_version", None),
        "mutation_receipt": None,
        "as_overlay_kept": None,
    }


@dataclass(frozen=True)
class _Ask:
    """AS · 삭제 · 완료로 보내는 요청 하나. 한 건과 여러 건이 함께 쓴다."""

    kind: str
    to_code: str
    override: Any
    data: Mapping[str, Any]
    user: Any
    user_id: Any
    route: str
    #: 삭제 목표의 접근 기록을 남기는 함수(부르는 쪽이 넣어 준다).
    audit_sink: Optional[Callable[..., Any]]
    expected_version: Optional[int] = None
    bulk: bool = False

    @property
    def reason(self) -> str:
        """답에 싣는 사유 — 뚫기가 성립했으면 그 사유, 아니면 본문의 사유."""
        return self.override.reason if self.override is not None else str(self.data.get("reason") or "").strip()


def _refuse_before_run(ask: _Ask) -> Optional[Answer]:
    """사유가 없거나, 관리자 뚫기 없이 AS·삭제로 보내려는 요청을 거른다."""
    blocked = reason_missing_response(ask.data)
    if blocked is not None:
        return blocked
    if ask.to_code != "COMPLETED" and ask.override is None:
        return OverrideTargetError(
            OVERRIDE_TARGET_MESSAGE, status=400, code=GATE_OVERRIDE_TARGET
        ).response()
    return None


def _run_target(db: Any, order: Any, ask: _Ask) -> tuple[Optional[dict[str, Any]], Optional[Answer]]:
    """주문 한 건을 목표로 보낸다. ``(성공 요약, 거절 답)`` 가운데 한쪽은 항상 None 이다."""
    if ask.to_code != "COMPLETED":
        return _run_as_or_delete(db, order, ask)
    summary, failed = complete_via_cs(
        db, order, user=ask.user, user_id=ask.user_id, data=ask.data, override=ask.override,
        expected_version=ask.expected_version, route=ask.route, bulk=ask.bulk,
    )
    if failed is not None and ask.bulk:
        db.rollback()
    return summary, failed


def _run_as_or_delete(db: Any, order: Any, ask: _Ask) -> tuple[Optional[dict[str, Any]], Optional[Answer]]:
    """AS·삭제 목표로 보낸다. 보낼 수 없으면 되감고 거절 답으로 바꾸며, 모르는 예외는 다시 올린다."""
    try:
        return run_extended_target(
            db, order, kind=ask.kind, to_code=ask.to_code, override=ask.override,
            expected_version=ask.expected_version, data=ask.data, route=ask.route, bulk=ask.bulk,
            audit_sink=ask.audit_sink,
        ), None
    except Exception as exc:
        db.rollback()
        mapped = map_target_exception(exc)
        if mapped is None:
            raise
        # 이미 그 상태 · 갈 길이 없음 · 판 번호 어긋남은 답으로 바꾸고, 어느 주문이었는지는 로그에 남긴다.
        logger.warning(
            "일괄 확장 목표 강제 변경 거부: order=%s to=%s" if ask.bulk
            else "확장 목표 강제 변경 거부: order=%s to=%s",
            getattr(order, "id", None), ask.to_code, exc_info=True,
        )
        return None, mapped


def _commit_target(db: Any, kind: str) -> None:
    """커밋하고, 삭제였으면 휴지통 캐시를 비운다."""
    db.commit()
    if kind == KIND_DELETE:
        invalidate_trash_caches("stage_override_delete")


def extended_single_response(
    db: Any,
    order: Any,
    *,
    kind: str,
    to_code: str,
    override: Any,
    expected_version: Optional[int],
    data: Mapping[str, Any],
    user: Any,
    user_id: Any,
    route: str = "orders.stage_override",
    audit_sink: Optional[Callable[..., Any]] = None,
) -> Answer:
    """주문 한 건을 AS · 삭제 · 완료로 보내고 커밋한 뒤 답을 만든다."""
    ask = _Ask(
        kind=kind, to_code=to_code, override=override, data=data, user=user, user_id=user_id,
        route=route, audit_sink=audit_sink, expected_version=expected_version,
    )
    refused = _refuse_before_run(ask)
    if refused is not None:
        return refused
    # 이미 완료된 주문은 뚫기로도 다시 완료하지 않는다. 여러 건 쪽과 같은 판정이다.
    if to_code == "COMPLETED" and classify_stage_move(current_stage_for_order(order), "COMPLETED") == "same":
        return _plain_reject(SAME_STAGE_MESSAGE)
    summary, failed = _run_target(db, order, ask)
    if failed is not None:
        return failed
    _commit_target(db, kind)
    return {
        "success": True,
        "data": _extended_single_payload(summary, kind=kind, order=order, reason=ask.reason),
    }, 200


def extended_bulk_response(
    db: Any, orders: list, *, kind: str, to_code: str, override: Any, data: Mapping[str, Any],
    user: Any, user_id: Any, skipped_same: list[int], not_found: list[int],
    skipped_as: Optional[list] = None, route: str = "orders.bulk_stage_override",
    audit_sink: Optional[Callable[..., Any]] = None, skipped_draft: Optional[list] = None,
    blocked_hold: Optional[list] = None,
) -> Answer:
    """여러 건을 AS · 삭제 · 완료로 보낸다. 한 건이라도 막히면 모두 되감는다."""
    ask = _Ask(
        kind=kind, to_code=to_code, override=override, data=data, user=user, user_id=user_id,
        route=route, audit_sink=audit_sink, bulk=True,
    )
    refused = _refuse_before_run(ask)
    if refused is not None:
        return refused
    results: list[Optional[dict[str, Any]]] = []
    for order in orders:
        summary, failed = _run_target(db, order, ask)
        if failed is not None:
            return failed
        results.append(summary)
    _commit_target(db, kind)
    return {
        "success": True,
        "data": {
            "updated": len(results),
            "to": to_code,
            "reason": ask.reason,
            "results": results,
            "skipped_same": skipped_same,
            "skipped_as": list(skipped_as or []),
            "skipped_draft": list(skipped_draft or []),
            "not_found": not_found,
            "mutation_receipt": None,
            **({"warning": AS_OVERLAY_BLOCK_MESSAGE} if skipped_as else {}),
            **({"blocked_hold": blocked_hold} if blocked_hold else {}),
        },
    }, 200
