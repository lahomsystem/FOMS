"""관리자가 사용자를 추가하고 고친다."""

from __future__ import annotations

import logging
from typing import Any

from sqlalchemy.orm import Session, scoped_session
from werkzeug.datastructures import MultiDict

from foms.areas.company_admin.queries.users import find_user_by_username, list_marks_to_do
from foms.areas.company_admin.service.menu_choice_form import TEAM_CHANGED_MESSAGE
from foms.areas.company_admin.service.outcome import Notice, Outcome, Refusal
from foms.areas.company_admin.service.user_audit import UserChange, describe_change, snapshot
from foms.areas.company_admin.service.user_form import (
    EditForm,
    read_edit_form,
    read_factory,
    read_lang,
    read_name,
    read_pen_flags,
    read_room,
    read_sender_phone,
    read_work_fields,
)
from foms.core.auth import ROLES, log_access
from foms.services.production import mark_crew
from foms.services.production.factory_constants import factory_label
from foms.services.production.part_mark_rules import subject_particle
from foms.services.security.password_policy import (
    WeakPasswordError,
    is_password_legacy,
    set_strong_password,
    validate_password_strength,
)
from foms.services.security.session_guard import bump_session_version
from models import User

#: 저장에 실패하면 오류의 종류만 적는다.
logger = logging.getLogger(__name__)

__all__ = ["add_user", "edit_user", "held_marks_note"]

_USERNAME_TAKEN = "이미 사용 중인 아이디입니다."


def add_user(
    db: Session | scoped_session, form: MultiDict[str, str], admin_id: int | None
) -> Outcome:
    """새 계정을 만들고 기록을 남긴다. 만들지 못하면 까닭을 돌려준다."""
    try:
        user = _new_user(db, form)
    except Refusal as refusal:
        return Outcome((Notice(str(refusal), "error"),))
    username = user.username
    try:
        set_strong_password(user, form["password"])
        db.add(user)
        db.commit()
        log_access(f"사용자 추가: {username}", admin_id)
    except Exception as exc:  # noqa: BLE001 — 어떤 오류든 되돌리고, 입력 화면에서 못 했다고 알린다.
        db.rollback()
        logger.warning("사용자 추가 실패: %s", type(exc).__name__)
        return Outcome((Notice("사용자를 추가하지 못했습니다. 잠시 뒤 다시 해 주세요.", "error"),))
    return Outcome((Notice("사용자가 성공적으로 추가되었습니다.", "success"),), is_saved=True)


def _new_user(db: Session | scoped_session, form: MultiDict[str, str]) -> User:
    """폼을 확인하고 아직 저장하지 않은 사용자를 만든다. 저장할 수 없는 값이 있으면 :class:`Refusal` 을 낸다."""
    username, password, role = form.get("username"), form.get("password"), form.get("role")
    team = form.get("team") or None
    if not (username and password and role):
        raise Refusal("모든 필수 입력 필드를 입력해주세요.")
    is_strong, reason = validate_password_strength(password)
    if not is_strong:
        raise Refusal(reason)
    if find_user_by_username(db, username):
        raise Refusal(_USERNAME_TAKEN)
    if role not in ROLES:
        raise Refusal("유효하지 않은 역할입니다.")
    work, factory = read_work_fields(form, team), read_factory(form, team)
    pen_write, pen_first = read_pen_flags(form, team, role)
    return User(
        username=username,
        name=read_name(form),
        role=role,
        team=team,
        production_part=work.first_part,
        production_parts=work.parts,
        production_lead=work.is_lead,
        as_installer=work.is_as_installer,
        production_factory=factory,
        production_pen_write=pen_write,
        production_pen_first=pen_first,
        production_lang=read_lang(form),
        is_active=True,
    )


def edit_user(
    db: Session | scoped_session, user: User, form: MultiDict[str, str], admin_id: int | None
) -> Outcome:
    """계정을 고치고 무엇이 바뀌었는지 기록한다. 고치지 못하면 까닭을 돌려준다.

    ``Outcome.username`` 은 저장하지 못했을 때도 채운다. 부른 쪽이 로그인 정보의 아이디를 맞출 때 쓴다.
    """
    before = snapshot(user)
    try:
        asked = read_edit_form(db, user, form)
        username = _rename(db, user, asked.username)
    except Refusal as refusal:
        return _refused(refusal, [], None)
    notices: list[Notice] = []
    try:
        _save(db, user, form, asked, before, admin_id, notices)
    except Refusal as refusal:
        if refusal.should_undo:
            db.rollback()
        return _refused(refusal, notices, username)
    except Exception as exc:  # noqa: BLE001 — 어떤 오류든 되돌리고, 수정 화면에서 못 했다고 알린다.
        db.rollback()
        logger.warning("사용자 수정 실패: %s", type(exc).__name__)
        notices.append(Notice("사용자 정보를 저장하지 못했습니다. 고친 내용을 다시 적고 저장해 주세요.", "error"))
        return Outcome(tuple(notices), username=username)
    return Outcome(tuple(notices), is_saved=True, username=username)


def _refused(refusal: Refusal, notices: list[Notice], username: str | None) -> Outcome:
    return Outcome(
        (*notices, Notice(str(refusal), "error")),
        username=username,
        notification_off=refusal.notification_off,
        menu_on=refusal.menu_on,
    )


def _rename(db: Session | scoped_session, user: User, username: str) -> str | None:
    """로그인 아이디를 바꾸고 새 아이디를 돌려준다. 비워 두었거나 그대로면 None 이다."""
    if not username or username == user.username:
        return None
    if not 2 <= len(username) <= 64:
        raise Refusal("사용자 아이디는 2~64자여야 합니다.")
    if find_user_by_username(db, username):
        raise Refusal(_USERNAME_TAKEN)
    user.username = username
    return username


def _save(
    db: Session | scoped_session,
    user: User,
    form: MultiDict[str, str],
    asked: EditForm,
    before: dict[str, Any],
    admin_id: int | None,
    notices: list[Notice],
) -> None:
    """비밀번호와 칸을 고쳐 저장하고 기록한다. 안내는 띄울 차례대로 ``notices`` 에 더한다."""
    user_id = user.id
    is_password_set = _change_password(user, form.get("new_password"), asked, notices)
    _fill(user, form, asked)
    # 저장하고 나면 값을 다시 읽어야 하므로, 바뀐 것은 저장하기 전에 추려 둔다.
    after = snapshot(user)
    change = describe_change(before, after)
    is_moved = before["production_factory"] != after["production_factory"]
    moved_note = held_marks_note(db, user, before["production_factory"]) if is_moved else None
    db.commit()
    _log_edit(user_id, change, admin_id, is_password_set=is_password_set)
    notices.append(Notice("사용자 정보가 성공적으로 업데이트되었습니다.", "success"))
    if asked.menu.is_team_changed and before["menu_choice"] is not None:
        notices.append(Notice(TEAM_CHANGED_MESSAGE, "info"))
    if moved_note:
        notices.append(Notice(moved_note, "info"))


def _change_password(
    user: User, password: str | None, asked: EditForm, notices: list[Notice]
) -> bool:
    """새 비밀번호를 적었으면 바꾸고 True 를 돌려준다.

    Raises:
        Refusal: 비밀번호가 약하거나, 옛 방식 비밀번호로 꺼져 있던 계정을 새 비밀번호 없이 켜려 한다.
    """
    if password:
        try:
            set_strong_password(user, password)
        except WeakPasswordError as exc:
            raise Refusal(str(exc), should_undo=True) from exc
        notices.append(Notice("비밀번호가 변경되었습니다.", "success"))
    elif asked.is_active and not user.is_active and is_password_legacy(user):
        raise Refusal(
            "비활성 상태의 기존(legacy) 계정을 다시 활성화하려면 "
            "강력한 새 비밀번호를 함께 설정해야 합니다.",
            should_undo=True,
        )
    return bool(password)


def _fill(user: User, form: MultiDict[str, str], asked: EditForm) -> None:
    """확인을 마친 값을 사용자 칸에 적는다. 역할이나 팀이 바뀌면 이미 열려 있는 로그인을 모두 끊는다."""
    if (user.role, user.team or None) != (asked.role, asked.team):
        bump_session_version(user)
    user.name = asked.name
    user.role = asked.role
    user.team = asked.team
    user.production_parts, user.production_part = asked.work.parts, asked.work.first_part
    user.production_lead = asked.work.is_lead
    user.as_installer = asked.work.is_as_installer
    user.production_pen_write, user.production_pen_first = read_pen_flags(
        form, asked.team, asked.role, user
    )
    user.production_factory = asked.factory
    user.production_lang = read_lang(form, user)
    if asked.notifications.is_shown:
        user.notification_off = asked.notifications.off
    if asked.menu.is_shown:
        user.menu_choice = asked.menu.value
    user.is_active = asked.is_active
    user.sender_phone = read_sender_phone(form)
    user.channel_drawing_group_id = read_room(form)


def held_marks_note(db: Session | scoped_session, user: User, old_factory: int) -> str | None:
    """공장을 바꾼 사람이 옛 공장에서 작업 중인 장이 있으면 알려 줄 글. 없으면 None 이다."""
    shares = (
        mark_crew.share_of(mark_crew.crew_of(mark), user.id) for mark in list_marks_to_do(db, user.id)
    )
    held = sum(1 for share in shares if share == mark_crew.SHARE_HELD)
    if not held:
        return None
    old = factory_label(old_factory)
    return (
        f"{subject_particle(user.name or user.username)} {old}에서 작업 중인 장이 {held}장 있어요. "
        f"그대로 두면 {old} 사람이 [담당 바꾸기]로 이어서 해요."
    )


def _log_edit(
    user_id: int, change: UserChange, admin_id: int | None, *, is_password_set: bool
) -> None:
    """무엇이 바뀌었는지 남긴다. 비밀번호를 바꾼 일은 따로 한 줄 더 남기되 값은 적지 않는다."""
    log_access(
        f"사용자 #{user_id} 수정: {', '.join(change.words)}"
        if change.words
        else f"사용자 #{user_id} 정보 수정",
        admin_id,
        action="USER_UPDATE",
        target_type="user",
        target_id=user_id,
        detail={"changes": change.values} if change.values else None,
    )
    if is_password_set:
        log_access(
            f"사용자 #{user_id} 비밀번호 재설정(관리자 #{admin_id})",
            admin_id,
            action="USER_PASSWORD_RESET",
            target_type="user",
            target_id=user_id,
        )
