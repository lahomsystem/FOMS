"""관리자만 쓰는 화면과 반품 거부 글 틀 저장 주소."""

from __future__ import annotations

import logging

from flask import jsonify, request, session

from foms.areas.naver.service.failure_reason import failure_reason
from foms.areas.naver.service.reject_templates import RejectTemplateConflict, RejectTemplateError, save_templates
from foms.core.auth import log_access, login_required, role_required
from foms.core.db import get_db
from foms.services.feature_flags import is_naver_workbench_enabled

__all__ = ["NEW_VIEWS"]

logger = logging.getLogger("foms.web.admin.naver_ingest")


@login_required
@role_required(["ADMIN"])
def naver_ingest_save_reject_templates():
    """반품을 거부할 때 고르는 글 틀을 저장한다. 회사 전체가 한 벌을 함께 쓴다.

    거부는 관리자와 매니저가 하지만 글을 고치는 것은 관리자만 한다. 구매자에게 그대로 가는 글이기 때문이다.
    받은 목록으로 통째로 바꾼다. 하나씩 합치면 지운 것을 알 수 없다. 둘이 함께 고치면 나중에 저장한 쪽에
    409 를 돌려주어 앞사람의 글이 지워지지 않게 한다. 네이버로 보내는 것은 없다.
    """
    if not is_naver_workbench_enabled(session.get("user_id")):
        return jsonify({"success": False, "data": None,
                        "error": "이 화면에서는 문장을 저장할 수 없습니다."}), 403

    payload = request.get_json(silent=True) or {}
    raw_version = payload.get("version")
    try:
        if_match = int(raw_version) if raw_version is not None else None
    except (TypeError, ValueError):
        if_match = None

    db = get_db()
    try:
        result = save_templates(db, items=payload.get("templates"),
                                actor_user_id=session.get("user_id"),
                                if_match_version=if_match)
        db.commit()
    except RejectTemplateConflict as exc:
        db.rollback()
        return jsonify({"success": False, "data": {"version": exc.current_version},
                        "error": str(exc)}), 409
    except RejectTemplateError as exc:
        db.rollback()
        return jsonify({"success": False, "data": None, "error": str(exc)}), 400
    except Exception as exc:  # noqa: BLE001 — 어떤 까닭으로 실패했든 누른 사람에게 알린다
        db.rollback()
        logger.warning("[NAVER] 거부 상용구 저장 실패: %s", exc, exc_info=True)
        return jsonify({"success": False, "data": None, "error": failure_reason(exc)}), 400

    log_access(
        f"네이버 반품 거부 상용구 저장 ({len(result['templates'])}개)",
        session.get("user_id"),
        action="NAVER_INGEST_REJECT_TEMPLATES_SAVE",
        # 고객이 어떤 글을 받았는지 나중에 확인할 수 있게 저장한 글을 그대로 남긴다.
        detail={"templates": result["templates"], "version": result["version"]},
    )
    return jsonify({"success": True, "data": result, "error": None})


#: endpoint 이름마다 연결할 view.
NEW_VIEWS = {
    "admin.naver_ingest_save_reject_templates": naver_ingest_save_reject_templates,
}
