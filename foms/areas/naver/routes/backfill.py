"""지난 기간 다시 훑기와 앱 만료일 주소."""

from __future__ import annotations

from flask import jsonify, request, session

from foms.areas.naver.service import backfill
from foms.areas.naver.service.admin_requests import request_backfill, save_app_expiry
from foms.core.auth import login_required, role_required
from foms.core.db import get_db

__all__ = ["NEW_VIEWS"]


@login_required
@role_required(["ADMIN"])
def naver_ingest_backfill():
    """"과거 주문 소급 수집" 요청을 받는다. ``from`` · ``to`` (``YYYY-MM-DD``)는 form 또는 JSON 으로 온다.

    실제 수집은 WORKER 가 한다. 처리와 답은
    :func:`~foms.areas.naver.service.admin_requests.request_backfill` 이 맡는다.
    """
    payload = request.get_json(silent=True) if request.is_json else None
    payload = payload if isinstance(payload, dict) else {}
    raw_from = str(payload.get("from") or request.form.get("from") or "").strip()[:10]
    raw_to = str(payload.get("to") or request.form.get("to") or "").strip()[:10]
    body, status = request_backfill(get_db, raw_from, raw_to, session.get("user_id"))
    return jsonify(body), status


@login_required
@role_required(["ADMIN"])
def naver_ingest_backfill_state():
    """소급 수집이 어디까지 갔는지만 돌려준다(읽기 전용 GET).

    소급 수집은 하루치가 끝날 때마다 어디까지 했는지 적는다. 화면은 이 주소를 되풀이해 물어보고
    ``rev`` 가 바뀌면 다시 그린다. 새로고침해야만 바뀌면 사람은 멈춘 줄 안다.

    DB 에 쓰지 않으므로 접속 기록을 남기지 않는다. 권한은 소급 수집을 시키는 것과 같은 ADMIN 이다.

    Returns:
        ``{"success": True, "data": {"rev", "running", "requested_from", "requested_to",
        "done_through", "last_summary", "last_error", "finished_at"}}``.
    """

    state = backfill.read_state(get_db())
    summary = state.get("last_summary") if isinstance(state.get("last_summary"), dict) else {}
    return jsonify({"success": True, "error": None, "data": {
        "rev": str(state.get("rev") or ""),
        "running": bool(state.get("running")),
        "requested_from": str(state.get("requested_from") or ""),
        "requested_to": str(state.get("requested_to") or ""),
        "done_through": str(state.get("done_through") or ""),
        "finished_at": str(state.get("finished_at") or ""),
        "last_error": str(state.get("last_error") or ""),
        "last_summary": dict(summary or {}),
    }})


@login_required
@role_required(["ADMIN"])
def naver_ingest_set_app_expiry():
    """커머스API 앱 인증 만료일(``expires_on``, form 또는 JSON)을 받아 저장한다.

    이 날짜는 API 로 읽을 수 없어 사람이 커머스API센터 화면을 보고 옮겨 적는다. 지나면 앱이 잠들어 수집이 멈춘다.
    """
    raw = request.form.get("expires_on")
    if raw is None and request.is_json:
        raw = (request.get_json(silent=True) or {}).get("expires_on")
    body, status = save_app_expiry(get_db, str(raw or "").strip()[:10], session.get("user_id"))
    return jsonify(body), status


#: endpoint 이름마다 연결할 view.
NEW_VIEWS = {
    "admin.naver_ingest_backfill": naver_ingest_backfill,
    "admin.naver_ingest_backfill_state": naver_ingest_backfill_state,
    "admin.naver_ingest_set_app_expiry": naver_ingest_set_app_expiry,
}
