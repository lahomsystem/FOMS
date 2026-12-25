"""실패한 줄과 반품을 보낼 수 있는 줄을 가린다."""

from __future__ import annotations

from typing import Any

from foms.areas.naver.service.claim_state import return_sendable
from foms.areas.naver.service.link_state import household_key
from foms.areas.naver.service.link_summary import summarize_snapshot
from foms.areas.naver.service.place_order import failure_action
from foms.areas.naver.service.run_view import _dispatch_time_text
from foms.areas.naver_desk.queries.work_links import _failed_links
from foms.areas.naver_desk.schemas.labels import FULFILLMENT_ACTION_LABELS
from models import ExternalOrderLink


def _failure_rows(db) -> list[dict[str, Any]]:
    """마지막 실행에서 실패한 집을 한 집에 한 줄씩, 최근에 받아 온 순서로 준다.

    실패 사유는 연결 줄의 ``triage_state['fulfillment']['last_error']`` 에 있다. 성공하면 지워진다.
    한 집의 상품주문 세 건이 같은 까닭으로 실패해도 한 줄이다.
    """
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    for link in _failed_links(db):
        state = (link.triage_state or {}).get("fulfillment") or {}
        reason = str(state.get("last_error") or "").strip()
        if not reason:
            continue
        # 다시 시도와 '확인함'이 한 번에 처리하는 범위와 똑같이 묶는다. ``group_key`` 칸으로 묶으면 나눠 배송하는
        # 두 집이 한 줄로 붙어, 한 번 눌러도 한 집만 처리된다.
        key = f"{(link.external_order_no or '').strip()}|{household_key(link)}"
        if key in seen:
            # 취소 · 반품이 거절된 사유는 다른 실패에 가려지면 안 된다. 가려지면 방금 누른 일의 사유가 안 보이고,
            # 남은 줄의 다시 시도 단추가 그 집에 발주확인이나 발송처리를 보낸다.
            if str(state.get("last_error_action") or "").strip().lower() not in ("cancel", "return"):
                continue
            rows = [row for row in rows if row["_key"] != key]
        seen.add(key)
        rows.append({"_key": key, **_failure_row(link, state, reason)})
    _mark_return_sendable(db, rows)
    return rows


def _failure_row(link: ExternalOrderLink, state: dict[str, Any], reason: str) -> dict[str, Any]:
    """실패한 연결 줄 하나를 화면에 보일 값으로 바꾼다.

    Args:
        link: 실패한 연결 줄.
        state: 그 줄의 ``triage_state['fulfillment']``.
        reason: 빈칸을 뗀 실패 사유.
    """
    summary = summarize_snapshot(link.raw_snapshot)
    # 어느 일이 실패했는지는 '확인함'이 지울 줄을 고를 때와 같은 함수로 읽는다. 모르는 일이면 발주확인으로 본다.
    action = failure_action(link)
    action = action if action in FULFILLMENT_ACTION_LABELS else "confirm"
    return {
        "link_id": link.id,
        "customer_name": summary["customer_name"] or link.external_id,
        "external_order_no": link.external_order_no or "",
        "reason": reason,
        "action": action,
        "action_label": FULFILLMENT_ACTION_LABELS[action],
        # 취소 · 반품은 사유를 다시 골라야 하므로 단추 하나로 다시 보낼 수 없다. 여기서 참이 되면
        # 취소하려던 집에 되돌릴 수 없는 발주확인이 나간다.
        "retryable": action in ("confirm", "dispatch"),
        "at": _dispatch_time_text(state.get("last_error_at")),
    }


def _mark_return_sendable(db, rows: list[dict[str, Any]]) -> None:
    """실패 줄마다 아직 반품 접수를 보내지 않은 상품주문 수를 ``return_sendable_count`` 로 달아 준다.

    반품 접수에 실패한 상품주문에는 반품 기록이 없고 실패 사유만 남는다. '확인함'을 누르면 그 하나뿐인 흔적이
    사라지므로, 화면은 이 수가 남아 있는 동안 '확인함'을 막는다.

    보낼 수 있는지는 :func:`return_sendable` 로 본다. 우리 기록만 보고 세면 판매자센터에서 손으로 끝낸 집까지 계속 막힌다.

    Args:
        db: DB 세션.
        rows: :func:`_failure_rows` 가 만든 줄. 그 자리에서 고친다.
    """

    for row in rows:
        row["return_sendable_count"] = 0
    order_nos = sorted({row["external_order_no"] for row in rows if row["external_order_no"]})
    if not order_nos:
        return
    siblings = (
        db.query(ExternalOrderLink)
        .filter(ExternalOrderLink.channel == "NAVER",
                ExternalOrderLink.external_order_no.in_(order_nos))
        .all()
    )
    counts: dict[str, int] = {}
    for sibling in siblings:
        if not return_sendable(sibling):
            continue
        # 키는 :func:`_failure_rows` 와 글자까지 같아야 한다. 다르면 수가 엉뚱한 줄에 붙어 막아야 할 집을 안 막는다.
        key = f"{(sibling.external_order_no or '').strip()}|{household_key(sibling)}"
        counts[key] = counts.get(key, 0) + 1
    for row in rows:
        row["return_sendable_count"] = counts.get(row["_key"], 0)
