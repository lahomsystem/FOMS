"""한꺼번에 발송 주소."""

from __future__ import annotations

import logging

from flask import jsonify, session

from foms.areas.naver.service.dispatch_preview import build_preview, select_sendable
from foms.areas.naver.service.dispatch_targets import BULK_DISPATCH_LIMIT
from foms.core.auth import log_access, login_required, role_required
from foms.core.db import get_db
from foms.services.datetime_kst import get_today_kst
from foms.services.feature_flags import is_naver_bulk_dispatch_enabled
from foms.core.jobs import enqueue_naver_fulfillment

__all__ = ["NEW_VIEWS"]

logger = logging.getLogger("foms.web.admin.naver_ingest")


@login_required
@role_required(["ADMIN", "MANAGER"])
def naver_ingest_bulk_dispatch_state():
    """오늘 발송할 집과 이미 보낸 집을 센다. 단추를 누른 뒤 화면이 몇 초마다 묻는다.

    발송 띠가 쓰는 :func:`build_preview` 를 그대로 부른다. 여기서 따로 세면 띠와 숫자가 달라진다.
    """
    today = get_today_kst().strftime("%Y-%m-%d")
    return jsonify({"success": True, "error": None,
                    "data": build_preview(get_db(), on_date=today)})


@login_required
@role_required(["ADMIN", "MANAGER"])
def naver_ingest_bulk_dispatch():
    """오늘 실측이 잡힌 네이버 주문의 발송을 집마다 대기열에 넣는다.

    발송은 되돌릴 수 없다. 그래서 보낼 집은 화면이 보낸 목록을 쓰지 않고 서버가 다시 고른다. 집이 한도보다 많아
    잘리면 답과 기록에 그 사실을 남긴다. 네이버는 워커만 부른다.
    """
    if not is_naver_bulk_dispatch_enabled():
        return jsonify({"success": False, "data": None,
                        "error": "일괄 발송처리가 꺼져 있습니다."}), 404

    db = get_db()
    today = get_today_kst().strftime("%Y-%m-%d")
    targets, total = select_sendable(db, on_date=today)
    if not targets:
        return jsonify({"success": True, "error": None,
                        "data": {"date": today, "queued": 0, "sent": [], "total": 0,
                                 "truncated": False, "failed": 0,
                                 "limit": BULK_DISPATCH_LIMIT}})

    actor = session.get("user_id")
    queued = [target.link_id for target in targets
              if enqueue_naver_fulfillment(target.link_id, "dispatch", actor)]
    failed = len(targets) - len(queued)
    if not queued:
        return jsonify({"success": False, "data": None,
                        "error": "작업 큐를 쓸 수 없습니다(REDIS_URL 미설정 또는 큐 장애). "
                                 "지금은 판매자센터에서 처리하세요."}), 503

    truncated = total > len(targets)
    log_access(
        f"네이버 일괄 발송처리 요청 ({len(queued)}집 / 대상 {total}집"
        + (f" · 상한 {BULK_DISPATCH_LIMIT}집으로 잘림" if truncated else "")
        + (f" · 큐 실패 {failed}집" if failed else "") + ")",
        action="NAVER_INGEST_BULK_DISPATCH_ENQUEUE",
        user_id=session.get("user_id"),
        detail={"date": today, "link_ids": queued, "total": total,
                "failed": failed, "truncated": truncated},
    )
    logger.info("[NAVER] 일괄 발송처리 enqueue %s: 요청 %d집 / 대상 %d집 잘림=%s 실패=%d",
                today, len(queued), total, truncated, failed)
    return jsonify({"success": True, "error": None,
                    "data": {"date": today, "queued": len(queued), "sent": queued,
                             "total": total, "truncated": truncated,
                             "failed": failed, "limit": BULK_DISPATCH_LIMIT}})


#: 주소 이름 → 새 주소 함수.
NEW_VIEWS = {
    "admin.naver_ingest_bulk_dispatch_state": naver_ingest_bulk_dispatch_state,
    "admin.naver_ingest_bulk_dispatch": naver_ingest_bulk_dispatch,
}
