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
    """오늘 발송처리 상황을 **띠와 같은 값**으로 돌려준다 (NAVER-BULKDISPATCH-02 T2).

    버튼을 누른 뒤 화면이 이걸 몇 초 간격으로 읽어 "요청했습니다"를 "N집 발송 완료"까지
    바꾼다. 사람이 새로고침해서 확인하던 것을 화면이 대신한다 — 1회차 운영에서 새로고침
    뒤에 띠가 통째로 사라져 결과를 알 수 없었던 것이 이 라우트가 생긴 이유다.

    **술어를 새로 만들지 않는다.** :func:`bulk_dispatch.build_preview` 를 그대로 부른다.
    진행률용 판정을 한 벌 더 두면 화면과 워커가 갈렸던 그 결함을 재생산한다.

    읽기 전용이라 감사 기록·매니페스트 등재 대상이 아니다(둘 다 상태 변경 메서드만 본다).
    권한은 실행과 같은 ADMIN·MANAGER — 이 값을 읽는 사람은 버튼을 가진 사람이다.

    Returns:
        ``{"success": True, "data": <build_preview 결과>, "error": None}``.
    """

    today = get_today_kst().strftime("%Y-%m-%d")
    return jsonify({"success": True, "error": None,
                    "data": build_preview(get_db(), on_date=today)})


@login_required
@role_required(["ADMIN", "MANAGER"])
def naver_ingest_bulk_dispatch():
    """오늘 실측한 네이버 건을 **집마다 큐에 넣는다** (NAVER-BULKDISPATCH-01 T4).

    되돌릴 수 없는 조작이라 규율이 셋이다:

    1. **대상은 서버가 다시 계산한다.** 화면이 보낸 목록을 받지 않는다 — 화면이 낡았거나
       조작됐을 때 그대로 네이버로 나간다(옛 주문 정리 라우트가 같은 이유로 그렇게 한다).
    2. **상한**(:data:`bulk_dispatch.BULK_DISPATCH_LIMIT`)에 닿으면 잘린 사실을 응답·로그에
       남긴다. 조용한 절단은 "전부 보냈다"로 읽힌다.
    3. 네이버 HTTP 는 WORKER 에서만 나간다(호출 IP 3슬롯 계약) — web 은 enqueue 만 한다.

    권한은 ADMIN·MANAGER 다. 읽기 전용인 전체 다시 읽기조차 규모를 이유로 ADMIN 인데,
    불가역 조작이 그보다 느슨할 수 없다.

    Returns:
        ``{"success": True, "data": {"date","queued","sent","total","truncated",
        "failed","limit"}}``. 큐가 통째로 죽었으면 503.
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


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "admin.naver_ingest_bulk_dispatch_state": naver_ingest_bulk_dispatch_state,
    "admin.naver_ingest_bulk_dispatch": naver_ingest_bulk_dispatch,
}
