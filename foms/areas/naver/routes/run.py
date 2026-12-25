"""지금 모으기와 그 상태를 묻는 주소."""

from __future__ import annotations

from flask import jsonify, session

from foms.areas.naver.service.admin_requests import request_run_now
from foms.areas.naver.service.run_now_access import can_run_ingest_now
from foms.areas.naver.service.run_view import _run_summary_text, _watermark_rev, _watermark_view
from foms.core.auth import current_user, log_access, login_required, role_required
from foms.core.db import get_db
from models import ExternalOrderLink

__all__ = ["NEW_VIEWS"]


@login_required
@role_required(["ADMIN"])
def naver_ingest_snapshot(link_id: int):
    """채널 원본 응답을 그대로 보여준다(**관리자 전용**).

    실번호·주소가 그대로 들어 있는 개인정보 덩어리라 열람 자체를 감사 원장에 남긴다.
    매핑을 고친 뒤 무엇이 잘못 들어왔는지 대조하는 것이 이 화면의 용도다.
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
    """수집 워터마크의 현재 상태만 돌려준다 — "지금 수집" 이 끝났는지 묻는 자리.

    "지금 수집" 은 enqueue 로 끝나고 실제 수집은 WORKER 가 몇 초~몇 분 뒤에 한다. 화면이
    F5 를 기다리는 대신 이 경로를 짧게 폴링해 ``rev`` 가 바뀌면 그때 다시 그린다.

    **읽기 전용 GET 이다** — mutation 이 아니라 write manifest 등재도 감사 라벨도 없다.
    다만 실행 이력은 수집 규모를 드러내므로 권한은 "지금 수집" 과 같은 자격(ADMIN + CS 팀,
    :func:`can_run_ingest_now`)으로 묶는다(:func:`naver_ingest_run_now`). 판정은 하지 않는다 — 성공/실패를 어떻게 보여줄지는
    화면 몫이고, 여기서는 워커가 쓴 값과 그 지문만 준다.

    Returns:
        ``{"success": True, "data": {"rev", "last_run_at", "last_summary", "last_error"},
        "error": None}``. ``last_summary`` 는 화면 문구와 같은 한 줄 문자열이다.
        자격 없음: 403.
    """
    if not can_run_ingest_now(current_user()):
        return jsonify({"success": False, "data": None,
                        "error": "수집 상태는 관리자와 CS 팀만 볼 수 있습니다."}), 403
    db = get_db()
    view = _watermark_view(db)
    return jsonify({"success": True, "error": None, "data": {
        "rev": _watermark_rev(view),
        "last_run_at": str(view.get("last_run_at") or ""),
        "last_summary": _run_summary_text(view.get("last_summary")),
        "last_error": str(view.get("last_error") or ""),
    }})


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "admin.naver_ingest_snapshot": naver_ingest_snapshot,
    "admin.naver_ingest_run_now": naver_ingest_run_now,
    "admin.naver_ingest_run_state": naver_ingest_run_state,
}
