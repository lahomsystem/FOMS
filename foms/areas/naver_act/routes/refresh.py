"""네이버 상태 다시 읽기 주소."""

from __future__ import annotations

from flask import jsonify, session

from foms.areas.naver.service.origin_facts import pending_origin_cleanup
from foms.areas.naver_desk.service.claim_scope import _link_by_id
from foms.areas.naver_desk.service.state import _fulfillment_state
from foms.core.auth import log_access, login_required, role_required
from foms.core.db import get_db
from foms.services.datetime_kst import now_utc_naive
from foms.services.jobs.queue import enqueue_naver_refresh

__all__ = ["NEW_VIEWS"]


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def naver_ingest_refresh(link_id: int):
    """이 주문을 네이버에서 **다시 읽는다** — T4(읽기 전용).

    자동 스윕은 네이버가 **변경 이벤트를 줄 때만** 그 건을 다시 읽는다. 이벤트가 안 오는
    건은 자동 경로로 **영영** 못 잡는다(`claim_watch` 머리말이 "취소가 변경 목록에 어떤
    이름으로 실리는지 실물로 확인되지 않았다"고 적어 뒀다). 그 구멍을 사람이 손으로
    메우는 자리다. 5분을 안 기다려도 되는 것은 덤이다.

    **네이버에 쓰는 것은 없다** — 나가는 호출은 상세 조회뿐이다. 그래도 큐를 거치는 이유는
    발송처리와 같다: 커머스API 에 등록된 호출 IP 가 WORKER 것뿐이라 web 에서 내면 차단된다.

    "아무 일도 안 일어난다"는 아니다 — 새로 발견된 취소·반품은 담당자·관리자 알림으로
    나간다(:func:`claim_watch.refresh_household` 참조). 그게 이 버튼의 목적이라 확인 모달은
    두지 않지만, **문구가 그 사실을 숨기지 않는다**.

    Args:
        link_id: 기준 수집 링크 id(그 링크가 속한 **주문 전체**를 다시 읽는다).

    Returns:
        ``{"success": True, "data": {"link_id", "queued", "rev"}}``. ``rev`` 는 화면이
        폴링으로 비교할 기준 지문이다(:func:`_fulfillment_state`). 큐를 쓸 수 없으면 503.
    """

    # 기준 지문은 **enqueue 앞에서** 잡는다 — 뒤에서 잡으면 워커가 이미 끝냈을 때 화면이
    # 뒤집힘을 영원히 못 본다(발송처리와 같은 이유, 같은 자리).
    db = get_db()
    link = _link_by_id(db, link_id)
    if link is None:
        return jsonify({"success": False, "data": None,
                        "error": "수집분을 찾을 수 없습니다."}), 404
    base_state = _fulfillment_state(db, link)

    if not enqueue_naver_refresh(link_id, session.get("user_id")):
        return jsonify({"success": False, "data": None,
                        "error": "작업 큐를 쓸 수 없습니다(REDIS_URL 미설정 또는 큐 장애). "
                                 "잠시 후 다시 시도하세요."}), 503

    log_access(
        f"네이버 다시 읽기 요청 (link {link_id})",
        session.get("user_id"),
        action="NAVER_INGEST_REFRESH_ENQUEUE",
        detail={"link_id": link_id},
    )
    return jsonify({"success": True,
                    # `err_at` 은 **누르기 직전의 실패 시각**이다. 화면이 이 값과 비교해야
                    # 옛 발주확인 실패가 남아 있는 주문에서 "다시 읽기 실패"라고 잘못
                    # 말하지 않는다 — `last_error` 는 명시적으로 지울 때까지 남는 값이다
                    # (2026-08-26 CEO 리뷰 B3).
                    "data": {"link_id": link_id, "queued": True,
                             "rev": base_state["rev"],
                             "err_at": base_state["last_error_at"],
                             "sync_at": base_state.get("sync_at", "")},
                    "error": None})


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def naver_ingest_origin_cleanup_refresh():
    """정리 대기 중인 **옛 주문 전부**를 네이버에서 다시 읽는다 — NVREPAY-02(읽기 전용).

    단건 :func:`naver_ingest_refresh` 와 나가는 호출이 **같다**(상세 조회뿐, 네이버에
    쓰는 것 없음). 다른 점은 대상을 사람이 고르지 않는다는 것이다 — 재결제를 붙인 뒤
    아직 살아 있는 옛 집을 **서버가 다시 세어서** 그 집들만 큐에 넣는다.

    **화면이 보낸 목록을 믿지 않는다.** 클라이언트가 link_id 를 실어 보내면 그 사이에
    정리된 집이나 남의 집을 읽게 할 수 있다. 목록은 여기서 새로 만든다.

    왜 필요한가: 옛 주문의 살아 있음 판정은 **우리 스냅샷**이 근거인데, 자동 스윕은
    네이버가 변경 이벤트를 준 건만 다시 읽는다. 이벤트가 안 오면 영영 낡은 채로 남고,
    화면은 이미 고객이 취소한 주문을 "살아 있습니다"라고 말한다. 불가역 버튼 앞에 서기
    전에 모집단 전체를 한 번에 최신화하는 자리다.

    Returns:
        ``{"success": True, "data": {"count", "queued", "failed"}}``.
        ``count`` 는 정리 대기 집 수, ``queued`` 는 큐에 들어간 수다. 큐가 아예 막혀
        있으면(하나도 못 넣음) 503.
    """

    db = get_db()
    pending = pending_origin_cleanup(db)
    link_ids = [int(row["link_id"]) for row in pending["rows"] if row.get("link_id")]
    # 진행 조회(:func:`naver_ingest_refresh_progress`)가 쓸 기준 시각. **큐에 넣기 전에**
    # 읽는다 — 넣은 뒤에 읽으면 그 사이 워커가 끝낸 건이 기준보다 앞서 영원히 '진행 중'이다
    # (전체 다시 읽기와 같은 규율).
    since = now_utc_naive()
    if not link_ids:
        return jsonify({"success": True,
                        "data": {"count": 0, "queued": 0, "failed": 0,
                                 "link_ids": [], "since": since.isoformat()},
                        "error": None})

    user_id = session.get("user_id")
    queued = [link_id for link_id in link_ids if enqueue_naver_refresh(link_id, user_id)]
    failed = len(link_ids) - len(queued)
    if not queued:
        return jsonify({"success": False, "data": None,
                        "error": "작업 큐를 쓸 수 없습니다(REDIS_URL 미설정 또는 큐 장애). "
                                 "잠시 후 다시 시도하세요."}), 503

    log_access(
        f"옛 주문 일괄 다시 읽기 요청 ({len(queued)}집)",
        session.get("user_id"),
        action="NAVER_ORIGIN_CLEANUP_REFRESH_ENQUEUE",
        detail={"link_ids": queued, "failed": failed},
    )
    return jsonify({"success": True,
                    "data": {"count": pending["count"], "queued": len(queued),
                             "failed": failed,
                             # 화면이 끝을 스스로 알아채는 재료(2026-09-22). 예전에는
                             # 버튼이 "(끝나면 새로고침)"이라 적어 놓고 아무도 새로
                             # 그리지 않았다 — 사람은 멈춘 걸로 읽고 다시 누른다.
                             "link_ids": queued, "since": since.isoformat()},
                    "error": None})


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "admin.naver_ingest_refresh": naver_ingest_refresh,
    "admin.naver_ingest_origin_cleanup_refresh": naver_ingest_origin_cleanup_refresh,
}
