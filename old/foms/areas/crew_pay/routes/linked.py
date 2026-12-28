"""로그인한 계정이 어느 기사님 줄에 붙었는지 찾는다."""

from __future__ import annotations

from typing import Any, Optional

from flask import g

from foms.areas.crew_pay.service.phone_view import settings_value
from foms.areas.crew_pay.service.settings_phone import linked_names_from_value, phone_is_hidden

#: 옛 서랍 메뉴(foms/web/installer_pay.py)도 같은 이름으로 읽는다. 여기서 찾아 두면 서랍이 다시 읽지 않는다.
_G_LINKED_ATTR = "_installer_pay_linked_worker"


def _linked_names(db: Any) -> dict[int, str]:
    """지금 시공비 설정에서 계정이 붙은 기사님 — {계정 번호: 이름}. 폰을 막아 두었으면 빈 표. 설정 값 한 칸만 읽는다."""
    value = settings_value(db)
    return {} if phone_is_hidden(value) else linked_names_from_value(value)


def current_linked_name(db: Any) -> Optional[str]:
    """로그인한 계정이 붙은 기사님 이름(요청당 한 번). 협력사 계정 · 비로그인은 읽지 않고 None."""
    user = getattr(g, "current_user", None)
    if user is None or getattr(user, "partner_org_id", None) is not None:
        return None
    cached = getattr(g, _G_LINKED_ATTR, None)
    if cached is None:
        cached = (_linked_names(db).get(int(user.id)),)
        setattr(g, _G_LINKED_ATTR, cached)
    return cached[0]
