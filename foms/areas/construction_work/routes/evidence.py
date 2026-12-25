"""시공 사진 · 서명을 증빙에 올리고 빼는 주소."""

import copy
import datetime

from flask import jsonify, request, session
from sqlalchemy.orm.attributes import flag_modified

from foms.api.construction import visit_fail as _visit_fail
from foms.areas.construction_work.service.requests import _audit_construction
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.erp_display import _ensure_dict
from foms.services.erp_permissions import erp_construction_edit_required
from foms.services.error_logging import log_handled_exception
from foms.services.orders.revision import lock_order_row
from foms.web.auth import get_user_by_id
from models import OrderAttachment, OrderEvent


@login_required
@erp_construction_edit_required
def api_construction_evidence(order_id):
    """시공 완료 증빙(before/after 사진·서명) 참조 등록. (B5 완료 게이트)

    이미 업로드된 첨부(category=construction)를 live ``construction.evidence`` 블록에 분류
    참조로 연결한다. 이 블록은 현재 attempt 의 live evidence 이며, 시공 완료/재작업 시 그 attempt
    의 스냅샷으로 봉인되고 다음 시공 시작이 블록을 초기화한다(attempt 별 격리).

    Args:
        order_id: 대상 주문 id (URL path).

    Request JSON:
        kind: 'before' | 'after' | 'signature'.
        attachment_id: 이 주문 소속 + category=construction 인 첨부 id.

    Returns:
        (flask.Response, int): 성공 시 200 ``{success, data: evidence}``,
        검증 실패 시 400/404, 서버 오류 시 500.
    """
    db = get_db()
    try:
        # 먼저 잠근 최신 행을 읽는다 — 잠그기 전 값을 deepcopy 해 되쓰면 그사이 커밋된 부분 방문의
        # '시공 끝' 표시 · history 가 지워진다(lost update).
        order = lock_order_row(db, order_id)
        if (
            not order
            or getattr(order, "status", None) == "DELETED"
            or getattr(order, "deleted_at", None) is not None
        ):
            return jsonify({"success": False, "error": "주문을 찾을 수 없습니다."}), 404

        payload = request.get_json(silent=True) or {}
        kind = (payload.get("kind") or "").strip()
        if kind not in ("before", "after", "signature"):
            return jsonify({"success": False, "error": "kind 값이 올바르지 않습니다."}), 400
        try:
            attachment_id = int(payload.get("attachment_id"))
        except (TypeError, ValueError):
            return jsonify({"success": False, "error": "attachment_id 가 필요합니다."}), 400

        attachment = db.get(OrderAttachment, attachment_id)
        if (
            not attachment
            or attachment.order_id != order_id
            or (attachment.category or "") != "construction"
        ):
            return (
                jsonify({"success": False, "error": "유효한 시공 첨부가 아닙니다."}),
                400,
            )
        # 제품마다 '시공 끝': 나눠 시공 주문은 지난 방문에 봉인된 사진 · 서명을 이번 방문 증빙으로 받지 않는다.
        if _visit_fail.evidence_reuse_blocked(db, order, attachment_id):
            return jsonify({"success": False, "error": "이전 방문 사진이에요", "code": "PREVIOUS_VISIT_PHOTO"}), 400

        user_id = session.get("user_id")
        user = get_user_by_id(user_id)

        sd = copy.deepcopy(_ensure_dict(order.structured_data))
        construction = sd.get("construction") or {}
        evidence = construction.get("evidence") or {}
        before = list(evidence.get("before") or [])
        after = list(evidence.get("after") or [])

        if kind == "before":
            if attachment_id not in before:
                before.append(attachment_id)
        elif kind == "after":
            if attachment_id not in after:
                after.append(attachment_id)
        else:  # signature
            evidence["signature_att_id"] = attachment_id
            evidence["signed_at"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
            evidence["signed_by_name"] = user.name if user else "Unknown"

        evidence["before"] = before
        evidence["after"] = after
        construction["evidence"] = evidence
        sd["construction"] = construction

        setattr(order, "structured_data", sd)
        flag_modified(order, "structured_data")

        db.add(
            OrderEvent(
                order_id=order_id,
                event_type="CONSTRUCTION_EVIDENCE_ADDED",
                payload={"kind": kind, "attachment_id": attachment_id},
                created_by_user_id=user_id,
            )
        )
        _audit_construction(order, "CONSTRUCTION_EVIDENCE_UPDATED", user_id, note=kind,
                            extra={"kind": kind, "attachment_id": attachment_id})
        db.commit()
        return jsonify({"success": True, "data": evidence})
    except Exception as exc:
        db.rollback()
        return jsonify({"success": False, "error": str(exc)}), 500


@login_required
@erp_construction_edit_required
def api_construction_evidence_remove(order_id):
    """시공 완료 준비 시트의 사진 한 장 빼기(썸네일 x 뱃지).

    live ``construction.evidence`` 의 before/after 목록에서 그 첨부 id 만 뺀다. 첨부 파일 삭제는
    화면이 기존 첨부 삭제 API 로 따로 부른다(권한 · 휴지통 규칙을 그쪽이 맡는다).

    Request JSON:
        kind: 'before' | 'after'.
        attachment_id: 뺄 첨부 id.

    Returns:
        (flask.Response, int): 200 ``{success, data: evidence}``, 잘못된 값 400, 주문 없음 404.
    """
    db = get_db()
    try:
        order = lock_order_row(db, order_id)
        if not order or getattr(order, "status", None) == "DELETED" or getattr(order, "deleted_at", None) is not None:
            return jsonify({"success": False, "error": "주문을 찾을 수 없습니다."}), 404
        payload = request.get_json(silent=True) or {}
        kind = (payload.get("kind") or "").strip()
        if kind not in ("before", "after"):
            return jsonify({"success": False, "error": "kind 값이 올바르지 않습니다."}), 400
        try:
            attachment_id = int(payload.get("attachment_id"))
        except (TypeError, ValueError):
            return jsonify({"success": False, "error": "attachment_id 가 필요합니다."}), 400

        user_id = session.get("user_id")
        sd = copy.deepcopy(_ensure_dict(order.structured_data))
        construction = sd.get("construction") or {}
        evidence = construction.get("evidence") or {}
        evidence["before"] = list(evidence.get("before") or [])
        evidence["after"] = list(evidence.get("after") or [])
        if attachment_id in evidence[kind]:
            evidence[kind] = [x for x in evidence[kind] if x != attachment_id]
            construction["evidence"] = evidence
            sd["construction"] = construction
            setattr(order, "structured_data", sd)
            flag_modified(order, "structured_data")
            db.add(OrderEvent(order_id=order_id, event_type="CONSTRUCTION_EVIDENCE_REMOVED",
                              payload={"kind": kind, "attachment_id": attachment_id},
                              created_by_user_id=user_id))
            _audit_construction(order, "CONSTRUCTION_EVIDENCE_UPDATED", user_id, note="remove_" + kind,
                                extra={"kind": kind, "attachment_id": attachment_id, "removed": True})
        db.commit()
        return jsonify({"success": True, "data": evidence})
    except Exception as exc:
        db.rollback()
        log_handled_exception("construction evidence remove")
        return jsonify({"success": False, "error": str(exc)}), 500


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "erp_orders_construction.api_construction_evidence": api_construction_evidence,
    "erp_orders_construction.api_construction_evidence_remove": api_construction_evidence_remove,
}
