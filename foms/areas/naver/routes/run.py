""""지금 수집" 과 그 상태, 받아 둔 네이버 원본을 보는 주소."""

from __future__ import annotations

from flask import jsonify, session

from foms.areas.naver.service.admin_requests import request_run_now
from foms.areas.naver.service.run_now_access import can_run_ingest_now
from foms.areas.naver.service.run_view import run_summary_text, watermark_rev, watermark_view
from foms.core.auth import current_user, log_access, login_required, role_required
from foms.core.db import get_db
from models import ExternalOrderLink

__all__ = ["NEW_VIEWS"]


@login_required
@role_required(["ADMIN"])
def naver_ingest_snapshot(link_id: int):
    """네이버가 준 원본 응답을 그대로 보여 준다. 관리자만 볼 수 있다.

    전화번호와 주소가 그대로 들어 있어 누가 보았는지 접속 기록에 남긴다.
    우리 주문에 값이 잘못 들어왔을 때 원본과 견줘 보는 데 쓴다.
    """
    db = get_db()
    link = (
        db.query(ExternalOrderLink)
        .filter(ExternalOrderLink.id == link_id, ExternalOrderLink.channel == "NAVER")
        .first()
    )
    if link is None:
        return jsonify({"success": False, "data": None, "error": "수집 이력을 찾을 수 없습니다."}), 404
    log_access(
        f"네이버 수집 원본 스냅샷 열람 (link {link_id})",
        session.get("user_id"),
        action="NAVER_INGEST_SNAPSHOT_VIEW",
        detail={"link_id": link_id, "external_id": link.external_id},
    )
    return jsonify({
        "success": True,
        "data": {
            "external_id": link.external_id,
            "sync_status": link.sync_status,
            "failure_reason": link.failure_reason,
            "snapshot": link.raw_snapshot,
        },
        "error": None,
    })


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def naver_ingest_run_now():
    """"지금 수집" 단추. 관리자와 CS 팀만 쓸 수 있다.

    처리와 답은 :func:`~foms.areas.naver.service.admin_requests.request_run_now` 가 맡는다.
    """
    if not can_run_ingest_now(current_user()):
        return jsonify({"success": False, "data": None,
                        "error": "지금 수집은 관리자와 CS 팀만 쓸 수 있습니다."}), 403
    body, status = request_run_now(get_db(), session.get("user_id"))
    return jsonify(body), status


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def naver_ingest_run_state():
    """수집이 어디까지 됐는지만 돌려준다. 화면이 "지금 수집" 이 끝났는지 물을 때 쓴다.

    "지금 수집" 은 대기열에 넣기만 하고, 실제 수집은 WORKER 가 몇 초에서 몇 분 뒤에 한다. 화면은
    이 주소를 되풀이해 물어보고 ``rev`` 가 바뀌면 다시 그린다.

    DB 에 쓰지 않으므로 접속 기록을 남기지 않는다. 다만 수집한 건수가 드러나므로 "지금 수집" 을 누를 수
    있는 사람(:func:`can_run_ingest_now`)만 볼 수 있다. 성공인지 실패인지는 여기서 가리지 않고
    WORKER 가 적은 값만 준다. 어떻게 보여 줄지는 화면이 정한다.

    Returns:
        ``{"success": True, "data": {"rev", "last_run_at", "last_summary", "last_error"},
        "error": None}``. ``last_summary`` 는 화면에 그대로 보일 한 줄이다.
        권한이 없으면 403.
    """
    if not can_run_ingest_now(current_user()):
        return jsonify({"success": False, "data": None,
                        "error": "수집 상태는 관리자와 CS 팀만 볼 수 있습니다."}), 403
    db = get_db()
    view = watermark_view(db)
    return jsonify({"success": True, "error": None, "data": {
        "rev": watermark_rev(view),
        "last_run_at": str(view.get("last_run_at") or ""),
        "last_summary": run_summary_text(view.get("last_summary")),
        "last_error": str(view.get("last_error") or ""),
    }})


#: endpoint 이름마다 연결할 view.
NEW_VIEWS = {
    "admin.naver_ingest_snapshot": naver_ingest_snapshot,
    "admin.naver_ingest_run_now": naver_ingest_run_now,
    "admin.naver_ingest_run_state": naver_ingest_run_state,
}
