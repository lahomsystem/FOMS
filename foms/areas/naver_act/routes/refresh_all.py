"""모두 다시 읽기와 그 진행 주소."""

from __future__ import annotations

import datetime

from flask import jsonify, request, session

from foms.areas.naver.service.refresh_all import (
    REFRESH_ALL_AUDIT_ACTION,
    REFRESH_ALL_LIMIT,
    refreshable_household_link_ids,
    running_refresh_all,
)
from foms.areas.naver_act.service.refresh_progress import refresh_progress
from foms.areas.naver_act.service.refresh_queue import QUEUE_DOWN, queue_refreshes
from foms.core.answers import done, refused
from foms.core.auth import log_access, login_required, role_required
from foms.core.db import get_db
from foms.services.datetime_kst import now_utc_naive
from foms.services.feature_flags import is_naver_workbench_enabled

__all__ = ["NEW_VIEWS"]


@login_required
@role_required(["ADMIN"])
def naver_ingest_refresh_all():
    """모아 둔 네이버 집을 모두 다시 읽게 한다. 관리자만 쓴다.

    저절로 도는 읽기는 네이버가 바뀌었다고 알려 준 주문만 봐서, 알려 주지 않은 집은 화면의 상태와 금액이 낡는다.
    한 번에 수백 집을 읽을 수 있어 관리자만 누른다. 이미 끝난 집과 방금 읽은 집은 빼고, 뺀 수를 답에 싣는다.
    """
    db = get_db()
    # 진행을 물을 때 기준이 되는 시각이다. 대기열에 넣은 뒤에 재면 그새 끝난 집이 영영 안 끝난 것으로 보인다.
    since = now_utc_naive()
    link_ids, total, skipped = refreshable_household_link_ids(db, now=since)
    base = {"count": int(total),
            "skipped_done": int(skipped.get("done", 0)),
            "skipped_recent": int(skipped.get("recent", 0)),
            "since": since.isoformat()}
    if not link_ids:
        return done({**base, "queued": 0, "failed": 0, "truncated": False, "link_ids": []})

    queued, failed = queue_refreshes(link_ids, session.get("user_id"))
    if not queued:
        return refused(QUEUE_DOWN, 503)

    log_access(
        f"네이버 전체 다시 읽기 요청 ({len(queued)}집 / 대상 {total}집 · "
        f"종결 {base['skipped_done']}집·최근 {base['skipped_recent']}집 제외)",
        session.get("user_id"),
        # 다른 관리자의 화면은 이 기록의 이름과 queued 를 읽어 돌고 있는지 안다.
        action=REFRESH_ALL_AUDIT_ACTION,
        detail={"queued": len(queued), "total": total, "failed": failed,
                "skipped_done": base["skipped_done"],
                "skipped_recent": base["skipped_recent"]},
    )
    # 화면은 link_ids 로 진행을 묻는다. 정말 넣은 것만 준다.
    return done({**base, "queued": len(queued), "failed": failed,
                 "truncated": total > REFRESH_ALL_LIMIT, "link_ids": queued})


@login_required
@role_required(["ADMIN"])
def naver_ingest_refresh_progress():
    """방금 누른 '모두 다시 읽기'가 어디까지 갔는지 센다.

    ``link_ids`` 와 ``since`` 는 누를 때 받은 답에 들어 있던 값이다. 집의 상품주문이 ``since`` 뒤에 모두 다시 읽혔으면
    끝난 집이다.
    """
    if not is_naver_workbench_enabled(session.get("user_id")):
        return jsonify({"success": False, "data": None,
                        "error": "이 화면에서는 쓸 수 없습니다."}), 404
    ids = [int(chunk) for chunk in (request.args.get("link_ids") or "").split(",")
           if chunk.strip().isdigit()]
    raw_since = (request.args.get("since") or "").strip()
    if not ids or not raw_since:
        return jsonify({"success": False, "data": None,
                        "error": "link_ids·since 가 필요합니다."}), 400
    try:
        since = datetime.datetime.fromisoformat(raw_since)
    except ValueError:
        return jsonify({"success": False, "data": None,
                        "error": "since 형식이 올바르지 않습니다."}), 400
    if since.tzinfo is not None:
        since = since.replace(tzinfo=None)

    return done(refresh_progress(get_db(), ids, since))


@login_required
@role_required(["ADMIN"])
def naver_ingest_refresh_running():
    """누가 누른 '모두 다시 읽기'가 지금 돌고 있는지 알려 준다.

    다른 관리자가 이미 돌고 있는 것을 모르고 또 누르는 일을 막는다. 가장 최근의 요청 기록과 워커가 적은 시각으로 안다.
    """
    if not is_naver_workbench_enabled(session.get("user_id")):
        return jsonify({"success": False, "data": None,
                        "error": "이 화면에서는 쓸 수 없습니다."}), 404
    running = running_refresh_all(get_db())
    return jsonify({"success": True,
                    "data": {"running": bool(running), **(running or {})},
                    "error": None})


#: 주소 이름 → 새 주소 함수.
NEW_VIEWS = {
    "admin.naver_ingest_refresh_all": naver_ingest_refresh_all,
    "admin.naver_ingest_refresh_progress": naver_ingest_refresh_progress,
    "admin.naver_ingest_refresh_running": naver_ingest_refresh_running,
}
