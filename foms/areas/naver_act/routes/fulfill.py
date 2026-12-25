"""발주 확인 · 발송 처리 주소."""

from __future__ import annotations

from flask import jsonify, request, session

from foms.areas.naver.service.link_state import FulfillmentError
from foms.areas.naver.service.place_order import clear_failure
from foms.areas.naver_desk.service.claim_scope import _link_by_id
from foms.areas.naver_desk.service.state import _fulfillment_state
from foms.core.auth import log_access, login_required, role_required
from foms.core.db import get_db
from foms.services.jobs.queue import enqueue_naver_fulfillment

__all__ = ["NEW_VIEWS"]


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def naver_ingest_fulfillment(link_id: int):
    """발주확인·발송처리를 **큐에 넣는다** (T16-G).

    네이버 HTTP 는 WORKER 에서만 나간다(커머스API 호출 IP 3슬롯 계약). 여기서 직접 부르면
    등록되지 않은 IP 라 차단된다. 되돌릴 수 없는 조작이라 멱등은 WORKER 쪽 서비스가 맡는다.
    """
    payload = request.get_json(silent=True) or {}
    action = str(payload.get("action") or "").strip().lower()
    if action not in ("confirm", "dispatch"):
        return jsonify({"success": False, "data": None,
                        "error": "작업을 지정하세요(발주확인 또는 발송처리)."}), 400

    # 기준 지문은 **enqueue 앞에서** 잡는다. 뒤에서 잡으면 워커가 이미 끝냈을 때 화면이
    # 뒤집힘을 영원히 못 보고 타임아웃 문구로 접힌다. 화면이 POST 전에 따로 물어보게 하면
    # 그 사이 레이스가 생기고 왕복도 는다 — 레이스가 없는 유일한 지점이 여기다.
    db = get_db()
    link = _link_by_id(db, link_id)
    base_state = _fulfillment_state(db, link) if link is not None else {}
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
                    # rev: 화면이 이 값이 바뀔 때까지 폴링한다(naver_ingest_fulfillment_state).
                    # `err_at` 은 **누르기 직전의 실패 시각**이다. 화면이 이 값과 비교하지
                    # 않으면 이 조작이 성공해도 옛 실패를 "이번 실패"라고 다시 말한다
                    # (2026-09-04 사용자 2차 신고: 취소 승인 성공 직후 '취소 실패' 재진술).
                    "data": {"link_id": link_id, "action": action, "queued": True,
                             "rev": base_rev, "err_at": base_err_at,
                             "sync_at": base_sync_at},
                    "error": None})


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def naver_ingest_fulfillment_clear(link_id: int):
    """실패 기록을 **사람이 확인한 그 작업만** 지운다 (네이버 호출 없음).

    실패 사유는 성공한 재시도가 지운다. 판매자센터에서 손으로 해결한 건은 그 경로가
    없어 빨간 띠가 영원히 남는다 — 사람이 "확인했다"고 닫는 자리다.

    범위는 ``link_id`` 와 **같은 작업으로 실패한 형제들**이다(NVCLAIM-ORDER-01 RC5 2차,
    :func:`fulfillment.clear_failure`). 실패 띠는 집당 한 줄이고 그 줄은 작업 하나만
    말하므로, 집 전체를 지우면 사람이 본 적 없는 반품 실패까지 함께 사라진다 —
    반품 실패 라인에는 ``return`` 축 기록이 없어 그 사유가 유일한 증거다.

    성공 표식은 건드리지 않는다. 다른 작업의 실패가 남았으면 감사에 ``kept`` 로 적는다.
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
        # `kept` 가 0이 아니면 **이 집에 확인 안 된 실패가 남아 있다**는 뜻이다. 원장에
        # 남겨야 나중에 "왜 띠가 다시 떴나"를 화면 밖에서 답할 수 있다.
        detail={"link_id": link_id, "cleared": result["cleared"],
                "kept": result["kept"], "cleared_action": result["action"]},
    )
    return jsonify({"success": True, "data": result, "error": None})


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "admin.naver_ingest_fulfillment": naver_ingest_fulfillment,
    "admin.naver_ingest_fulfillment_clear": naver_ingest_fulfillment_clear,
}
