"""관리자 실행 주소에서 받은 요청을 처리하고 답의 몸과 상태 번호를 만든다.

여기서 네이버를 직접 부르지 않는다. 네이버는 WORKER 에서만 부를 수 있어 web 은 대기열에 넣기만 한다.
"""

from __future__ import annotations

import datetime
from typing import Any

from foms.areas.naver.service import app_expiry, backfill
from foms.areas.naver.service.run_view import _expiry_view, _watermark_rev, _watermark_view
from foms.core.auth import log_access
from foms.core.jobs import enqueue_naver_backfill, enqueue_naver_order_sync, get_rq_runtime_status
from foms.services.datetime_kst import get_today_kst, now_kst

__all__ = ["request_backfill", "request_run_now", "save_app_expiry"]

Answer = tuple[dict[str, Any], int]

_NO_WORKER = "수집을 맡을 워커가 없어 넣지 않았습니다. WORKER 서비스를 확인한 뒤 다시 시도하세요."
_QUEUE_FAILED = ("작업 큐에 넣지 못했습니다(REDIS_URL 미설정 또는 큐 장애). "
                 "네이버 호출은 WORKER 에서만 가능하므로 web 직접 실행은 없습니다.")
_EXPIRY_RANGE = datetime.timedelta(days=365 * 5)


def _refused(error: str, status: int) -> Answer:
    return {"success": False, "data": None, "error": error}, status


def _workers() -> tuple[int, bool, bool]:
    """(워커 수, 셀 수 있었는지, 확실히 0대인지).

    셀 수 없었던 것을 0대로 보면 멀쩡히 도는 워커를 죽었다고 말하게 된다. 그때는 막지 않고 넣는다.
    대기열이 정말 고장 났으면 넣기가 실패해 그 까닭이 나간다.
    """
    status = get_rq_runtime_status()
    count = int(status.get("worker_count", 0) or 0)
    known = bool(status.get("worker_count_known", True))
    return count, known, status.get("state") == "reachable" and known and count == 0


def request_run_now(db, user_id: int | None) -> Answer:
    """"지금 수집"을 대기열에 넣는다.

    일할 워커가 확실히 0대면 넣지 않는다. 넣으면 아무도 꺼내지 않는데 화면은 넣었다고 말하게 된다.

    Returns:
        성공이면 data 에 ``queued`` · ``rev`` · ``worker_count`` · ``worker_count_known`` 을 담은 200.
        ``rev`` 는 넣기 전 수집 상태의 지문이다. 워커가 없거나 넣지 못하면 503.
    """
    worker_count, worker_count_known, no_worker = _workers()
    if no_worker:
        log_access("네이버 주문 수집 수동 실행 실패(워커 없음)", user_id, action="NAVER_INGEST_RUN_NOW",
                   detail={"queued": False, "reason": "no_worker", "worker_count": 0})
        return _refused(_NO_WORKER, 503)
    # 지문은 넣기 전에 읽는다. 넣은 뒤에 읽으면 그사이 끝난 수집의 값이 잡혀 화면이 끝난 줄 모른다.
    base_rev = _watermark_rev(_watermark_view(db))
    queued = enqueue_naver_order_sync(dry_run=False)
    log_access("네이버 주문 수집 수동 실행" + ("" if queued else " 실패(큐 없음)"), user_id,
               action="NAVER_INGEST_RUN_NOW",
               detail={"queued": bool(queued), "worker_count": worker_count,
                       "worker_count_known": worker_count_known})
    if not queued:
        # 이 답에는 data 칸이 없다.
        return {"success": False, "error": _QUEUE_FAILED}, 503
    return {"success": True, "error": None, "data": {
        "queued": True, "rev": base_rev,
        "worker_count": worker_count, "worker_count_known": worker_count_known,
    }}, 200


def _backfill_range(raw_from: str, raw_to: str) -> tuple[datetime.datetime, datetime.datetime]:
    """두 날짜 글자를 다시 훑을 구간으로 바꾼다. 못 읽거나 받지 않는 구간이면 BackfillRangeError 를 낸다."""
    try:
        begin = datetime.datetime.strptime(raw_from, "%Y-%m-%d")
        finish = datetime.datetime.strptime(raw_to, "%Y-%m-%d")
    except ValueError:
        raise backfill.BackfillRangeError(
            "날짜 형식이 올바르지 않습니다. 2026-06-03 처럼 시작일과 종료일을 적어 주세요.") from None
    # 종료일은 그날 끝까지다. 0시로 두면 고른 마지막 날이 통째로 빠진다.
    finish = finish + datetime.timedelta(days=1) - datetime.timedelta(milliseconds=1)
    return backfill.validate_range(begin, finish, now=now_kst())


def request_backfill(db_factory, raw_from: str, raw_to: str, user_id: int | None) -> Answer:
    """지난 주문 다시 훑기를 대기열에 넣는다.

    구간은 넣기 전에 검사한다. 넣은 뒤에 워커가 거절하면 누른 사람은 아무 일도 없던 것을 나중에야 안다.
    검사는 워커와 같은 함수를 써서 화면이 받은 구간을 워커가 거절하지 않게 한다.

    Args:
        db_factory: DB 세션을 주는 함수. 구간이 맞을 때만 부른다.

    Returns:
        성공이면 data 에 ``queued`` · ``rev`` · ``from`` · ``to`` 를 담은 200. 구간이 틀리면 400,
        워커가 없거나 넣지 못하면 503.
    """
    try:
        begin, finish = _backfill_range(raw_from, raw_to)
    except backfill.BackfillRangeError as exc:
        return _refused(str(exc), 400)
    db = db_factory()
    worker_count, worker_count_known, no_worker = _workers()
    span = {"from": begin.isoformat(), "to": finish.isoformat()}
    if no_worker:
        log_access("네이버 과거 주문 소급 수집 실패(워커 없음)", user_id, action="NAVER_INGEST_BACKFILL_ENQUEUE",
                   detail={"queued": False, "reason": "no_worker", **span})
        return _refused(_NO_WORKER, 503)
    base_rev = str(backfill.read_state(db).get("rev") or "")
    queued = enqueue_naver_backfill(span["from"], span["to"])
    log_access("네이버 과거 주문 소급 수집 요청" + ("" if queued else " 실패(큐 없음)"), user_id,
               action="NAVER_INGEST_BACKFILL_ENQUEUE",
               detail={"queued": bool(queued), **span,
                       "worker_count": worker_count, "worker_count_known": worker_count_known})
    if not queued:
        return _refused(_QUEUE_FAILED, 503)
    return {"success": True, "error": None, "data": {"queued": True, "rev": base_rev, **span}}, 200


def save_app_expiry(db_factory, raw: str, user_id: int | None) -> Answer:
    """사람이 옮겨 적은 커머스API 앱 인증 만료일을 저장한다.

    Args:
        db_factory: DB 세션을 주는 함수. 날짜가 맞을 때만 부른다.
        raw: ``YYYY-MM-DD``.

    Returns:
        성공이면 data 에 ``expires_on`` · ``days_left`` 를 담은 200. 형식이 틀리거나 5년 밖이면 400.
    """
    try:
        expires_on = datetime.datetime.strptime(raw, "%Y-%m-%d").date()
    except ValueError:
        return _refused("날짜 형식이 올바르지 않습니다. 2027-02-23 처럼 적어 주세요.", 400)
    # 연도를 잘못 치면 만료 경고가 영영 뜨지 않는다.
    today = get_today_kst()
    if not today - _EXPIRY_RANGE <= expires_on <= today + _EXPIRY_RANGE:
        return _refused("만료일이 오늘로부터 5년 밖입니다. 연도를 다시 확인해 주세요.", 400)

    db = db_factory()
    app_expiry.set_expiry_date(db, expires_on)
    db.commit()
    log_access(f"네이버 커머스API 인증 만료일 등록 ({expires_on.isoformat()})", user_id,
               action="NAVER_INGEST_SET_APP_EXPIRY", detail={"expires_on": expires_on.isoformat()})
    # 남은 날수는 화면과 같은 함수로 만든다.
    return {"success": True, "error": None, "data": _expiry_view(db)}, 200
