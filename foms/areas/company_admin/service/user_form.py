"""사용자 추가 · 수정 · 가입 승인 폼에서 저장할 값을 읽는다. 저장은 하지 않는다."""

from __future__ import annotations

import re
from dataclasses import dataclass
from types import SimpleNamespace

from sqlalchemy.orm import Session, scoped_session
from werkzeug.datastructures import MultiDict

from foms.areas.company_admin.service.menu_choice_form import MenuPick, read_menu_pick
from foms.areas.company_admin.service.outcome import Refusal
from foms.core.auth import ROLES
from foms.services.channel_manager_room import normalize_channel_group_id
from foms.services.construction.as_installer import as_installer_for_team
from foms.services.notifications.choice_catalog import ALL_ITEM_KEYS, normalize_off, validate_off
from foms.services.production.factory_constants import normalize_factory, production_factory_for_team
from foms.services.production.lang import KO, column_value, normalize_lang, stored_lang
from foms.services.production.part_constants import (
    normalize_production_parts,
    pen_flag_for,
    production_lead_for_team,
    production_part_columns,
)
from models import User

__all__ = [
    "PEN_FIELDS",
    "EditForm",
    "NotificationPick",
    "WorkFields",
    "read_as_installer",
    "read_edit_form",
    "read_factory",
    "read_lang",
    "read_name",
    "read_notifications",
    "read_parts",
    "read_pen_flags",
    "read_room",
    "read_sender_phone",
    "read_work_fields",
]

#: 펜 기록 체크칸 둘. 폼의 이름과 사용자 칸 이름이 같다.
PEN_FIELDS = ("production_pen_write", "production_pen_first")
_DEFAULT_NAME = "사용자"


@dataclass(frozen=True)
class WorkFields:
    """생산팀과 시공팀에만 있는 칸. 다른 팀이면 모두 비어 있다."""

    parts: list[str] | None
    first_part: str | None
    is_lead: bool | None
    is_as_installer: bool | None


@dataclass(frozen=True)
class NotificationPick:
    """받을 알림 칸에서 고른 것. 화면에 칸이 없었으면 ``is_shown`` 이 False 다."""

    is_shown: bool
    off: list[str] | None = None


@dataclass(frozen=True)
class EditForm:
    """사용자 수정 폼에서 저장하기 전에 확인을 마친 값."""

    name: str
    role: str
    team: str | None
    is_active: bool
    username: str
    work: WorkFields
    factory: int | None
    notifications: NotificationPick
    menu: MenuPick


def read_edit_form(
    db: Session | scoped_session, user: User, form: MultiDict[str, str]
) -> EditForm:
    """수정 폼을 읽고 확인한다. ``user`` 는 고치지 않는다.

    Raises:
        Refusal: 저장할 수 없는 값이 있다.
    """
    role, team = form.get("role"), form.get("team") or None
    is_active = form.get("is_active") == "on"
    if not role:
        raise Refusal("역할은 필수 입력 필드입니다.")
    if role not in ROLES:
        raise Refusal("유효하지 않은 역할입니다.")
    work, factory = read_work_fields(form, team), read_factory(form, team)
    notifications = read_notifications(db, form, user.id, role=role, is_active=is_active)
    menu = read_menu_pick(
        form, user, role=role, team=team, is_active=is_active, as_installer=work.is_as_installer
    )
    return EditForm(
        name=read_name(form),
        role=role,
        team=team,
        is_active=is_active,
        username=(form.get("username") or "").strip(),
        work=work,
        factory=factory,
        notifications=notifications,
        menu=menu,
    )


def read_name(form: MultiDict[str, str]) -> str:
    """이름 칸. 비워 두면 '사용자'로 적는다."""
    return (form.get("name") or "").strip() or _DEFAULT_NAME


def read_work_fields(form: MultiDict[str, str], team: str | None) -> WorkFields:
    """생산 파트 · 반장 · AS 담당 칸. ``team`` 은 함께 저장할 팀이다.

    Raises:
        Refusal: 화면에 없는 생산 파트를 보냈다.
    """
    parts, first_part = read_parts(form, team)
    return WorkFields(
        parts=parts,
        first_part=first_part,
        is_lead=production_lead_for_team(team, form.get("production_lead") == "on"),
        is_as_installer=read_as_installer(form, team),
    )


def read_as_installer(form: MultiDict[str, str], team: str | None) -> bool | None:
    """'AS 담당' 체크칸. 시공팀이 아니면 비운다."""
    return as_installer_for_team(team, form.get("as_installer") == "on")


def read_parts(form: MultiDict[str, str], team: str | None) -> tuple[list[str] | None, str | None]:
    """'생산 파트' 체크칸에서 (파트 목록, 첫 파트)를 만든다. 생산팀이 아니면 둘 다 비운다.

    예전 화면은 ``production_part`` 하나만 보낸다. 새 이름이 없고 이 이름이 있으면 그 하나로 읽는다.

    Raises:
        Refusal: 화면에 없는 파트를 보냈다.
    """
    values = form.getlist("production_parts")
    if not values and "production_part" in form:
        values = [form["production_part"]]
    try:
        return production_part_columns(team, normalize_production_parts(values))
    except ValueError as exc:
        raise Refusal(str(exc)) from exc


def read_factory(form: MultiDict[str, str], team: str | None) -> int | None:
    """'공장' 칸. 생산팀의 2공장만 2 로 적고 나머지는 비운다.

    Raises:
        Refusal: 화면에 없는 공장을 보냈다.
    """
    try:
        return production_factory_for_team(team, normalize_factory(form.get("production_factory")))
    except ValueError as exc:
        raise Refusal(str(exc)) from exc


def read_pen_flags(
    form: MultiDict[str, str], team: str | None, role: str | None, user: User | None = None
) -> tuple[bool | None, bool | None]:
    """펜 기록 체크칸 둘. 생산팀이나 관리자가 아니면 비운다.

    화면에 칸이 없었으면 끈 것이 아니므로 ``user`` 에 저장된 값을 지킨다. 새 계정은 꺼진 채로 만든다.
    """
    is_shown = "production_pen_fields" in form or any(field in form for field in PEN_FIELDS)
    write, first = (
        form.get(field) == "on" if is_shown else getattr(user, field, None) is True
        for field in PEN_FIELDS
    )
    return pen_flag_for(team, role, write), pen_flag_for(team, role, first)


def read_lang(form: MultiDict[str, str], user: User | None = None) -> str | None:
    """'생산 화면 언어' 칸. 영어만 적고 한글이나 모르는 값은 비운다. 화면에 칸이 없었으면 저장된 값을 지킨다."""
    if "production_lang" not in form:
        return stored_lang(user)
    return column_value(normalize_lang(form.get("production_lang")) or KO)


def read_notifications(
    db: Session | scoped_session,
    form: MultiDict[str, str],
    user_id: int,
    *,
    role: str,
    is_active: bool,
) -> NotificationPick:
    """'받을 알림' 체크칸. 끈 것만 저장하므로 새 알림이 생겨도 켜진 채로 시작한다.

    Raises:
        Refusal: 관리자 한 명은 받아야 하는 알림을 마지막 사람이 끄려 한다.
    """
    if form.get("notif_form_present") != "1":
        return NotificationPick(is_shown=False)
    turned_on = set(form.getlist("notif_on"))
    off = normalize_off([key for key in ALL_ITEM_KEYS if key not in turned_on])
    after_saving = SimpleNamespace(id=user_id, role=role, is_active=is_active)
    if problem := validate_off(db, after_saving, off):
        raise Refusal(problem, notification_off=frozenset(off or ()))
    return NotificationPick(is_shown=True, off=off)


def read_sender_phone(form: MultiDict[str, str]) -> str | None:
    """개인 발신번호에서 숫자만 남긴다. 비어 있으면 대표번호로 보낸다."""
    return re.sub(r"\D", "", form.get("sender_phone") or "") or None


def read_room(form: MultiDict[str, str]) -> str | None:
    """담당자 도면방 번호. 방 주소를 통째로 붙여 넣어도 번호만 남긴다.

    Raises:
        Refusal: 방 번호도 방 주소도 아니다.
    """
    room = (form.get("channel_drawing_group_id") or "").strip()
    try:
        room_id = normalize_channel_group_id(room)
    except ValueError as exc:
        raise Refusal(str(exc)) from exc
    if room and not room_id:
        raise Refusal("담당자 도면방은 방 번호이거나 방 주소여야 합니다. 예: 567922")
    return room_id or None
