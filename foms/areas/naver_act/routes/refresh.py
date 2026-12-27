"""네이버 상태 다시 읽기 주소."""

from __future__ import annotations

from flask import jsonify, session

from foms.areas.naver.service.origin_facts import pending_origin_cleanup
from foms.areas.naver_act.service.refresh_queue import QUEUE_DOWN, queue_refreshes
from foms.areas.naver_desk.service.claim_scope import naver_link
from foms.areas.naver_desk.service.state import household_fulfillment
from foms.core.answers import done, refused
from foms.core.auth import log_access, login_required, role_required
from foms.core.db import get_db
from foms.core.jobs import enqueue_naver_refresh
from foms.services.datetime_kst import now_utc_naive

__all__ = ["NEW_VIEWS"]


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def naver_ingest_refresh(link_id: int):
    """이 집의 주문을 네이버에서 다시 읽는 일을 대기열에 넣는다.

    저절로 도는 읽기는 네이버가 바뀌었다고 알려 준 주문만 본다. 알려 주지 않은 주문은 이 단추로 읽는다. 네이버에
    쓰는 것은 없지만, 새로 찾은 취소 · 반품은 담당과 관리자에게 알림이 간다. 네이버는 워커만 부른다.
    """
    db = get_db()
    link = naver_link(db, link_id)
    if link is None:
        return jsonify({"success": False, "data": None,
                        "error": "수집분을 찾을 수 없습니다."}), 404
    # 대기열에 넣기 전에 읽는다. 넣은 뒤에 읽으면 워커가 그새 끝냈을 때 화면이 바뀐 것을 알아채지 못한다.
    base_state = household_fulfillment(db, link)

    if not enqueue_naver_refresh(link_id, session.get("user_id")):
        return refused(QUEUE_DOWN, 503)

    log_access(
        f"네이버 다시 읽기 요청 (link {link_id})",
        session.get("user_id"),
        action="NAVER_INGEST_REFRESH_ENQUEUE",
        detail={"link_id": link_id},
    )
    return jsonify({"success": True,
                    # err_at 은 누르기 전에 난 실패의 시각이다. 화면이 이 값과 견줘야
                    # 남아 있던 옛 실패를 이번 실패로 잘못 말하지 않는다.
                    "data": {"link_id": link_id, "queued": True,
                             "rev": base_state["rev"],
                             "err_at": base_state["last_error_at"],
                             "sync_at": base_state.get("sync_at", "")},
                    "error": None})


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def naver_ingest_origin_cleanup_refresh():
    """다시 결제한 뒤 아직 정리하지 않은 옛 주문을 모두 다시 읽게 한다.

    우리가 가진 옛 주문의 상태가 낡으면, 손님이 이미 취소한 주문을 살아 있다고 말하게 된다. 읽을 집은 화면이 보낸
    목록을 쓰지 않고 서버가 새로 고른다. 그새 정리된 집이나 남의 집을 읽지 않게 하려는 것이다.
    """
    db = get_db()
    pending = pending_origin_cleanup(db)
    link_ids = [int(row["link_id"]) for row in pending["rows"] if row.get("link_id")]
    # 진행을 물을 때 기준이 되는 시각이다. 대기열에 넣은 뒤에 재면 그새 끝난 집이 영영 안 끝난 것으로 보인다.
    since = now_utc_naive()
    if not link_ids:
        return done({"count": 0, "queued": 0, "failed": 0, "link_ids": [], "since": since.isoformat()})

    queued, failed = queue_refreshes(link_ids, session.get("user_id"))
    if not queued:
        return refused(QUEUE_DOWN, 503)

    log_access(
        f"옛 주문 일괄 다시 읽기 요청 ({len(queued)}집)",
        session.get("user_id"),
        action="NAVER_ORIGIN_CLEANUP_REFRESH_ENQUEUE",
        detail={"link_ids": queued, "failed": failed},
    )
    # 화면은 link_ids 와 since 로 진행을 묻다가 끝나면 스스로 새로 그린다.
    return done({"count": pending["count"], "queued": len(queued), "failed": failed,
                 "link_ids": queued, "since": since.isoformat()})


#: 주소 이름 → 새 주소 함수.
NEW_VIEWS = {
    "admin.naver_ingest_refresh": naver_ingest_refresh,
    "admin.naver_ingest_origin_cleanup_refresh": naver_ingest_origin_cleanup_refresh,
}
