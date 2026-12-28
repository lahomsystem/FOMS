"""발주 확인 · 발송 처리 주소."""

from __future__ import annotations

from flask import jsonify, request, session

from foms.areas.naver.service.link_state import FulfillmentError
from foms.areas.naver.service.place_order import clear_failure
from foms.areas.naver_desk.service.claim_scope import naver_link
from foms.areas.naver_desk.service.state import household_fulfillment
from foms.core.auth import log_access, login_required, role_required
from foms.core.db import get_db
from foms.core.jobs import enqueue_naver_fulfillment

__all__ = ["NEW_VIEWS"]


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def naver_ingest_fulfillment(link_id: int):
    """발주 확인이나 발송 처리를 대기열에 넣는다.

    네이버는 등록한 IP 에서 온 요청만 받아서 워커만 네이버를 부를 수 있다. 같은 일을 두 번 넣어도 한 번만 보내는 것은
    워커가 맡는다.
    """
    payload = request.get_json(silent=True) or {}
    action = str(payload.get("action") or "").strip().lower()
    if action not in ("confirm", "dispatch"):
        return jsonify({"success": False, "data": None,
                        "error": "작업을 지정하세요(발주확인 또는 발송처리)."}), 400

    # 지금 상태는 대기열에 넣기 전에 읽는다. 넣은 뒤에 읽으면 워커가 그새 끝냈을 때 화면이 바뀐 것을 알아채지 못한다.
    db = get_db()
    link = naver_link(db, link_id)
    base_state = household_fulfillment(db, link) if link is not None else {}
    base_rev = base_state.get("rev", "")
    base_err_at = base_state.get("last_error_at", "")
    base_sync_at = base_state.get("sync_at", "")

    queued = enqueue_naver_fulfillment(link_id, action, session.get("user_id"))
    if not queued:
        return jsonify({"success": False, "data": None,
                        "error": "작업 큐를 쓸 수 없습니다(REDIS_URL 미설정 또는 큐 장애). "
                                 "지금은 판매자센터에서 처리하세요."}), 503

    label = "발주확인" if action == "confirm" else "발송처리"
    log_access(
        f"네이버 {label} 요청 (link {link_id})",
        session.get("user_id"),
        action="NAVER_INGEST_FULFILLMENT_ENQUEUE",
        detail={"link_id": link_id, "action": action},
    )
    return jsonify({"success": True,
                    # 화면은 rev 가 바뀔 때까지 되풀이해 묻는다. err_at 은 누르기 전에 난 실패의 시각이다.
                    # 화면이 이 값과 견줘야 옛 실패를 이번 실패로 잘못 말하지 않는다.
                    "data": {"link_id": link_id, "action": action, "queued": True,
                             "rev": base_rev, "err_at": base_err_at,
                             "sync_at": base_sync_at},
                    "error": None})


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def naver_ingest_fulfillment_clear(link_id: int):
    """사람이 확인한 실패 기록을 지운다. 네이버는 부르지 않는다.

    실패 기록은 다시 해서 성공해야 지워진다. 판매자센터에서 직접 해결한 건은 그럴 일이 없어 여기서 지운다.
    같은 집에서 같은 작업으로 실패한 줄만 지운다. 화면의 실패 띠는 작업 하나만 말하므로, 다 지우면 사람이 보지 못한
    다른 실패까지 사라진다.
    """
    db = get_db()
    try:
        result = clear_failure(db, link_id=link_id, actor_user_id=session.get("user_id"))
    except FulfillmentError as exc:
        return jsonify({"success": False, "data": None, "error": str(exc)}), 404
    db.commit()
    log_access(
        f"네이버 발주확인·발송처리 실패 기록 지움 (link {link_id})",
        session.get("user_id"),
        action="NAVER_INGEST_FULFILLMENT_CLEAR",
        # kept 는 이 집에 남은 다른 작업의 실패 수다. 띠가 왜 다시 떴는지 나중에 알 수 있게 적는다.
        detail={"link_id": link_id, "cleared": result["cleared"],
                "kept": result["kept"], "cleared_action": result["action"]},
    )
    return jsonify({"success": True, "data": result, "error": None})


#: 주소 이름 → 새 주소 함수.
NEW_VIEWS = {
    "admin.naver_ingest_fulfillment": naver_ingest_fulfillment,
    "admin.naver_ingest_fulfillment_clear": naver_ingest_fulfillment_clear,
}
