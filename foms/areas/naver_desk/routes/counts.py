"""남은 일 수 · 처리 상태 · 진행을 묻는 주소."""

from __future__ import annotations

from flask import jsonify, request, session

from foms.areas.naver_desk.service.badge_count import get_triage_pending_count
from foms.areas.naver_desk.service.claim_scope import _link_by_id
from foms.areas.naver_desk.service.state import PROGRESS_LINK_ID_LIMIT, _fulfillment_progress, _fulfillment_state
from foms.core.auth import login_required, role_required
from foms.core.db import get_db
from foms.services.feature_flags import is_naver_workbench_enabled

__all__ = ["NEW_VIEWS"]


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def naver_ingest_triage_pending_count():
    """nav 확인 대기 뱃지 숫자만 돌려준다 — 페이지 렌더 임계경로에서 뺀 자리.

    이 숫자는 원래 컨텍스트 프로세서가 계산해 **모든 전체 문서 렌더**에 실렸다. 워크벤치
    코호트 안에서는 그게 콜드마다 약 400ms 였다(2026-09-11 스테이징 실측:
    ``/erp/dashboard`` render 423ms 중 ``nvbadge`` 382ms). 뱃지는 숫자 하나짜리 부가
    정보인데 사용자가 화면을 보기까지의 시간을 그만큼 밀고 있었다.

    그래서 nav 는 빈 자리만 그리고 이 경로가 늦게 채운다. 숫자가 0.3초 늦게 뜨는 값을
    치르고 첫 화면을 그만큼 앞당긴다.

    세는 **정의는 그대로**다 — :func:`get_triage_pending_count` 를 부른다(30초 캐시 포함).
    모집단을 SQL COUNT 로 옮기는 길은 계약상 막혀 있다
    (:func:`~foms.services.integrations.naver_commerce.triage_count._workbench_group_count`
    docstring: 취소 표식 JSONB·발주확인 전 집 때문에 SQL 술어로는 같은 수가 안 나온다).

    읽기 전용 GET 이다. 실패해도 뱃지는 부가 정보라 0 으로 답하고 화면을 깨지 않는다
    (계산 실패를 삼키는 자리는 ``compute_triage_pending_count`` 다).

    Returns:
        ``{"success": True, "data": {"count": int}}``.
    """
    db = get_db()
    count = get_triage_pending_count(db)
    return jsonify({"success": True, "data": {"count": int(count)}, "error": None})


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def naver_ingest_fulfillment_state():
    """집의 워커 처리 표식만 돌려준다 — 화면이 "언제 뒤집혔는지" 물어보는 자리.

    불가역 3종(발주확인·발송처리·취소)은 큐에 들어가고 web 은 바로 답한다. 화면이 그
    직후에 갱신하면 아직 옛 상태다 — 사용자에게는 "눌러도 아무 일이 없다"로 보인다.
    화면은 이 경로를 짧게 폴링해 표식이 뒤집히면 그때 다시 그린다.

    읽기 전용 GET 이다(mutation 이 아니라 write manifest 등재도 감사 라벨도 없다).
    **판정은 하지 않는다** — 무엇을 눌러도 되는지는 pane 이 혼자 정한다
    (:func:`_fulfillment_state` docstring 참조).

    Query:
        ``link_id``: 기준 링크 id(필수). 이 링크가 속한 **집 전체**를 센다.

    Returns:
        ``{"success": True, "data": _fulfillment_state(...)}``. 게이트 OFF 는 404
        (그 화면에는 이 경로가 없다), ``link_id`` 누락은 400, 없는 링크는 404.
    """

    if not is_naver_workbench_enabled(session.get("user_id")):
        return jsonify({"success": False, "data": None,
                        "error": "이 화면에서는 쓸 수 없습니다."}), 404
    link_id = request.args.get("link_id", type=int)
    if not link_id:
        return jsonify({"success": False, "data": None,
                        "error": "link_id 가 필요합니다."}), 400
    db = get_db()
    link = _link_by_id(db, link_id)
    if link is None:
        return jsonify({"success": False, "data": None,
                        "error": "수집분을 찾을 수 없습니다."}), 404
    return jsonify({"success": True, "data": _fulfillment_state(db, link), "error": None})


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def naver_ingest_fulfillment_progress():
    """벌크로 보낸 집들의 발주확인 진행 상황 — **조회 2회**(집 수와 무관).

    벌크는 집마다 폴링하지 않는다. 33집을 집마다 물으면 폴링 한 회차에 조회가 66번
    나가는데, 이 화면의 조회 비용은 이미 nav 뱃지 실측에서 드러났다(콜드 113ms).

    읽기 전용 GET 이다(mutation 아님). **판정은 하지 않는다** — 남은 건수 술어만
    서버 SSOT(`is_place_pending`)를 그대로 쓴다.

    Query:
        ``link_ids``: 쉼표로 이은 대표 링크 id(필수, 최대
        :data:`PROGRESS_LINK_ID_LIMIT` 개까지 본다).

    Returns:
        ``{"success": True, "data": _fulfillment_progress(...)}``. 게이트 OFF 는 404,
        ``link_ids`` 누락·형식 오류는 400.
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
                    "data": _fulfillment_progress(db, ids[:PROGRESS_LINK_ID_LIMIT]),
                    "error": None})


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "admin.naver_ingest_triage_pending_count": naver_ingest_triage_pending_count,
    "admin.naver_ingest_fulfillment_state": naver_ingest_fulfillment_state,
    "admin.naver_ingest_fulfillment_progress": naver_ingest_fulfillment_progress,
}
