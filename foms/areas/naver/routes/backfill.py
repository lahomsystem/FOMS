"""지난 기간 다시 훑기와 앱 만료일 주소."""

from __future__ import annotations

import datetime

from flask import jsonify, request, session

from foms.areas.naver.service.run_view import _expiry_view
from foms.core.auth import log_access, login_required, role_required
from foms.core.db import get_db
from foms.services.datetime_kst import get_today_kst, now_kst
from foms.services.integrations.naver_commerce import app_expiry, backfill as bf
from foms.services.jobs.queue import enqueue_naver_backfill, get_rq_runtime_status

__all__ = ["NEW_VIEWS"]


@login_required
@role_required(["ADMIN"])
def naver_ingest_backfill():
    """"과거 주문 소급 수집" — 구간을 검사하고 rq 큐에 넣기만 한다(실행은 WORKER).

    수집 워터마크는 **앞으로만** 간다. 첫 실행(2026-08-25) 이전에 들어온 네이버 주문은
    FOMS 에 원본이 아예 없고, 원본이 없으면 붙이기 후보에도 일괄 발송 대상에도 나타나지
    않는다 — 붙이기로는 못 메우는 구멍이라 과거를 한 번 긁어와야 한다.

    구간 검사는 **넣기 전에** 여기서 한다. 큐에 들어간 뒤에 거절하면 사람은 "요청했다"는
    말만 듣고 아무 일도 안 일어난 것을 나중에야 안다. 판정 규칙 자체는 서비스와 같은
    함수(:func:`~foms.services.integrations.naver_commerce.backfill.validate_range`)를 쓴다
    — 두 벌이 되면 화면이 통과시킨 구간을 워커가 거절한다.

    "지금 수집" 과 같은 워커 판정 규율을 쓴다(확실히 0대일 때만 막는다).

    Body:
        ``from``·``to``: ``YYYY-MM-DD`` (form 또는 JSON). ``to`` 는 그날 끝까지로 읽는다.

    Returns:
        성공: ``{"success": True, "data": {"queued", "rev", "from", "to"}}``.
        구간 오류: 400. 워커 없음·큐 장애: 503 + 사람 말로 된 사유.
    """

    payload = request.get_json(silent=True) if request.is_json else None
    payload = payload if isinstance(payload, dict) else {}
    raw_from = str(payload.get("from") or request.form.get("from") or "").strip()[:10]
    raw_to = str(payload.get("to") or request.form.get("to") or "").strip()[:10]
    try:
        begin = datetime.datetime.strptime(raw_from, "%Y-%m-%d")
        finish = datetime.datetime.strptime(raw_to, "%Y-%m-%d")
    except ValueError:
        return jsonify({
            "success": False, "data": None,
            "error": "날짜 형식이 올바르지 않습니다. 2026-06-03 처럼 시작일과 종료일을 적어 주세요.",
        }), 400
    # 종료일은 **그날 끝까지**로 읽는다. 날짜만 받아 0시로 두면 사람이 고른 마지막 날이
    # 통째로 빠지고, 그 침묵은 "그날은 주문이 없었다"로 읽힌다.
    finish = finish + datetime.timedelta(days=1) - datetime.timedelta(milliseconds=1)
    now = now_kst()
    try:
        begin, finish = bf.validate_range(begin, finish, now=now)
    except bf.BackfillRangeError as exc:
        return jsonify({"success": False, "data": None, "error": str(exc)}), 400

    db = get_db()
    status = get_rq_runtime_status()
    worker_count = int(status.get("worker_count", 0) or 0)
    worker_count_known = bool(status.get("worker_count_known", True))
    if status.get("state") == "reachable" and worker_count_known and worker_count == 0:
        log_access(
            "네이버 과거 주문 소급 수집 실패(워커 없음)",
            session.get("user_id"),
            action="NAVER_INGEST_BACKFILL_ENQUEUE",
            detail={"queued": False, "reason": "no_worker",
                    "from": begin.isoformat(), "to": finish.isoformat()},
        )
        return jsonify({
            "success": False, "data": None,
            # 큐 내부 사정은 담당자가 쓸 재료가 아니다 — 결과와 출구만 남긴다.
            "error": "수집을 맡을 워커가 없어 넣지 않았습니다. "
                     "WORKER 서비스를 확인한 뒤 다시 시도하세요.",
        }), 503

    base_rev = str(bf.read_state(db).get("rev") or "")
    queued = enqueue_naver_backfill(begin.isoformat(), finish.isoformat())
    log_access(
        "네이버 과거 주문 소급 수집 요청" + ("" if queued else " 실패(큐 없음)"),
        session.get("user_id"),
        action="NAVER_INGEST_BACKFILL_ENQUEUE",
        detail={"queued": bool(queued), "from": begin.isoformat(), "to": finish.isoformat(),
                "worker_count": worker_count, "worker_count_known": worker_count_known},
    )
    if not queued:
        return jsonify({
            "success": False, "data": None,
            "error": "작업 큐에 넣지 못했습니다(REDIS_URL 미설정 또는 큐 장애). "
                     "네이버 호출은 WORKER 에서만 가능하므로 web 직접 실행은 없습니다.",
        }), 503
    return jsonify({"success": True, "error": None, "data": {
        "queued": True,
        "rev": base_rev,
        "from": begin.isoformat(),
        "to": finish.isoformat(),
    }})


@login_required
@role_required(["ADMIN"])
def naver_ingest_backfill_state():
    """소급 수집이 어디까지 갔는지만 돌려준다(읽기 전용 GET).

    백필은 창(하루)마다 커밋하며 진척을 남긴다. 화면은 이 경로를 폴링해 ``rev`` 가 바뀌면
    다시 그린다 — F5 를 기다리게 하면 사람은 멈춘 것으로 읽는다.

    **쓰기가 없다** — write manifest 등재도 감사 라벨도 없다(GET 은 대상 밖). 권한은
    실행과 같은 ADMIN 으로 묶는다.

    Returns:
        ``{"success": True, "data": {"rev", "running", "requested_from", "requested_to",
        "done_through", "last_summary", "last_error", "finished_at"}}``.
    """

    state = bf.read_state(get_db())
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
    """커머스API 앱 인증 만료일을 사람이 적어 둔다 — 만료 경고(T7)의 **입력면**.

    이 값은 API 로 못 읽는다. 커머스API센터 화면의 `인증 기한` 을 사람이 보고 옮겨 적는
    수밖에 없다. 저장 함수(:func:`~foms.services.integrations.naver_commerce.app_expiry.
    set_expiry_date`)는 처음부터 있었는데 **값을 넣을 자리가 화면에 없었다** — 그래서
    운영 카드는 늘 `미등록` 이었고, 만료되면 앱이 자동 휴면되어 수집이 전면 중단되는데도
    D-7 경고가 한 번도 뜰 수 없는 상태였다.

    되돌릴 수 있는 쓰기다(잘못 적었으면 다시 적으면 덮인다). 그래도 감사에는 남긴다 —
    수집이 멈춘 뒤 "누가 언제 무엇으로 바꿨나"를 묻게 되는 값이다.

    날짜가 바뀌면 :func:`set_expiry_date` 가 임계값 알림 이력을 지운다(갱신했으면 다시
    알려야 한다). 여기서 따로 손대지 않는다 — 규칙이 두 벌이 되면 갈린다.

    Body:
        ``expires_on``: ``YYYY-MM-DD`` (form 또는 JSON). 그 밖의 형식은 400.

    Returns:
        성공: ``{"success": True, "data": {"expires_on", "days_left"}, "error": None}``.
        형식 오류·상식 밖 연도: 400 + 사람 말로 된 사유.
    """
    raw = request.form.get("expires_on")
    if raw is None and request.is_json:
        raw = (request.get_json(silent=True) or {}).get("expires_on")
    raw = str(raw or "").strip()[:10]
    try:
        expires_on = datetime.datetime.strptime(raw, "%Y-%m-%d").date()
    except ValueError:
        return jsonify({
            "success": False, "data": None,
            "error": "날짜 형식이 올바르지 않습니다. 2027-02-23 처럼 적어 주세요.",
        }), 400
    # 오타 방지선. 연도 한 자리를 잘못 치면(2207) 화면이 `180일 남음` 대신 66,000일을
    # 말하고 만료 경고는 영원히 안 뜬다 — 조용히 무력화되는 자리라 여기서 막는다.
    today = get_today_kst()
    if not (today - datetime.timedelta(days=365 * 5)
            <= expires_on <= today + datetime.timedelta(days=365 * 5)):
        return jsonify({
            "success": False, "data": None,
            "error": "만료일이 오늘로부터 5년 밖입니다. 연도를 다시 확인해 주세요.",
        }), 400

    db = get_db()

    app_expiry.set_expiry_date(db, expires_on)
    db.commit()
    log_access(
        f"네이버 커머스API 인증 만료일 등록 ({expires_on.isoformat()})",
        session.get("user_id"),
        action="NAVER_INGEST_SET_APP_EXPIRY",
        detail={"expires_on": expires_on.isoformat()},
    )
    # 남은 일수는 화면과 **같은 함수**로 만든다 — 두 벌이 되면 저장 직후 화면과
    # 새로고침한 화면이 다른 수를 말한다.
    return jsonify({"success": True, "error": None, "data": _expiry_view(db)})


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "admin.naver_ingest_backfill": naver_ingest_backfill,
    "admin.naver_ingest_backfill_state": naver_ingest_backfill_state,
    "admin.naver_ingest_set_app_expiry": naver_ingest_set_app_expiry,
}
