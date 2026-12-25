"""네이버 창에서 누른 표시를 저장하는 주소."""

from __future__ import annotations

from typing import Any

from flask import jsonify, request, session
from sqlalchemy.orm.attributes import flag_modified

from foms.areas.naver_dock.service.dock_state import DockStateError, find_link, next_state
from foms.core.auth import log_access, login_required, role_required
from foms.core.db import get_db

__all__ = ["NEW_VIEWS"]


def _refused(message: str, status: int) -> tuple[Any, int]:
    return jsonify({"success": False, "data": None, "error": message}), status


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def naver_ingest_dock_state(link_id: int):
    """옮겨 적었다는 표시와, 추가 상품이 붙을 본품을 저장한다.

    ``checked``(참 · 거짓)와 ``assigned_main``(같은 주문의 상품주문 번호, 주문 전체는 ``"COMMON"``,
    아직 안 정했으면 null) 가운데 보낸 것만 고친다. 네이버 창에 보이는 표시일 뿐이라 주문의 품목과
    규격은 건드리지 않는다. 목록에서 빼는 확인 시각(``reviewed_at``)과도 다른 값이다.
    """
    db = get_db()
    link = find_link(db, link_id)
    if link is None:
        return _refused("수집 이력을 찾을 수 없습니다.", 404)

    body = request.get_json(silent=True) or {}
    if "checked" not in body and "assigned_main" not in body:
        return _refused("checked 또는 assigned_main 이 필요합니다.", 400)
    try:
        state = next_state(db, link, body, user_id=session.get("user_id"))
    except DockStateError as error:
        return _refused(str(error), 400)

    link.triage_state = state
    flag_modified(link, "triage_state")
    db.commit()
    log_access(
        f"네이버 도크 상태 저장 (link {link_id})",
        session.get("user_id"),
        action="NAVER_DOCK_STATE_SET",
        detail={"link_id": link_id, "external_id": link.external_id,
                "checked": state.get("checked"), "assigned_main": state.get("assigned_main")},
    )
    return jsonify({"success": True,
                    "data": {"link_id": link_id,
                             "checked": bool(state.get("checked")),
                             "assigned_main": state.get("assigned_main")},
                    "error": None})


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "admin.naver_ingest_dock_state": naver_ingest_dock_state,
}
