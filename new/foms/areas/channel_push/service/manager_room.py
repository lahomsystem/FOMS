"""주문 담당자의 개인방을 찾는다."""

from __future__ import annotations

import re
from typing import Any

from foms.areas.channel_push.service.policy import is_retired_channel_group_id
from foms.services.orders.manager_names import MANAGER_NAMES_SEPARATOR, order_manager_names
from models import User

__all__ = [
    "ManagerRoomLookup",
    "normalize_channel_group_id",
    "resolve_manager_room",
]

# 직원이 붙여 넣는 채널톡 방 주소에서 방 번호가 적힌 자리(…/team-chat/groups/000000).
_GROUP_URL_RE = re.compile(r"/groups/(\d+)")
_DIGITS_RE = re.compile(r"^\d+$")

# 담당자 칸에는 이름을 쉼표나 빗금으로 여럿 적고, 이름 뒤 괄호에 ``(1번)`` 같은 메모를 달기도 한다.
_NAME_SPLIT_RE = re.compile(r"[,/]")
_NAME_NOTE_RE = re.compile(r"\([^)]*\)")


class ManagerRoomLookup:
    """담당자 개인방을 찾은 결과.

    Attributes:
        group_id: 보낼 개인방 번호. 여럿이면 그 첫 번째이고, 없으면 ``None``.
        group_ids: 보낼 개인방 모두. 담당자가 여럿이면 여럿이고, 같은 방은 한 번만 든다.
        manager_name: 찾는 데 쓴 담당자 이름. 담당자가 비어 있으면 빈 글.
        reason: 보내지 못하는 담당자가 있을 때의 까닭. 모두 찾았으면 ``None``.
            ``dormant`` 는 개인방을 등록한 사람이 하나도 없어 이 기능을 쓰지 않는 것,
            ``no_manager`` 는 담당자를 적지 않은 것, ``no_user`` 는 그 이름의 계정이 없는 것,
            ``not_registered`` 는 계정은 있는데 방을 등록하지 않은 것, ``ambiguous`` 는 이름이 같은
            계정들의 방이 서로 다른 것, ``partial`` 은 여럿 가운데 일부만 찾은 것이다.
        message: 화면에 그대로 보여 줄 말. 모두 찾았거나 ``dormant`` 면 ``None``.
        missing_users: 계정을 찾지 못한 담당자 이름들. 담당자 칸만 고치면 풀리는 일이라 보내기 전에 물어본다.
    """

    __slots__ = ("group_id", "group_ids", "manager_name", "reason", "message", "missing_users")

    def __init__(
        self,
        group_id: str | None,
        manager_name: str,
        reason: str | None = None,
        message: str | None = None,
        *,
        group_ids: tuple[str, ...] | None = None,
        missing_users: tuple[str, ...] = (),
    ) -> None:
        self.group_ids = tuple(group_ids) if group_ids is not None else ((group_id,) if group_id else ())
        self.group_id = self.group_ids[0] if self.group_ids else None
        self.manager_name = manager_name
        self.reason = reason
        self.message = message
        self.missing_users = tuple(missing_users)

    def __repr__(self) -> str:  # pragma: no cover - 디버깅 편의
        return (
            f"ManagerRoomLookup(group_ids={self.group_ids!r}, "
            f"manager_name={self.manager_name!r}, reason={self.reason!r})"
        )


def normalize_channel_group_id(raw: Any) -> str:
    """직원이 적은 값에서 채널톡 방 번호만 꺼낸다. 방 주소를 통째로 붙여 넣어도 된다.

    Args:
        raw: 방 번호나 방 주소. 비어 있어도 된다.

    Returns:
        숫자로만 된 방 번호. 비었거나 알아볼 수 없으면 빈 글.

    Raises:
        ValueError: 더는 글을 보내지 않기로 한 방이다.
    """
    text = str(raw or "").strip()
    if not text:
        return ""
    matched = _GROUP_URL_RE.search(text)
    if matched:
        group_id = matched.group(1)
    elif _DIGITS_RE.match(text):
        group_id = text
    else:
        return ""
    if is_retired_channel_group_id(group_id):
        raise ValueError(f"폐기된 채널톡 그룹입니다: {group_id}")
    return group_id


def resolve_manager_room(db, order: Any) -> ManagerRoomLookup:
    """주문 담당자의 개인 도면방을 찾는다.

    Args:
        db: 지금 요청의 세션.
        order: 담당자가 적힌 주문.

    Returns:
        찾은 방, 또는 찾지 못한 까닭과 화면에 보여 줄 말.
    """

    manager_name = str(getattr(order, "manager_name", None) or "").strip()
    users = db.query(User).filter(User.name.isnot(None)).all()

    # 개인방을 등록한 사람이 하나도 없으면 이 기능을 쓰지 않는 것이다. 그때는 보낼 때마다
    # '미등록'이라고 알리지 않는다. 한 사람이라도 등록하면 아래의 안내가 나온다.
    feature_in_use = any(str(u.channel_drawing_group_id or "").strip() for u in users)
    if not feature_in_use:
        return ManagerRoomLookup(None, manager_name, "dormant", None)

    if not manager_name:
        return ManagerRoomLookup(
            None, "", "no_manager", "주문에 담당자가 없어 담당자 개인방은 보내지 않았습니다."
        )

    # 담당자가 여럿인 주문도 ``manager_name`` 칸에는 대표 한 사람만 있다.
    # 명단(``parties.manager.names``)이 있으면 그 사람들의 방을 모두 찾는다.
    listed = _listed_manager_names(order, manager_name)
    if len(listed) > 1:
        return _resolve_several(users, listed, MANAGER_NAMES_SEPARATOR.join(listed))

    whole_name_matches = any(str(u.name or "").strip() == manager_name for u in users)
    names = [manager_name] if whole_name_matches else _split_manager_names(manager_name)
    if len(names) <= 1:
        return _resolve_single(users, names[0] if names else manager_name, manager_name)
    return _resolve_several(users, names, manager_name)


def _listed_manager_names(order: Any, manager_name: str) -> list[str]:
    """주문 문서에 적힌 담당자 명단(``parties.manager.names``). 명단이 없으면 빈 목록."""
    sd = getattr(order, "structured_data", None)
    parties = sd.get("parties") if isinstance(sd, dict) else None
    manager = parties.get("manager") if isinstance(parties, dict) else None
    if not isinstance(manager, dict) or not manager.get("names"):
        return []
    return order_manager_names(sd, manager_name)


def _split_manager_names(manager_name: str) -> list[str]:
    """담당자 칸을 사람 이름으로 나눈다. 괄호에 적은 메모를 지우고 쉼표와 빗금에서 자른다."""
    names: list[str] = []
    for part in _NAME_SPLIT_RE.split(_NAME_NOTE_RE.sub("", manager_name)):
        name = part.strip()
        if name and name not in names:
            names.append(name)
    return names


def _room_of(users: list, name: str) -> tuple[str | None, str | None]:
    """이름 하나의 개인방을 찾는다. ``(방 번호, 찾지 못한 까닭)`` 을 주고, 둘 가운데 하나만 채운다."""
    candidates = [user for user in users if str(user.name or "").strip() == name]
    if not candidates:
        return None, "no_user"
    registered = {
        str(user.channel_drawing_group_id or "").strip()
        for user in candidates
        if str(user.channel_drawing_group_id or "").strip()
    }
    if not registered:
        return None, "not_registered"
    if len(registered) > 1:
        # 한 사람이 계정을 여럿 쓰면 방이 같다. 방이 다르면 다른 사람일 수 있어 아무 데로도 보내지 않는다.
        return None, "ambiguous"
    return registered.pop(), None


def _resolve_single(users: list, name: str, manager_name: str) -> ManagerRoomLookup:
    """담당자가 한 사람일 때 그 사람의 방을 찾는다. 찾지 못하면 까닭마다 다른 말을 준다."""
    group_id, reason = _room_of(users, name)
    if group_id:
        return ManagerRoomLookup(group_id, manager_name)
    if reason == "no_user":
        return ManagerRoomLookup(
            None,
            manager_name,
            "no_user",
            f"담당자 '{manager_name}' 의 사용자 계정이 없어 담당자 개인방은 보내지 않았습니다.",
            missing_users=(name,),
        )
    if reason == "not_registered":
        return ManagerRoomLookup(
            None,
            manager_name,
            "not_registered",
            f"담당자 '{manager_name}' 의 개인 도면방이 등록되어 있지 않아 도면방에만 보냈습니다.",
        )
    return ManagerRoomLookup(
        None,
        manager_name,
        "ambiguous",
        (
            f"담당자 '{manager_name}' 이름의 계정이 서로 다른 개인 도면방을 가리켜 "
            "담당자 개인방은 보내지 않았습니다. 사용자 관리에서 방 번호를 맞춰주세요."
        ),
    )


_SEVERAL_REASON_TEXT = {
    "no_user": "사용자 계정 없음",
    "not_registered": "개인 도면방 미등록",
    "ambiguous": "같은 이름 계정의 방이 서로 다름",
}


def _resolve_several(users: list, names: list[str], manager_name: str) -> ManagerRoomLookup:
    """담당자가 여럿일 때 찾은 방을 모두 모으고, 찾지 못한 사람은 이름마다 까닭을 적는다."""
    group_ids: list[str] = []
    failures: list[tuple[str, str]] = []
    for name in names:
        group_id, reason = _room_of(users, name)
        if group_id:
            if group_id not in group_ids:
                group_ids.append(group_id)
        else:
            failures.append((name, reason or "no_user"))
    missing_users = tuple(name for name, reason in failures if reason == "no_user")
    if not failures:
        return ManagerRoomLookup(None, manager_name, group_ids=tuple(group_ids))
    detail = ", ".join(f"{name}({_SEVERAL_REASON_TEXT[reason]})" for name, reason in failures)
    if not group_ids:
        reason = "no_user" if missing_users else failures[0][1]
        message = f"담당자 '{manager_name}' 중 개인방을 찾은 사람이 없어 도면방에만 보냈습니다 — {detail}."
    else:
        reason = "partial"
        message = f"담당자 '{manager_name}' 중 일부는 개인방으로 보내지 않았습니다 — {detail}."
    return ManagerRoomLookup(
        None,
        manager_name,
        reason,
        message,
        group_ids=tuple(group_ids),
        missing_users=missing_users,
    )
