"""모두 다시 읽기와 그 진행 주소."""

from __future__ import annotations

import datetime

from flask import jsonify, request, session

from foms.areas.naver.service.refresh_all import (
    REFRESH_ALL_AUDIT_ACTION,
    REFRESH_ALL_LIMIT,
    refreshable_household_link_ids,
    refreshed_household_counts,
    running_refresh_all,
)
from foms.areas.naver_desk.service.state import PROGRESS_LINK_ID_LIMIT
from foms.core.auth import log_access, login_required, role_required
from foms.core.db import get_db
from foms.services.datetime_kst import now_utc_naive
from foms.services.feature_flags import is_naver_workbench_enabled
from foms.services.jobs.queue import enqueue_naver_refresh
from models import ExternalOrderLink

__all__ = ["NEW_VIEWS"]


@login_required
@role_required(["ADMIN"])
def naver_ingest_refresh_all():
    """**수집된 집 전부**를 네이버에서 다시 읽는다 — NVREPAY-03(읽기 전용).

    단건 :func:`naver_ingest_refresh` 와 나가는 호출이 **같다**(상세 조회뿐, 네이버에
    쓰는 것 없음). 다른 점은 대상이 집 하나가 아니라 **수집 목록 전체**라는 것이다.

    왜 필요한가: 자동 스윕은 네이버가 변경 이벤트를 준 건만 다시 읽는다
    (:func:`claim_watch.refresh_claims`). 이벤트가 안 오는 집은 자동 경로로 **영영**
    안 갱신되고, 그러면 화면의 상태·금액·클레임이 낡은 채로 남는다. 단건 버튼은 그 집
    pane 에 서 있어야 눌러서, "지금 이 목록 전체가 진짜인가"를 확인할 방법이 없었다.

    **ADMIN 전용**이다. 한 번에 수십~수백 집의 상세 조회가 나가므로 '지금 수집'
    (:func:`naver_ingest_run_now`)과 같은 기준으로 묶는다. STAFF·MANAGER 는 각 집의
    `다시 읽기` 를 그대로 쓴다.

    **집 전부를 읽지는 않는다** — :func:`claim_watch.refreshable_household_link_ids` 가
    종결된 집(취소·반품 완료, 구매확정)과 쿨다운 안에 이미 읽은 집을 뺀다. 뺀 수는
    응답에 실어 화면이 말하게 한다(조용한 절단 금지).

    Returns:
        ``{"success": True, "data": {"count", "queued", "failed", "truncated",
        "skipped_done", "skipped_recent", "since"}}``. ``count`` 는 제외를 거친 대상 집
        수, ``queued`` 는 큐에 들어간 수, ``since`` 는 진행 조회
        (:func:`naver_ingest_refresh_progress`)가 기준으로 쓸 시각이다. 큐가 아예 막혀
        하나도 못 넣으면 503. 대상이 0이면 큐를 건드리지 않고 200 으로 그렇게 말한다.
    """

    db = get_db()
    # 큐에 넣기 **전에** 시각을 잡는다 — 뒤에 잡으면 그 사이에 끝난 집이 진행 조회에서
    # 안 끝난 것으로 보인다(폴링이 영원히 안 끝난다).
    since = now_utc_naive()
    link_ids, total, skipped = refreshable_household_link_ids(db, now=since)
    base = {"count": int(total),
            "skipped_done": int(skipped.get("done", 0)),
            "skipped_recent": int(skipped.get("recent", 0)),
            "since": since.isoformat()}
    if not link_ids:
        return jsonify({"success": True,
                        "data": {**base, "queued": 0, "failed": 0, "truncated": False,
                                 "link_ids": []},
                        "error": None})

    user_id = session.get("user_id")
    queued = [link_id for link_id in link_ids if enqueue_naver_refresh(link_id, user_id)]
    failed = len(link_ids) - len(queued)
    if not queued:
        return jsonify({"success": False, "data": None,
                        "error": "작업 큐를 쓸 수 없습니다(REDIS_URL 미설정 또는 큐 장애). "
                                 "잠시 후 다시 시도하세요."}), 503

    log_access(
        f"네이버 전체 다시 읽기 요청 ({len(queued)}집 / 대상 {total}집 · "
        f"종결 {base['skipped_done']}집·최근 {base['skipped_recent']}집 제외)",
        session.get("user_id"),
        # 이 행이 **남의 화면이 읽는 진행 상태의 유일한 원천**이다(NVREPAY-05 T1) —
        # 태그·`queued` 를 바꾸면 다른 관리자 화면이 조용히 빈손이 된다.
        action=REFRESH_ALL_AUDIT_ACTION,
        detail={"queued": len(queued), "total": total, "failed": failed,
                "skipped_done": base["skipped_done"],
                "skipped_recent": base["skipped_recent"]},
    )
    return jsonify({"success": True,
                    "data": {**base, "queued": len(queued), "failed": failed,
                             "truncated": total > REFRESH_ALL_LIMIT,
                             # 진행 조회가 물을 대상이다. 화면이 고른 게 아니라 **서버가
                             # 넣은 것**을 그대로 돌려준다 — 두 목록이 갈리면 진행률이
                             # 영원히 안 찬다.
                             "link_ids": queued},
                    "error": None})


@login_required
@role_required(["ADMIN"])
def naver_ingest_refresh_progress():
    """**전체 다시 읽기**가 어디까지 갔는지 — 읽기 전용 GET, 조회 1회.

    왜 필요한가: 버튼은 큐에 넣고 라벨만 `다시 읽는 중` 으로 바꿔 뒀고, 끝났는지는
    아무도 말하지 않았다. 사람은 그걸 **멈춘 걸로 읽는다**(2026-08-30 운영에서 실제로
    그렇게 읽혀 28초 만에 다시 눌렸다). 벌크 발주확인이 이미 같은 문제를 같은 모양으로
    풀어놨다(:func:`naver_ingest_fulfillment_progress`) — 그 배선을 그대로 따른다.

    판정을 두 벌로 만들지 않는다: 끝난 집의 정의는 "그 집의 상품주문이 ``since`` 이후에
    다시 읽혔다" 하나뿐이고, 시각은 워커가 :func:`claim_watch._refresh_link` 에서 쓰는
    ``claim_sync.refreshed_at`` 를 그대로 본다. 새 상태 저장소를 만들지 않는다.

    Query:
        ``link_ids``: 요청이 큐에 넣은 대표 링크 id(쉼표 구분, 최대
        :data:`PROGRESS_LINK_ID_LIMIT` 개).
        ``since``: 요청 응답이 준 ISO 시각.

    Returns:
        ``{"success": True, "data": {"total", "done", "pending"}}``. 게이트 OFF 는 404,
        인자 누락·형식 오류는 400.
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

    db = get_db()
    ids = ids[:PROGRESS_LINK_ID_LIMIT]
    # 대표 링크가 아니라 **그 집 전체**가 대상이다 — 워커는 형제 상품주문을 같이 읽고
    # `refreshed_at` 도 형제마다 찍힌다. 대표 하나만 보면 끝났는데 안 끝난 것으로 보인다.
    order_nos = [row[0] for row in
                 db.query(ExternalOrderLink.external_order_no)
                 .filter(ExternalOrderLink.id.in_(ids)).distinct().all()]
    if not order_nos:
        return jsonify({"success": True, "data": {"total": 0, "done": 0, "pending": 0},
                        "error": None})
    # 세는 규칙은 남의 화면(:func:`naver_ingest_refresh_running`)과 **같은 함수**다.
    done, total = refreshed_household_counts(db, since, order_nos=order_nos)
    return jsonify({"success": True,
                    "data": {"total": total, "done": done, "pending": total - done},
                    "error": None})


@login_required
@role_required(["ADMIN"])
def naver_ingest_refresh_running():
    """**남이 눌러 놓은** 전체 다시 읽기가 돌고 있나 — 읽기 전용 GET (NVREPAY-05 T1).

    :func:`naver_ingest_refresh_progress` 는 자기가 방금 큐에 넣은 링크 id 를 들고 물어야
    답한다. 그래서 진행 표시가 **누른 브라우저 안에만** 있었다: 다른 관리자가 같은 목록을
    열면 돌고 있는 중인데도 `다시 읽기 45주문` 이라 적혀 있고, 그래서 또 누른다. 한 사람이
    28초 만에 두 번 눌러 낭비된 것과 같은 낭비를 두 사람이 낸다.

    인자 없이 묻는다 — 답은 감사 원장의 **가장 최근 요청**과 워커 스탬프로 만든다
    (:func:`claim_watch.running_refresh_all`). 새 상태 저장소는 없다.

    Returns:
        ``{"success": True, "data": {"running": bool, ...}}``. 돌고 있으면 ``actor``·
        ``total``·``done``·``pending``·``eta``·``elapsed_seconds`` 가 함께 온다.
        게이트 OFF 는 404.
    """

    if not is_naver_workbench_enabled(session.get("user_id")):
        return jsonify({"success": False, "data": None,
                        "error": "이 화면에서는 쓸 수 없습니다."}), 404
    running = running_refresh_all(get_db())
    return jsonify({"success": True,
                    "data": {"running": bool(running), **(running or {})},
                    "error": None})


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "admin.naver_ingest_refresh_all": naver_ingest_refresh_all,
    "admin.naver_ingest_refresh_progress": naver_ingest_refresh_progress,
    "admin.naver_ingest_refresh_running": naver_ingest_refresh_running,
}
