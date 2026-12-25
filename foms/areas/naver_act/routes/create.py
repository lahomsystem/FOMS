"""주문 만들기 · 확인함 · 담당 정하기 주소."""

from __future__ import annotations

import hashlib
import json as _json
import logging

from flask import jsonify, request, session, url_for

from foms.areas.naver.service.accounts import resolve_ingest_account_ids
from foms.areas.naver.service.failure_reason import _failure_reason
from foms.areas.naver.service.promotion import PromotionError, promote_link_to_order
from foms.areas.naver_desk.service.claim_scope import _link_by_id
from foms.core.auth import log_access, login_required, role_required
from foms.core.db import get_db
from foms.services.datetime_kst import now_utc_naive
from foms.services.orders.assignment import set_sales_assignee
from foms.services.orders.revision import RevisionError

__all__ = ["NEW_VIEWS"]

logger = logging.getLogger("foms.web.admin.naver_ingest")


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def naver_ingest_create_order(link_id: int):
    """모아 온 네이버 주문 한 건으로 우리 주문을 만든다.

    모으기는 저절로 하지만 주문으로 만들지는 사람이 정한다. 이미 주문이 붙은 줄은 새로 만들지 않고 그 주문 번호를
    그대로 준다. 단추를 두 번 누르거나 새로고침으로 다시 보내도 주문은 하나다.
    """
    db = get_db()
    try:
        actor_user_id, owner_user_id = resolve_ingest_account_ids(db)
    except Exception as exc:  # noqa: BLE001 — 수집 계정이 왜 안 되는지 화면에 그대로 보여 준다
        logger.warning("[NAVER] 수집 계정 확인 실패 link=%s: %s", link_id, exc)
        return jsonify({"success": False, "data": None, "error": _failure_reason(exc)}), 400

    try:
        order_id, created = promote_link_to_order(
            db, link_id=link_id, actor_user_id=actor_user_id, owner_user_id=owner_user_id,
        )
        db.commit()
    except PromotionError as exc:
        db.commit()  # 주문은 못 만들었어도 '확인 필요'로 바꾼 표시와 까닭은 저장한다.
        return jsonify({"success": False, "data": None, "error": str(exc)}), 400
    except Exception as exc:  # noqa: BLE001 — 어떤 까닭으로 실패하든 되돌리고 까닭을 답한다
        db.rollback()
        logger.warning("[NAVER] 수집분 주문 생성 실패 link=%s: %s", link_id, exc, exc_info=True)
        return jsonify({"success": False, "data": None, "error": _failure_reason(exc)}), 400

    log_access(
        f"네이버 수집분 주문 생성 (link {link_id} → order {order_id})",
        session.get("user_id"),
        action="NAVER_INGEST_CREATE_ORDER",
        target_type="order", target_id=order_id,
        detail={"link_id": link_id, "order_id": order_id, "created": created},
    )
    return jsonify({"success": True,
                    "data": {"link_id": link_id, "order_id": order_id, "created": created,
                             # 만들자마자 규격을 넣도록 화면이 이 주소를 새 탭으로 연다.
                             "edit_url": url_for("order_edit.edit_order",
                                                 order_id=order_id, open="erp-order")},
                    "error": None})


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def naver_ingest_mark_reviewed(link_id: int):
    """사람이 '확인 완료'를 누른 사실을 적어 확인할 목록에서 뺀다.

    다 채웠는지를 프로그램이 짐작하지 않는다. 이미 확인한 건은 처음 확인한 시각과 사람을 그대로 둔다.
    """
    db = get_db()
    link = _link_by_id(db, link_id)
    if link is None:
        return jsonify({"success": False, "data": None, "error": "수집 이력을 찾을 수 없습니다."}), 404
    if link.reviewed_at is None:
        link.reviewed_at = now_utc_naive()
        link.reviewed_by_user_id = session.get("user_id")
        db.commit()
    log_access(
        f"네이버 수집 확인 완료 (link {link_id})",
        session.get("user_id"),
        action="NAVER_INGEST_MARK_REVIEWED",
        detail={"link_id": link_id, "external_id": link.external_id},
    )
    return jsonify({"success": True, "data": {"link_id": link_id}, "error": None})


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def naver_ingest_set_assignee(order_id: int):
    """네이버에서 온 주문의 영업 담당을 정한다.

    담당을 바꿀 때는 까닭이 꼭 있어야 하는데 화면은 까닭을 보내지 않는다. 그래서 여기서 정해진 글을 넣는다.
    담당을 아직 못 정한 주문의 임시 담당에서 진짜 담당으로 옮기는 것도 바꾸기다.
    """
    body = request.get_json(silent=True) or {}
    try:
        user_id = int(body.get("user_id"))
    except (TypeError, ValueError):
        return jsonify({"success": False, "data": None,
                        "error": "담당자(user_id)가 필요합니다."}), 400

    db = get_db()
    scope_hash = hashlib.sha256(f"SET_SALES_ASSIGNEE:{order_id}".encode("utf-8")).hexdigest()
    request_hash = hashlib.sha256(
        _json.dumps({"user_id": user_id}, sort_keys=True).encode("utf-8")
    ).hexdigest()
    try:
        set_sales_assignee(
            db, actor_user_id=int(session.get("user_id")), order_id=order_id,
            user_id=user_id, reason="네이버 수집 주문 담당자 지정",
            scope_hash=scope_hash, request_hash=request_hash,
        )
        db.commit()
    except RevisionError as exc:
        db.rollback()
        return jsonify({"success": False, "data": None, "error": str(exc)}), exc.status_code
    except Exception as exc:  # noqa: BLE001 — 어떤 까닭으로 실패하든 되돌리고 까닭을 답한다
        db.rollback()
        logger.warning("[NAVER] 담당자 지정 실패 order=%s: %s", order_id, exc, exc_info=True)
        return jsonify({"success": False, "data": None, "error": _failure_reason(exc)}), 400

    log_access(
        f"네이버 수집 주문 담당자 지정 (order {order_id})",
        session.get("user_id"),
        action="NAVER_INGEST_SET_ASSIGNEE",
        target_type="order", target_id=order_id,
        detail={"order_id": order_id, "user_id": user_id},
    )
    return jsonify({"success": True, "data": {"order_id": order_id, "user_id": user_id},
                    "error": None})


#: 주소 이름 → 새 주소 함수.
NEW_VIEWS = {
    "admin.naver_ingest_create_order": naver_ingest_create_order,
    "admin.naver_ingest_mark_reviewed": naver_ingest_mark_reviewed,
    "admin.naver_ingest_set_assignee": naver_ingest_set_assignee,
}
