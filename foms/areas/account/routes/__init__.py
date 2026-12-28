"""로그인 구역의 주소와 새 view 를 잇는 표."""

from __future__ import annotations

from foms.areas.account.routes import join, profile, session

__all__ = ["NEW_VIEWS"]

#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "auth.login": session.login,
    "auth.logout": session.logout,
    "auth.switch_user": session.switch_user,
    "auth.switch_back": session.switch_back,
    "auth.register": join.register,
    "auth.password_reset_request": join.password_reset_request,
    "auth.profile": profile.profile,
}
