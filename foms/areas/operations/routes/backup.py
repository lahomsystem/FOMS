"""백업 상황판 화면과, 백업이 성공했다고 알려 오는 주소."""

from __future__ import annotations

from typing import Any

from flask import Response, jsonify, render_template, request

from foms.areas.operations.routes.answers import refused
from foms.areas.operations.service.backup import STALE_AFTER_HOURS, evaluate_backup_status, load_heartbeat
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.backup_status import SIGNATURE_HEADER, record_heartbeat, verify_heartbeat_signature
from foms.web.auth import role_required
from models import SecurityLog

__all__ = ["NEW_VIEWS"]


@login_required
@role_required(["ADMIN"])
def backup_status() -> str:
    """마지막 백업이 언제 성공했는지 보여 준다."""
    return render_template(
        "operations/backup.html",
        status=evaluate_backup_status(load_heartbeat(get_db())),
        stale_after_hours=STALE_AFTER_HOURS,
    )


def backup_heartbeat() -> Response | tuple[Response, int]:
    """백업 프로그램이 성공했다고 알려 오면 적어 둔다.

    로그인 대신 서명으로 확인한다. 거절할 때는 어디가 틀렸는지 알려 주지 않는다.
    """
    if not verify_heartbeat_signature(request.get_data() or b"", request.headers.get(SIGNATURE_HEADER, "")):
        return refused("unauthorized", 401)
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return refused("invalid payload", 400)

    db = get_db()
    stored = record_heartbeat(db, payload)
    db.add(_heartbeat_log(stored))
    db.commit()
    return jsonify({"success": True, "data": stored})


def _heartbeat_log(stored: dict[str, Any]) -> SecurityLog:
    """상황판이 정상이었던 근거를 나중에 되짚을 수 있도록 남기는 기록. 사람이 한 일이 아니라 ``user_id`` 는 비운다."""
    return SecurityLog(
        user_id=None,
        action="OPS_BACKUP_HEARTBEAT",
        target_type="OPS",
        message=f"오프사이트 백업 성공 심박 수신: {stored.get('key') or '-'}",
        detail={
            "finished_at": stored.get("finished_at"),
            "size_bytes": stored.get("size_bytes"),
            "toc_entries": stored.get("toc_entries"),
        },
    )


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "admin.backup_status": backup_status,
    "ops_ingest.backup_heartbeat": backup_heartbeat,
}
