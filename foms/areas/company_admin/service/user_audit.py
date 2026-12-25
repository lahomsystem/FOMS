"""관리자가 사용자 계정에서 무엇을 무엇으로 바꿨는지 기록에 적을 글과 값을 만든다."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, NamedTuple

from foms.areas.company_admin.service import menu_choice_form
from foms.areas.company_admin.service.user_form import PEN_FIELDS
from foms.services.construction.as_installer import stored_as_installer
from foms.services.notifications.choice_catalog import read_off
from foms.services.production.factory_constants import factory_label, stored_production_factory
from foms.services.production.lang import EN, stored_lang
from foms.services.production.part_constants import (
    production_parts_label,
    stored_production_lead,
    stored_production_parts,
)
from models import User

__all__ = ["AUDITED_FIELDS", "UserChange", "describe_change", "snapshot"]

#: 바뀌면 기록에 남기는 칸. 권한 · 소속 · 켜짐 · 아이디에 걸린 것이다. 이 차례대로 적는다.
AUDITED_FIELDS = (
    "username",
    "role",
    "team",
    "is_active",
    "sender_phone",
    "channel_drawing_group_id",
    "production_parts",
    "production_lead",
    "production_factory",
    "production_pen_write",
    "production_pen_first",
    "production_lang",
    "as_installer",
    "notification_off",
    "menu_choice",
)
_EMPTY = "미지정"


class UserChange(NamedTuple):
    """바뀐 칸. ``words`` 는 사람이 읽는 글이고, ``values`` 는 ``{칸: {"from": 옛 값, "to": 새 값}}`` 이다."""

    words: list[str]
    values: dict[str, dict[str, Any]]


def snapshot(user: User) -> dict[str, Any]:
    """기록할 칸의 지금 값.

    뜻이 같은 값은 하나로 맞춘다. 빈 글과 NULL, 끔과 NULL 이 서로 바뀐 것은 바뀐 것으로 적지 않는다.
    """
    pens = {field: getattr(user, field) is True for field in PEN_FIELDS}
    return {
        "username": user.username,
        "role": user.role,
        "team": user.team or None,
        "is_active": user.is_active,
        "sender_phone": user.sender_phone,
        "channel_drawing_group_id": user.channel_drawing_group_id,
        "production_parts": list(stored_production_parts(user)) or None,
        "production_lead": stored_production_lead(user),
        "production_factory": stored_production_factory(user),
        **pens,
        "production_lang": stored_lang(user),
        "as_installer": stored_as_installer(user),
        "notification_off": sorted(read_off(user)) or None,
        "menu_choice": menu_choice_form.stored_value(user),
    }


def describe_change(before: dict[str, Any], after: dict[str, Any]) -> UserChange:
    """고치기 전과 고친 뒤의 :func:`snapshot` 에서 달라진 칸만 추린다."""
    changed = [field for field in AUDITED_FIELDS if before[field] != after[field]]
    return UserChange(
        words=[_words(field, before[field], after[field]) for field in changed],
        values={field: {"from": before[field], "to": after[field]} for field in changed},
    )


def _words(field: str, old: Any, new: Any) -> str:
    if field not in _LABELS:
        return f"{field} {_plain(old)}→{_plain(new)}"
    label, show = _LABELS[field]
    return f"{label} {show(old)} → {show(new)}"


def _plain(value: Any) -> str:
    return _EMPTY if value is None or value == "" else str(value)


def _parts(value: list[str] | None) -> str:
    return production_parts_label(value) or _EMPTY


def _assigned(value: bool) -> str:
    return "지정" if value else "해제"


def _switch(value: bool) -> str:
    return "켬" if value else "끔"


def _lang(value: str | None) -> str:
    return "영어" if value == EN else "한글"


def _notifications(value: list[str] | None) -> str:
    return f"끈 알림 {len(value)}개" if value else "모두 받음"


#: 우리말로 풀어 적는 칸 → (이름, 값을 글로 바꾸는 함수). 나머지 칸은 이름과 값을 그대로 적는다.
_LABELS: dict[str, tuple[str, Callable[[Any], str]]] = {
    "production_parts": ("생산 파트", _parts),
    "production_lead": ("반장", _assigned),
    "production_factory": ("공장", factory_label),
    "production_pen_write": ("펜 기록 쓰기", _switch),
    "production_pen_first": ("생산 기록 먼저 보기", _switch),
    "production_lang": ("생산 화면 언어", _lang),
    "as_installer": ("AS 담당", _assigned),
    "notification_off": ("받을 알림", _notifications),
    "menu_choice": ("보이는 메뉴", menu_choice_form.audit_text),
}
