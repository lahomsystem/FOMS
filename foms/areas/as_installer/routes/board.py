"""AS 기사 AS 목록을 자료로 주는 주소."""

from __future__ import annotations

from flask import g, jsonify, request

from foms.api.cs.as_orders import login_required
from foms.areas.as_installer.routes.verdict import _fail
from foms.areas.as_installer.service.board import build_installer_board
from foms.core.db import get_db
from foms.services.construction.as_tab_access import account_sees_as_tab
from foms.services.erp_display import get_today_kst


@login_required
def api_as_installer_board():
    """AS 담당 AS 탭 목록 — ``?view=date|region&week=YYYY-MM-DD&state=open|done``.

    AS 담당 기사님, 그리고 시공팀이 아닌 직원(AS 탭을 원래 보는 사람)이 쓴다. 그 밖 시공팀은 403.
    """
    user = getattr(g, "current_user", None)
    team = str(getattr(user, "team", "") or "").strip().upper()
    if user is None or (team == "CONSTRUCTION" and not account_sees_as_tab(user)):
        return _fail("AS 담당 기사님만 볼 수 있습니다.", 403)
    data = build_installer_board(
        get_db(), user,
        view=str(request.args.get("view") or "date"),
        week=request.args.get("week"),
        state=str(request.args.get("state") or "open"),
        today=get_today_kst(),
    )
    return jsonify({"success": True, "data": data, "error": None})


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "as_installer_board.api_as_installer_board": api_as_installer_board,
}
