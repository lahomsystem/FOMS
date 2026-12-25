"""지금 모으기와 그 상태를 묻는 주소."""

from __future__ import annotations

from flask import jsonify, session

from foms.areas.naver.service.run_view import _can_run_now, _run_summary_text, _watermark_rev, _watermark_view
from foms.core.auth import log_access, login_required, role_required
from foms.core.db import get_db
from foms.services.jobs.queue import enqueue_naver_order_sync, get_rq_runtime_status
from models import ExternalOrderLink

__all__ = ["NEW_VIEWS"]


@login_required
@role_required(["ADMIN"])
def naver_ingest_snapshot(link_id: int):
    """채널 원본 응답을 그대로 보여준다(**관리자 전용**).

    실번호·주소가 그대로 들어 있는 개인정보 덩어리라 열람 자체를 감사 원장에 남긴다.
    매핑을 고친 뒤 무엇이 잘못 들어왔는지 대조하는 것이 이 화면의 용도다.
    """
    db = get_db()
    link = (
        db.query(ExternalOrderLink)
        .filter(ExternalOrderLink.id == link_id, ExternalOrderLink.channel == "NAVER")
        .first()
    )
    if link is None:
        return jsonify({"success": False, "data": None, "error": "수집 이력을 찾을 수 없습니다."}), 404
    log_access(
        f"네이버 수집 원본 스냅샷 열람 (link {link_id})",
        session.get("user_id"),
        action="NAVER_INGEST_SNAPSHOT_VIEW",
        detail={"link_id": link_id, "external_id": link.external_id},
    )
    return jsonify({
        "success": True,
        "data": {
            "external_id": link.external_id,
            "sync_status": link.sync_status,
            "failure_reason": link.failure_reason,
            "snapshot": link.raw_snapshot,
        },
        "error": None,
    })


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def naver_ingest_run_now():
    """"지금 수집" — rq 큐에 넣기만 한다(네이버 HTTP 는 WORKER 몫).

    큐가 없으면(REDIS_URL 미설정) 조용히 성공한 척하지 않고 실패를 알린다. 여기서 직접
    HTTP 를 내면 IP 가 달라 차단되므로 폴백은 존재하지 않는다.

    **큐가 살아 있어도 일할 워커가 0대면 넣지 않는다.** 넣으면 job 은 아무도 꺼내지 않는
    큐에 영원히 앉아 있는데 화면은 "넣었습니다"라고 말한다 — 사용자에게는 눌러도 아무 일이
    없는 것과 같고, 사유조차 없어 더 나쁘다. 판정은
    :func:`~foms.services.jobs.queue.get_rq_runtime_status` 하나로 한다
    (``push_sender.enqueue_push_for_notification`` 과 같은 형태).

    응답 ``data.rev`` 는 지금 워터마크의 지문이다(:func:`_watermark_rev`). 화면은 이 값을
    기준점으로 잡고 ``GET /admin/naver-ingest/run-state`` 를 폴링해 값이 바뀌면 수집이
    끝난 것으로 본다.

    Returns:
        성공: ``{"success": True, "data": {"queued", "rev", "worker_count",
        "worker_count_known"}}``. ``worker_count_known`` 이 False 면 ``worker_count`` 의
        0 은 "0대"가 아니라 **"못 셌다"** 는 뜻이다.
        워커 없음(**확실히 0대일 때만**)·큐 장애: 503 + 사람 말로 된 사유.
        ADMIN 도 CS 팀도 아님: 403(2026-11-11 — CS 팀 STAFF · MANAGER 에게 열었다, :func:`_can_run_now`).
    """
    if not _can_run_now():
        return jsonify({"success": False, "data": None,
                        "error": "지금 수집은 관리자와 CS 팀만 쓸 수 있습니다."}), 403
    db = get_db()
    status = get_rq_runtime_status()
    worker_count = int(status.get("worker_count", 0) or 0)
    # **"0대"와 "못 셌다"를 가른다.** ping 은 통했는데 그 직후 ``Worker.count`` 가 실패하는
    # 짧은 창이 실재한다. 예전에는 그 실패가 조용히 0 이 되어, 워커가 멀쩡히 도는데도
    # 화면이 "한 대도 살아 있지 않습니다. WORKER 서비스를 확인하세요"라고 말했다 —
    # 사람을 엉뚱한 곳으로 보내는 문구다(2026-08-26 CEO 지적). 못 셌으면 막지 않고
    # 그대로 넣는다: 진짜로 큐가 죽었다면 바로 아래 enqueue 가 False 를 돌려주고
    # 그때는 "큐 장애"라는 **맞는** 사유가 나간다.
    worker_count_known = bool(status.get("worker_count_known", True))
    if status.get("state") == "reachable" and worker_count_known and worker_count == 0:
        log_access(
            "네이버 주문 수집 수동 실행 실패(워커 없음)",
            session.get("user_id"),
            action="NAVER_INGEST_RUN_NOW",
            detail={"queued": False, "reason": "no_worker", "worker_count": 0},
        )
        return jsonify({
            "success": False,
            "data": None,
            # 큐 내부 사정은 담당자가 쓸 재료가 아니다 — 결과와 출구만 남긴다.
            "error": "수집을 맡을 워커가 없어 넣지 않았습니다. "
                     "WORKER 서비스를 확인한 뒤 다시 시도하세요.",
        }), 503
    # 기준 지문은 **큐에 넣기 전에** 읽는다. enqueue 뒤에 읽으면 그 사이 워커가 스윕을
    # 끝냈을 때 기준점이 이미 새 값이라, 화면은 바뀔 리 없는 값을 90초 동안 지켜본다.
    base_rev = _watermark_rev(_watermark_view(db))
    queued = enqueue_naver_order_sync(dry_run=False)
    log_access(
        "네이버 주문 수집 수동 실행" + ("" if queued else " 실패(큐 없음)"),
        session.get("user_id"),
        action="NAVER_INGEST_RUN_NOW",
        detail={"queued": bool(queued), "worker_count": worker_count,
                "worker_count_known": worker_count_known},
    )
    if not queued:
        return jsonify({
            "success": False,
            "error": "작업 큐에 넣지 못했습니다(REDIS_URL 미설정 또는 큐 장애). "
                     "네이버 호출은 WORKER 에서만 가능하므로 web 직접 실행은 없습니다.",
        }), 503
    return jsonify({"success": True, "error": None, "data": {
        "queued": True,
        "rev": base_rev,
        "worker_count": worker_count,
        "worker_count_known": worker_count_known,
    }})


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def naver_ingest_run_state():
    """수집 워터마크의 현재 상태만 돌려준다 — "지금 수집" 이 끝났는지 묻는 자리.

    "지금 수집" 은 enqueue 로 끝나고 실제 수집은 WORKER 가 몇 초~몇 분 뒤에 한다. 화면이
    F5 를 기다리는 대신 이 경로를 짧게 폴링해 ``rev`` 가 바뀌면 그때 다시 그린다.

    **읽기 전용 GET 이다** — mutation 이 아니라 write manifest 등재도 감사 라벨도 없다.
    다만 실행 이력은 수집 규모를 드러내므로 권한은 "지금 수집" 과 같은 자격(ADMIN + CS 팀,
    :func:`_can_run_now`)으로 묶는다(:func:`naver_ingest_run_now`). 판정은 하지 않는다 — 성공/실패를 어떻게 보여줄지는
    화면 몫이고, 여기서는 워커가 쓴 값과 그 지문만 준다.

    Returns:
        ``{"success": True, "data": {"rev", "last_run_at", "last_summary", "last_error"},
        "error": None}``. ``last_summary`` 는 화면 문구와 같은 한 줄 문자열이다.
        자격 없음: 403.
    """
    if not _can_run_now():
        return jsonify({"success": False, "data": None,
                        "error": "수집 상태는 관리자와 CS 팀만 볼 수 있습니다."}), 403
    db = get_db()
    view = _watermark_view(db)
    return jsonify({"success": True, "error": None, "data": {
        "rev": _watermark_rev(view),
        "last_run_at": str(view.get("last_run_at") or ""),
        "last_summary": _run_summary_text(view.get("last_summary")),
        "last_error": str(view.get("last_error") or ""),
    }})


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "admin.naver_ingest_snapshot": naver_ingest_snapshot,
    "admin.naver_ingest_run_now": naver_ingest_run_now,
    "admin.naver_ingest_run_state": naver_ingest_run_state,
}
