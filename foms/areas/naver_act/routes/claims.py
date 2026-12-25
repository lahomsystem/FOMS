"""취소 · 반품 · 반품 거부 주소."""

from __future__ import annotations

from flask import jsonify, request, session

from foms.areas.naver.service.claim_reasons import CANCEL_REASONS, RETURN_REASONS
from foms.areas.naver.service.link_summary import summarize_link_household
from foms.areas.naver.service.return_reject import RETURN_REJECT_REASON_MAX
from foms.areas.naver_act.schemas.events import RETURN_REJECT_EVENT_TYPE
from foms.areas.naver_desk.service.claim_scope import _claim_scope_or_error, _link_by_id
from foms.areas.naver_desk.service.state import _fulfillment_state
from foms.core.auth import log_access, login_required, role_required
from foms.core.db import get_db
from foms.services.feature_flags import is_naver_return_reject_enabled, is_naver_workbench_enabled
from foms.services.jobs.queue import enqueue_naver_cancel, enqueue_naver_return, enqueue_naver_return_reject
from models import OrderEvent

__all__ = ["NEW_VIEWS"]


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def naver_ingest_cancel(link_id: int):
    """판매자 직접취소를 **큐에 넣는다** (스펙 §3.4).

    네이버 HTTP 는 WORKER 에서만 나간다(호출 IP 3슬롯 계약). 사유 코드는 화면 select 를
    믿지 않고 여기서 다시 본다 — 목록 밖 코드는 네이버 400 이고, 되돌릴 수 없는 경로다.

    FOMS 주문은 건드리지 않는다. 네이버 쪽만 취소한다(주문 취소는 주문 화면의 일이다).
    """

    # 취소는 워크벤치에만 있는 기능이다. 게이트를 끄는 것이 이 기능의 롤백 경로이므로
    # 라우트도 함께 닫는다 — 열어 두면 열린 탭·북마크가 게이트를 우회한다.
    if not is_naver_workbench_enabled(session.get("user_id")):
        return jsonify({"success": False, "data": None,
                        "error": "이 화면에서는 취소를 보낼 수 없습니다."}), 403

    payload = request.get_json(silent=True) or {}
    reason = str(payload.get("reason") or "").strip().upper()
    detail = str(payload.get("detail") or "").strip()[:500]
    if reason not in CANCEL_REASONS:
        return jsonify({"success": False, "data": None,
                        "error": "취소 사유를 고르세요."}), 400

    # 기준 지문은 enqueue 앞에서(발주확인·발송처리와 같은 이유).
    db = get_db()
    link = _link_by_id(db, link_id)
    # 일부 선택(NVCLAIM-PARTIAL-01) — **사용자가 고른 것만** 받는다. 자동 동반(본품의
    # 남은 추가구성상품)은 워커의 서비스가 붙인다. 키 부재면 오늘처럼 집 전체다.
    ids, error_response = _claim_scope_or_error(db, link, link_id, payload)
    if error_response is not None:
        return error_response
    base_state = _fulfillment_state(db, link) if link is not None else {}
    base_rev = base_state.get("rev", "")
    base_err_at = base_state.get("last_error_at", "")
    base_sync_at = base_state.get("sync_at", "")

    # 목록이 있을 때만 kwarg 를 붙인다 — 키 부재(집 전체) 경로의 호출 모양은 오늘과 같다.
    scope_kwargs = {"product_order_ids": ids} if ids is not None else {}
    queued = enqueue_naver_cancel(link_id, reason, detail or None, session.get("user_id"),
                                  **scope_kwargs)
    if not queued:
        return jsonify({"success": False, "data": None,
                        "error": "작업 큐를 쓸 수 없습니다(REDIS_URL 미설정 또는 큐 장애). "
                                 "지금은 판매자센터에서 처리하세요."}), 503

    scope = "partial" if ids is not None else "household"
    log_access(
        f"네이버 취소 요청 (link {link_id}, {CANCEL_REASONS[reason]})"
        + (f" · 상품주문 {len(ids)}건 선택" if ids is not None else ""),
        session.get("user_id"),
        action="NAVER_INGEST_CANCEL_ENQUEUE",
        detail={"link_id": link_id, "reason": reason, "cancel_detail": detail,
                "product_order_ids": ids, "scope": scope},
    )
    return jsonify({"success": True,
                    "data": {"link_id": link_id, "reason": reason, "queued": True,
                             "rev": base_rev, "err_at": base_err_at,
                             "sync_at": base_sync_at,
                             "product_order_ids": ids, "scope": scope},
                    "error": None})


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def naver_ingest_return(link_id: int):
    """판매자 **반품 접수**를 큐에 넣는다 (T8-S1).

    네이버 HTTP 는 WORKER 에서만 나간다(호출 IP 3슬롯 계약). 사유 코드는 화면 select 를
    믿지 않고 여기서 다시 본다 — 목록 밖 코드는 네이버 400 이고, **되돌릴 수 없는
    경로라 400 을 받아 보고 배우지 않는다**. 서비스가 호출 직전에 한 번 더 본다.

    회수 방법은 **화면이 고르지 않는다** — ``RETURN_COLLECT_METHOD`` 한 값이다.
    다른 코드를 보내면 우리가 부르지 않은 택배차가 고객 집으로 간다.

    접수는 ``RETURN_REQUEST`` 까지다. **승인·환불은 사람이 판매자센터에서** 한다.
    FOMS 주문은 건드리지 않는다(취소와 같은 규율).
    """

    # 반품 접수는 워크벤치에만 있는 기능이다. 게이트를 끄는 것이 이 기능의 롤백 경로이므로
    # 라우트도 함께 닫는다 — 열어 두면 열린 탭·북마크가 게이트를 우회한다(취소와 같다).
    if not is_naver_workbench_enabled(session.get("user_id")):
        return jsonify({"success": False, "data": None,
                        "error": "이 화면에서는 반품을 접수할 수 없습니다."}), 403

    payload = request.get_json(silent=True) or {}
    reason = str(payload.get("reason") or "").strip().upper()
    detail = str(payload.get("detail") or "").strip()[:500]
    # 승인까지 한 번에 (T8-S2). **기본은 꺼짐** — 켜면 환불이 확정되고 되돌리는
    # 엔드포인트가 없다. 화면 체크박스를 믿지 않고 여기서 불리언으로 정규화한다
    # (문자열 "false" 가 참으로 읽히면 안 켠 사람이 환불을 낸다).
    approve = payload.get("approve")
    if isinstance(approve, str):
        approve = approve.strip().lower() not in ("", "false", "0", "no", "n")
    approve = bool(approve)
    if reason not in RETURN_REASONS:
        return jsonify({"success": False, "data": None,
                        "error": "반품 사유를 고르세요."}), 400

    # 기준 지문은 enqueue 앞에서(취소와 같은 이유 — 워커가 뒤집기 전 값이어야 한다).
    db = get_db()
    link = _link_by_id(db, link_id)
    # 일부 선택(NVCLAIM-PARTIAL-01) — 취소 라우트와 **같은 판정 함수**다.
    ids, error_response = _claim_scope_or_error(db, link, link_id, payload)
    if error_response is not None:
        return error_response
    base_state = _fulfillment_state(db, link) if link is not None else {}
    base_rev = base_state.get("rev", "")
    base_err_at = base_state.get("last_error_at", "")
    base_sync_at = base_state.get("sync_at", "")

    # 목록이 있을 때만 kwarg 를 붙인다 — 키 부재(집 전체) 경로의 호출 모양은 오늘과 같다.
    scope_kwargs = {"product_order_ids": ids} if ids is not None else {}
    queued = enqueue_naver_return(link_id, reason, detail or None, session.get("user_id"),
                                  approve=approve, **scope_kwargs)
    if not queued:
        return jsonify({"success": False, "data": None,
                        "error": "작업 큐를 쓸 수 없습니다(REDIS_URL 미설정 또는 큐 장애). "
                                 "지금은 판매자센터에서 처리하세요."}), 503

    # 승인은 **다른 사건**이다 — 돈이 나간다. 감사 원장에서 접수와 갈라 읽을 수 있어야
    # "누가 환불을 냈나"에 답할 수 있다. 라벨은 `audit_message_display` 에 등재돼 있어야
    # 하고(미등재면 CI red), 그 등재가 이 갈래의 계약이다.
    scope = "partial" if ids is not None else "household"
    log_access(
        (f"네이버 반품 접수+승인 요청 (link {link_id}, {RETURN_REASONS[reason]})"
         if approve else
         f"네이버 반품 접수 요청 (link {link_id}, {RETURN_REASONS[reason]})")
        + (f" · 상품주문 {len(ids)}건 선택" if ids is not None else ""),
        session.get("user_id"),
        action=("NAVER_INGEST_RETURN_APPROVE_ENQUEUE" if approve
                else "NAVER_INGEST_RETURN_ENQUEUE"),
        detail={"link_id": link_id, "reason": reason, "return_detail": detail,
                "approve": approve, "product_order_ids": ids, "scope": scope},
    )
    return jsonify({"success": True,
                    "data": {"link_id": link_id, "reason": reason, "queued": True,
                             "approve": approve, "rev": base_rev,
                             "err_at": base_err_at, "sync_at": base_sync_at,
                             "product_order_ids": ids, "scope": scope},
                    "error": None})


@login_required
@role_required(["ADMIN", "MANAGER"])
def naver_ingest_return_reject(link_id: int):
    """고객이 낸 반품 요청을 **거부**한다 (T8-S3).

    접수·승인과 **다른 대상**이다: 접수는 *우리가* 반품을 내는 것이고, 거부는 *고객이 낸*
    요청을 되돌려보내는 것이다. 그래서 접수 모달의 체크박스가 아니라 별도 라우트다.

    **권한이 접수·승인보다 좁다**(``ADMIN``·``MANAGER``, 사용자 결정 2026-08-31).
    거부 문장은 구매자에게 그대로 가고 분쟁으로 돌아올 수 있어 쓰는 사람을 좁힌다.
    버튼도 **같은 조건**으로 렌더한다 — 한쪽만 좁히면 열린 버튼이 403 을 받는다.

    사유는 **코드가 아니라 문장**이다. 화이트리스트로 거를 수 없으니 여기서는 빈 문장만
    막고(빈 요청으로 불가역 API 를 때리지 않는다) 원문을 그대로 큐에 싣는다.

    네이버 HTTP 는 WORKER 에서만 나간다(호출 IP 3슬롯 계약).
    """

    # 게이트 둘. 워크벤치 게이트는 화면 자체의 롤백 경로이고, 거부 게이트는 **규격이 아직
    # 안 채워졌다**는 사실을 코드로 잠근다(설계서 §2). 둘 중 하나라도 꺼져 있으면 닫는다.
    if not is_naver_workbench_enabled(session.get("user_id")):
        return jsonify({"success": False, "data": None,
                        "error": "이 화면에서는 반품을 거부할 수 없습니다."}), 403
    if not is_naver_return_reject_enabled():
        return jsonify({"success": False, "data": None,
                        "error": "반품 거부 기능이 아직 켜져 있지 않습니다."}), 403

    payload = request.get_json(silent=True) or {}
    reason = str(payload.get("reason") or "").strip()[:RETURN_REJECT_REASON_MAX]
    if not reason:
        return jsonify({"success": False, "data": None,
                        "error": "거부 사유 문장을 입력하세요 — 구매자에게 그대로 전달됩니다."}), 400

    db = get_db()
    link = _link_by_id(db, link_id)
    if link is None:
        return jsonify({"success": False, "data": None,
                        "error": f"수집 기록을 찾을 수 없습니다 (link {link_id})."}), 400
    # 기준 지문은 enqueue 앞에서(접수·취소와 같은 이유 — 워커가 뒤집기 전 값이어야 한다).
    base_state = _fulfillment_state(db, link)
    base_rev = base_state["rev"]
    base_err_at = base_state.get("last_error_at", "")
    base_sync_at = base_state.get("sync_at", "")
    # 집 요약도 **보내기 전에** 뽑는다(붙이기와 같은 규율).
    history = summarize_link_household(db, link_id=link_id)

    queued = enqueue_naver_return_reject(link_id, reason, session.get("user_id"))
    if not queued:
        return jsonify({"success": False, "data": None,
                        "error": "작업 큐를 쓸 수 없습니다(REDIS_URL 미설정 또는 큐 장애). "
                                 "지금은 판매자센터에서 처리하세요."}), 503

    # 주문 이력에도 남긴다(사용자 결정 2026-08-31). 워크벤치를 안 여는 담당자가 나중에
    # "이 주문의 반품이 왜 안 받아들여졌나"를 읽는 자리는 여기뿐이다. 붙어 있는 주문이
    # 없으면 남길 자리도 없다 — 그때는 감사 로그만 남는다.
    if link.order_id:
        db.add(OrderEvent(
            order_id=int(link.order_id),
            event_type=RETURN_REJECT_EVENT_TYPE,
            payload={
                "link_id": int(link_id),
                "reason": reason,
                "external_order_no": history.get("external_order_no") or "",
                "product_order_count": int(history.get("product_order_count") or 0),
            },
            created_by_user_id=session.get("user_id"),
        ))
        db.commit()

    log_access(
        f"네이버 반품 거부 요청 (link {link_id})",
        session.get("user_id"),
        action="NAVER_INGEST_RETURN_REJECT_ENQUEUE",
        target_type=("order" if link.order_id else None),
        target_id=(int(link.order_id) if link.order_id else None),
        # **보낸 문장을 그대로 남긴다.** 분쟁이 나면 요약이 아니라 원문이 필요하다.
        detail={"link_id": link_id, "reject_reason": reason},
    )
    return jsonify({"success": True,
                    "data": {"link_id": link_id, "queued": True, "rev": base_rev,
                             "err_at": base_err_at, "sync_at": base_sync_at,
                             "reason": reason},
                    "error": None})


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "admin.naver_ingest_cancel": naver_ingest_cancel,
    "admin.naver_ingest_return": naver_ingest_return,
    "admin.naver_ingest_return_reject": naver_ingest_return_reject,
}
