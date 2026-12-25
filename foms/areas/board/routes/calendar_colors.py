"""달력 금액 색을 읽고 저장하는 주소."""

from flask import g, request

from foms.areas.board.schemas.calendar_colors import (
    CalendarColorsConflict,
    CalendarColorsError,
)
from foms.areas.board.service.calendar_colors import (
    colors_version as calendar_colors_version,
)
from foms.areas.board.service.calendar_colors import load_colors as load_calendar_colors
from foms.areas.board.service.calendar_colors import save_colors as save_calendar_colors
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.web.auth import log_access, role_required

#: 달력 칸 색 기준을 바꿀 수 있는 역할(사용자 결정 2026-10-14: 관리자·팀장).
CALENDAR_COLORS_EDIT_ROLES = ("ADMIN", "MANAGER")


def _can_edit_calendar_colors(user) -> bool:
    return bool(user and getattr(user, "role", None) in CALENDAR_COLORS_EDIT_ROLES)


@login_required
def erp_dashboard_calendar_colors_get():
    """달력 칸 색 기준 + 버전(설정 시트가 열 때 읽는다). 근거 docs/specs/2026-10-14-mobile-calendar-amount-colors_SPEC.md"""
    db = get_db()
    return {
        'success': True,
        'data': {'colors': load_calendar_colors(db), 'version': calendar_colors_version(db)},
        'error': None,
    }


@login_required
@role_required(list(CALENDAR_COLORS_EDIT_ROLES))
def erp_dashboard_calendar_colors_save():
    """달력 칸 색 기준 저장 — 회사 전체가 쓰는 한 벌(관리자·팀장).

    통째로 덮어쓴다. 동시 저장은 ``version`` 으로 막는다(뒤에 누른 사람이 앞사람 기준을
    조용히 지우지 않게 409 로 돌려보내고 화면이 새로 불러온다). 주문은 건드리지 않는다.
    """
    payload = request.get_json(silent=True) or {}
    raw_version = payload.get('settings_version')
    try:
        if_match = int(raw_version) if raw_version is not None else None
    except (TypeError, ValueError):
        if_match = None

    db = get_db()
    current_user = getattr(g, 'current_user', None)
    try:
        result = save_calendar_colors(db, value=payload, if_match_version=if_match)
        db.commit()
    except CalendarColorsConflict as exc:
        db.rollback()
        return {'success': False, 'data': {'version': exc.current_version}, 'error': str(exc)}, 409
    except CalendarColorsError as exc:
        db.rollback()
        return {'success': False, 'data': None, 'error': str(exc)}, 400

    log_access(
        "모바일 달력 칸 색 기준 저장",
        getattr(current_user, 'id', None),
        action="MOBILE_CALENDAR_COLORS_SAVE",
        detail={"colors": result["colors"], "version": result["version"]},
    )
    return {'success': True, 'data': result, 'error': None}


NEW_VIEWS = {
    "erp_dashboard.erp_dashboard_calendar_colors_get": erp_dashboard_calendar_colors_get,
    "erp_dashboard.erp_dashboard_calendar_colors_save": erp_dashboard_calendar_colors_save,
}
