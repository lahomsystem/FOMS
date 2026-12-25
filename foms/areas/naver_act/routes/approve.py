"""취소 승인 · 반품 승인 주소."""

from __future__ import annotations

from flask import jsonify, session

from foms.areas.naver.service.link_summary import summarize_link_household
from foms.areas.naver_act.schemas.events import CANCEL_APPROVE_EVENT_TYPE, RETURN_APPROVE_EVENT_TYPE
from foms.areas.naver_desk.service.claim_scope import _link_by_id
from foms.areas.naver_desk.service.state import _fulfillment_state
from foms.core.auth import log_access, login_required, role_required
from foms.core.db import get_db
from foms.services.feature_flags import (
    is_naver_cancel_approve_enabled,
    is_naver_return_approve_enabled,
    is_naver_workbench_enabled,
)
from foms.services.jobs.queue import enqueue_naver_cancel_approve, enqueue_naver_return_approve
from models import OrderEvent

__all__ = ["NEW_VIEWS"]


def _enqueue_claim_approve(link_id: int, *, kind: str):
    """취소·반품 **승인** 두 라우트의 공통 몸통 (T9).

    두 승인은 게이트 이름·감사 action·이벤트 타입만 다르고 나머지가 같다. 한 벌로 두는
    이유는 거부 라우트가 남긴 교훈과 같다 — 갈래를 복사하면 ``base_rev`` 를 enqueue 앞에서
    뽑는 규율이나 큐 장애 503 같은 자리가 한쪽에서만 조용히 낡는다.

    Args:
        link_id: 기준 수집 링크 id(그 링크가 속한 집 전체가 함께 처리된다).
        kind: ``"cancel"`` 또는 ``"return"``.

    Returns:
        Flask 응답 튜플.
    """

    is_cancel = kind == "cancel"
    label = "취소" if is_cancel else "반품"

    # 게이트 둘. 워크벤치 게이트는 화면 자체의 롤백 경로이고, 승인 게이트는 **불가역
    # 환불을 당장 끌 수 있는가**를 코드로 쥔다. 둘 중 하나라도 꺼져 있으면 닫는다.
    # 버튼도 같은 조건으로 렌더한다 — 한쪽만 열면 열린 버튼이 403 을 받는다.
    if not is_naver_workbench_enabled(session.get("user_id")):
        return jsonify({"success": False, "data": None,
                        "error": f"이 화면에서는 {label}을 승인할 수 없습니다."}), 403
    enabled = is_naver_cancel_approve_enabled() if is_cancel else is_naver_return_approve_enabled()
    if not enabled:
        return jsonify({"success": False, "data": None,
                        "error": f"{label} 승인 기능이 아직 켜져 있지 않습니다."}), 403

    db = get_db()
    link = _link_by_id(db, link_id)
    if link is None:
        return jsonify({"success": False, "data": None,
                        "error": f"수집 기록을 찾을 수 없습니다 (link {link_id})."}), 400
    # 기준 지문은 enqueue 앞에서(거부·접수와 같은 이유 — 워커가 뒤집기 전 값이어야 한다).
    base_state = _fulfillment_state(db, link)
    base_rev = base_state["rev"]
    base_err_at = base_state.get("last_error_at", "")
    base_sync_at = base_state.get("sync_at", "")
    # 집 요약도 **보내기 전에** 뽑는다(붙이기와 같은 규율).
    history = summarize_link_household(db, link_id=link_id)

    enqueue = enqueue_naver_cancel_approve if is_cancel else enqueue_naver_return_approve
    if not enqueue(link_id, session.get("user_id")):
        return jsonify({"success": False, "data": None,
                        "error": "작업 큐를 쓸 수 없습니다(REDIS_URL 미설정 또는 큐 장애). "
                                 "지금은 판매자센터에서 처리하세요."}), 503

    # 주문 이력에도 남긴다(거부와 같은 규율). 워크벤치를 안 여는 담당자가 나중에 "이 주문의
    # 돈이 왜 나갔나"를 읽는 자리는 여기뿐이다. 붙어 있는 주문이 없으면 감사 로그만 남는다.
    if link.order_id:
        db.add(OrderEvent(
            order_id=int(link.order_id),
            event_type=(CANCEL_APPROVE_EVENT_TYPE if is_cancel
                        else RETURN_APPROVE_EVENT_TYPE),
            payload={
                "link_id": int(link_id),
                "external_order_no": history.get("external_order_no") or "",
                "product_order_count": int(history.get("product_order_count") or 0),
            },
            created_by_user_id=session.get("user_id"),
        ))
        db.commit()

    log_access(
        f"네이버 {label} 승인 요청 (link {link_id})",
        session.get("user_id"),
        action=("NAVER_INGEST_CANCEL_APPROVE_ENQUEUE" if is_cancel
                else "NAVER_INGEST_RETURN_APPROVE_ONLY_ENQUEUE"),
        target_type=("order" if link.order_id else None),
        target_id=(int(link.order_id) if link.order_id else None),
        detail={"link_id": link_id,
                "external_order_no": history.get("external_order_no") or ""},
    )
    return jsonify({"success": True,
                    "data": {"link_id": link_id, "queued": True, "rev": base_rev,
                             "err_at": base_err_at, "sync_at": base_sync_at},
                    "error": None})


@login_required
@role_required(["ADMIN", "MANAGER"])
def naver_ingest_cancel_approve(link_id: int):
    """구매자가 낸 **취소 요청을 승인**한다 (T9-G1).

    지금까지 화면은 취소 요청을 **알아차리기만** 했다 — "네이버가 아직 취소를 확정하지
    않았습니다"라고 적고, 확정시키는 방법은 판매자센터뿐이었다. 이 라우트가 그 자리를 연다.

    **되돌릴 수 없다.** 승인 시점에 결제 환불이 자동 처리되고, 취소를 **거절**하는 API 는
    존재하지 않는다(철회는 구매자만 한다).

    **권한이 취소처리(``STAFF`` 포함)보다 좁다**(``ADMIN``·``MANAGER``, 사용자 결정
    2026-09-01). 돈이 나가는 판단은 거부와 같은 층에 둔다.

    **ERP 주문은 건드리지 않는다.** 승인은 네이버 축만 움직인다 — 유령 주문을 접는 것은
    기존 폐기 버튼(``/ghost/<order_id>/discard``)이 계속 담당한다. 그쪽 잠금은 이 승인과
    다른 축이다(접수 단계를 지난 주문은 여전히 잠긴다).

    네이버 HTTP 는 WORKER 에서만 나간다(호출 IP 3슬롯 계약).
    """
    return _enqueue_claim_approve(link_id, kind="cancel")


@login_required
@role_required(["ADMIN", "MANAGER"])
def naver_ingest_return_approve(link_id: int):
    """고객이 낸 **반품 요청을 승인**한다 — 접수와 분리된 독립 경로 (T9-G2).

    접수 모달의 ``승인까지 한 번에`` 체크박스(T8-S2)는 *우리가 낸* 반품에만 걸린다.
    **고객이 먼저 낸 반품**은 우리 접수 표식이 없어 그 경로로 못 간다. 그래서 화면이
    고객 반품 앞에서 내주던 불가역 버튼이 ``반품 거부`` 하나뿐이었다 — 승인 버튼이 없어
    담당자가 거부를 누르게 되는 구조였다.

    **되돌릴 수 없다.** 승인 시점에 환불이 확정된다.

    감사 action 을 접수+승인과 **일부러 갈라 둔다**(``..._APPROVE_ONLY_...``) — 원장에서
    "접수하면서 승인한 것"과 "이미 있던 반품을 승인한 것"이 구분돼야 한다.

    네이버 HTTP 는 WORKER 에서만 나간다(호출 IP 3슬롯 계약).
    """
    return _enqueue_claim_approve(link_id, kind="return")


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "admin.naver_ingest_cancel_approve": naver_ingest_cancel_approve,
    "admin.naver_ingest_return_approve": naver_ingest_return_approve,
}
