"""관리자만 쓰는 화면과 반품 거부 글 틀 저장 주소."""

from __future__ import annotations

import logging

from flask import jsonify, request, session

from foms.areas.naver.service.failure_reason import _failure_reason
from foms.areas.naver.service.reject_templates import RejectTemplateConflict, RejectTemplateError, save_templates
from foms.core.auth import log_access, login_required, role_required
from foms.core.db import get_db
from foms.services.feature_flags import is_naver_workbench_enabled

__all__ = ["NEW_VIEWS"]

logger = logging.getLogger(__name__)


@login_required
@role_required(["ADMIN"])
def naver_ingest_save_reject_templates():
    """반품 거부 **상용구 문장**을 저장한다 — 회사 전체가 쓰는 한 벌 (T8-S3).

    거부 실행은 ``ADMIN``·``MANAGER`` 인데 **문장 편집은 ``ADMIN`` 만**이다
    (사용자 결정 2026-09-01). 문장은 구매자에게 그대로 가므로, 쓰는 사람과 정하는
    사람을 나눈다.

    **목록 전체를 덮어쓴다.** 항목 단위 병합은 삭제를 표현하지 못한다.
    동시 저장은 ``version`` 으로 막는다 — 관리자 둘이 각자 저장하면 뒤에 누른 쪽이
    앞사람 문장을 조용히 지운다(409 로 되돌려보내고 화면이 새로 고치라고 말한다).

    네이버로 나가는 호출은 **0** 이다. 우리 설정만 바꾼다.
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
    except Exception as exc:  # noqa: BLE001 - 실패 사유를 사람에게 그대로 보여준다
        db.rollback()
        logger.warning("[NAVER] 거부 상용구 저장 실패: %s", exc, exc_info=True)
        return jsonify({"success": False, "data": None, "error": _failure_reason(exc)}), 400

    log_access(
        f"네이버 반품 거부 상용구 저장 ({len(result['templates'])}개)",
        session.get("user_id"),
        action="NAVER_INGEST_REJECT_TEMPLATES_SAVE",
        # 어떤 문장이 언제 들어갔는지가 곧 "고객이 무슨 말을 받았나"의 뿌리다.
        detail={"templates": result["templates"], "version": result["version"]},
    )
    return jsonify({"success": True, "data": result, "error": None})


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "admin.naver_ingest_save_reject_templates": naver_ingest_save_reject_templates,
}
