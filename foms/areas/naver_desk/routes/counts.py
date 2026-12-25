"""남은 일 수 · 처리 상태 · 진행을 묻는 주소."""

from __future__ import annotations

from flask import jsonify, request, session

from foms.areas.naver_desk.service.badge_count import get_triage_pending_count
from foms.areas.naver_desk.service.claim_scope import naver_link
from foms.areas.naver_desk.service.state import PROGRESS_LINK_ID_LIMIT, fulfillment_progress, household_fulfillment
from foms.core.auth import login_required, role_required
from foms.core.db import get_db
from foms.services.feature_flags import is_naver_workbench_enabled

__all__ = ["NEW_VIEWS"]


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def naver_ingest_triage_pending_count():
    """메뉴의 확인 대기 배지에 넣을 숫자만 돌려준다.

    세는 데 시간이 걸려서 화면을 그릴 때 함께 세면 모든 화면이 그만큼 늦게 뜬다. 그래서 메뉴는
    빈 자리만 그리고, 화면이 뜬 뒤 이 주소로 물어 숫자를 채운다.

    숫자는 :func:`get_triage_pending_count` 가 센다(30초 동안 기억한다). 취소 표식과 발주확인 전인
    집을 가려야 해서 SQL 의 COUNT 로는 같은 수가 나오지 않는다.

    읽기만 한다. 세다가 실패하면 ``compute_triage_pending_count`` 가 0 으로 답해 화면을 깨지 않는다.

    Returns:
        ``{"success": True, "data": {"count": int}}``.
    """
    db = get_db()
    count = get_triage_pending_count(db)
    return jsonify({"success": True, "data": {"count": int(count)}, "error": None})


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def naver_ingest_fulfillment_state():
    """한 집의 처리 표식만 돌려준다. 화면이 처리가 끝났는지 물어보는 자리다.

    발주확인 · 발송처리 · 취소는 대기열에 넣고 바로 답한다. 그 직후에 화면을 다시 그리면 아직
    예전 상태라, 눌러도 아무 일이 없는 것처럼 보인다. 그래서 화면은 이 주소로 짧게 되물어
    표식이 바뀐 뒤에 다시 그린다.

    읽기만 한다. 무엇을 눌러도 되는지는 여기서 정하지 않고 오른쪽 처리 칸이 정한다.

    Query:
        ``link_id``: 기준이 되는 연결 줄 id(필수). 이 줄이 속한 집 전체를 센다.

    Returns:
        ``{"success": True, "data": household_fulfillment(...)}``. 작업대가 꺼진 사람은 404,
        ``link_id`` 가 없으면 400, 그런 연결 줄이 없으면 404.
    """

    if not is_naver_workbench_enabled(session.get("user_id")):
        return jsonify({"success": False, "data": None,
                        "error": "이 화면에서는 쓸 수 없습니다."}), 404
    link_id = request.args.get("link_id", type=int)
    if not link_id:
        return jsonify({"success": False, "data": None,
                        "error": "link_id 가 필요합니다."}), 400
    db = get_db()
    link = naver_link(db, link_id)
    if link is None:
        return jsonify({"success": False, "data": None,
                        "error": "수집분을 찾을 수 없습니다."}), 404
    return jsonify({"success": True, "data": household_fulfillment(db, link), "error": None})


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def naver_ingest_fulfillment_progress():
    """한꺼번에 보낸 집들의 발주확인이 얼마나 됐는지 돌려준다.

    집마다 따로 물으면 집 수만큼 조회가 늘어난다. 여기서는 집이 몇이든 조회 두 번으로 끝낸다.

    읽기만 한다. 남은 건수는 처리할 때와 같은 기준(``is_place_pending``)으로 센다.

    Query:
        ``link_ids``: 집마다 하나씩 고른 연결 줄 id 를 쉼표로 이은 것(필수). 앞에서부터
            :data:`PROGRESS_LINK_ID_LIMIT` 개까지만 본다.

    Returns:
        ``{"success": True, "data": fulfillment_progress(...)}``. 작업대가 꺼진 사람은 404,
        ``link_ids`` 에 쓸 만한 숫자가 없으면 400.
    """

    if not is_naver_workbench_enabled(session.get("user_id")):
        return jsonify({"success": False, "data": None,
                        "error": "이 화면에서는 쓸 수 없습니다."}), 404
    raw = (request.args.get("link_ids") or "").strip()
    ids: list[int] = []
    for chunk in raw.split(","):
        chunk = chunk.strip()
        if chunk.isdigit():
            ids.append(int(chunk))
    if not ids:
        return jsonify({"success": False, "data": None,
                        "error": "link_ids 가 필요합니다."}), 400
    db = get_db()
    return jsonify({"success": True,
                    "data": fulfillment_progress(db, ids[:PROGRESS_LINK_ID_LIMIT]),
                    "error": None})


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "admin.naver_ingest_triage_pending_count": naver_ingest_triage_pending_count,
    "admin.naver_ingest_fulfillment_state": naver_ingest_fulfillment_state,
    "admin.naver_ingest_fulfillment_progress": naver_ingest_fulfillment_progress,
}
