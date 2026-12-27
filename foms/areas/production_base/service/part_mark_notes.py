"""도면 표시를 바꾼 기록에 남길 이벤트 내용과 감사 글을 만든다."""

from __future__ import annotations

from typing import Any, Iterable, Optional

from foms.areas.production_base.service import mark_crew as mc
from foms.areas.production_base.service.part_constants import (
    BASIC_ALLOWED_PART,
    MARK_STATE_BASIC,
    MARK_STATE_DONE,
    PRODUCTION_PART_LABELS,
    basic_word,
)
from foms.areas.production_base.service.part_mark_rules import (
    ACTION_BASIC,
    ACTION_JOIN,
    ACTION_RELEASE,
    ACTION_REMOVE,
    ACTION_TAKEOVER,
    MarkDecision,
    MarkSnapshot,
)

#: 이름을 모를 때 감사 글에 적는 말.
NO_HOLDER = "담당 없음"


def actor_name(user: Any) -> Optional[str]:
    """기록에 남길 이름. 사용자가 지워져도 글이 남도록 그때의 이름을 적어 둔다."""
    return getattr(user, "name", None) or getattr(user, "username", None)


def state_words(part: str, state: str, crew: Iterable[dict[str, Any]] = ()) -> str:
    """감사 글에 쓰는 상태 낱말("안 봄" · "작업 필요" · "재단 1/2 완료" · "재단 완료" …). 조립의 기본은 "조립 없음"이다."""
    label = PRODUCTION_PART_LABELS.get(part, part)
    crew = list(crew)
    if state == "NEED":
        done_n = sum(1 for m in crew if mc.is_done(m))
        return f"{label} {done_n}/{len(crew)} 완료" if 0 < done_n < len(crew) else "작업 필요"
    return {"BASIC": basic_word(part), "DONE": f"{label} 완료"}.get(state, "안 봄" if part == BASIC_ALLOWED_PART else "안 고름")


def _brief(crew: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """이벤트에 싣는 짧은 사람 목록 ``[{uid, name, done}]``."""
    return [{"uid": m.get("uid"), "name": m.get("name"), "done": mc.is_done(m)} for m in crew]


def _member_key(item: dict[str, Any]) -> tuple[Any, Any]:
    """사람 칸을 짝짓는 열쇠. 사람 id 이고, 지워진 사용자면 이름이다."""
    uid = item.get("uid")
    return (uid, None) if uid is not None else (None, item.get("name"))


def _flipped(before: Iterable[dict[str, Any]], after: Iterable[dict[str, Any]], actor_id: Any = None) -> list[dict[str, Any]]:
    """이번 쓰기로 완료가 바뀐 남을 찾는다. 새로 완료된 사람이 있으면 그 사람들, 없으면 완료가 꺼진 사람들이다.

    누른 사람 자신의 몫은 '대신' 한 것이 아니므로 뺀다.
    """
    was = {_member_key(m): mc.is_done(m) for m in before}
    now = {_member_key(m): mc.is_done(m) for m in after}
    mine = (actor_id, None) if actor_id is not None else None
    finished = [m for m in after if mc.is_done(m) and not was.get(_member_key(m), False) and _member_key(m) != mine]
    return finished or [m for m in before if mc.is_done(m) and not now.get(_member_key(m), False) and _member_key(m) != mine]


def _holder_name(before: MarkSnapshot, decision: Optional[MarkDecision], after: list[dict[str, Any]],
                 actor_id: Any = None) -> Optional[str]:
    """기록에 "(이름) 대신" 으로 적을 이름. 고른 사람이 있으면 그 사람, 없으면 이번 쓰기로 완료가 바뀐 남이다.

    이미 완료해 둔 사람은 넣지 않는다. 이름은 둘까지 적고 나머지는 "외 n명"이다. 사람 목록이 없는 줄은 줄에 적힌 이름을 쓴다.
    """
    if decision is not None and decision.target_name:
        return decision.target_name
    people = mc.names(_flipped(before.crew, after, actor_id))
    if people:
        return mc.name_line(people)
    if before.state in (MARK_STATE_DONE, MARK_STATE_BASIC):
        return mc.name_line(mc.done_names(before.crew)) or before.done_by_name
    return mc.name_line(mc.names(before.crew)) or before.picked_by_name


def event_payload(entry: dict[str, Any], before: MarkSnapshot, *, part: str, target: str, user: Any, action: str,
                  override: bool, decision: Optional[MarkDecision] = None,
                  crew_after: Iterable[dict[str, Any]] = ()) -> dict[str, Any]:
    """이벤트 ``PRODUCTION_PART_MARKED`` 에 실을 내용. 도면 · 상태와 함께 사람 목록의 앞뒤, 대상, 넘겨받은 사람을 담는다.

    ``action`` 은 시작 · 같이 작업을 바꿔 준 뒤의 실제 누름이다. ``decision`` 은 판정 없이 쓰는 곳(여러 장 한꺼번에 기본)에서는 None.
    """
    payload: dict[str, Any] = {"key": entry["key"], "part": part, "from": before.state, "to": target, "action": action,
                               "override": override, "sheet_id": entry.get("sheet_id"), "domain": "PRODUCTION_DOMAIN",
                               "by_name": actor_name(user)}
    after = list(crew_after)
    if action == ACTION_TAKEOVER:
        uid = decision.target_uid if decision is not None and decision.target_uid is not None else before.picked_by_user_id
        name = decision.target_name if decision is not None and decision.target_name else before.picked_by_name
        payload.update(from_user_id=uid, from_name=name, **_receiver(decision, user))
    if override:  # 남의 몫을 바꿨으면 그 전 담당을 적는다
        payload["holder_name"] = _holder_name(before, decision, after, getattr(user, "id", None))
    if before.crew or after:
        payload.update(holders_before=_brief(before.crew), holders_after=_brief(after))
    if decision is not None and decision.target_name and action in (ACTION_REMOVE, ACTION_RELEASE, ACTION_TAKEOVER):
        payload["target_name"] = decision.target_name
    if decision is not None and decision.joined_late:
        payload["joined_late"] = True
    if before.basic is not None and action != ACTION_BASIC:  # 재단 기본을 누른 사람은 작업하는 사람과 같이 남는다
        payload["basic_name"] = before.basic["name"]
    return payload


def _receiver(decision: Optional[MarkDecision], user: Any) -> dict[str, Any]:
    """담당 바꾸기에서 받은 사람 ``{to_user_id, to_name}``. 받는 사람이 비었으면 누른 사람이다."""
    if decision is not None and decision.to_uid is not None:
        return {"to_user_id": decision.to_uid, "to_name": decision.to_name or None}
    return {"to_user_id": getattr(user, "id", None), "to_name": actor_name(user)}


def holders_before(before: MarkSnapshot) -> list[dict[str, Any]]:
    """누르기 전 사람 목록 ``[{user_id, name, done}]``. 남의 시작 취소 · 완료 취소 알람이 누가 빠졌는지 볼 때 읽는다."""
    return [{"user_id": m.get("uid"), "name": m.get("name"), "done": mc.is_done(m)} for m in before.crew]


def gave_body(order_id: int, key: str, part: str, user: Any, decision: MarkDecision) -> dict[str, Any]:
    """담당 바꾸기 응답의 ``gave``. ``by`` 는 누른 사람, ``from`` 은 자리를 내준 사람(없으면 None), ``to`` 는 받은 사람이다.

    ``self`` 는 누른 사람이 받았는지다. 화면은 이것으로 글을 가르고, 알람은 ``to`` 와 ``from`` 에게 보낸다.
    """
    to = _receiver(decision, user)
    source = None
    if decision.target_uid is not None or decision.target_name:
        source = {"user_id": decision.target_uid, "name": decision.target_name or None}
    return {"order_id": order_id, "drawing_key": key, "part": part,
            "by": {"user_id": getattr(user, "id", None), "name": actor_name(user)}, "from": source,
            "to": {"user_id": to["to_user_id"], "name": to["to_name"]},
            "self": to["to_user_id"] == getattr(user, "id", None)}


def _who(names: Iterable[str]) -> str:
    """감사 글에 적는 이름들. 줄이지 않고 모두 적으며, 없으면 "담당 없음"이다."""
    return " · ".join(names) or NO_HOLDER


def mark_note(part: str, action: str, before: MarkSnapshot, target: str, crew_after: Iterable[dict[str, Any]], *,
              user: Any, override: bool, admin_tail: bool, decision: Optional[MarkDecision] = None) -> str:
    """감사 글 한 줄을 만든다. 나중에 누가 했는지 따질 수 있게 이름은 "외 n명"으로 줄이지 않는다.

    ``action`` 은 실제 누름이고, ``override`` 면 꼬리에 관리자는 "(관리자 덮어쓰기)", 반장은 "(대신 처리)"를 붙인다.
    """
    label = PRODUCTION_PART_LABELS[part]
    after = list(crew_after)
    if action == ACTION_TAKEOVER:
        before_name = (decision.target_name if decision is not None and decision.target_name else before.picked_by_name)
        to = _receiver(decision, user)
        tail = f", {actor_name(user)}" if to["to_user_id"] != getattr(user, "id", None) else ""  # 남에게 줬으면 준 사람을 뒤에 적는다
        return f"{label} 담당 바꿈 ({before_name or NO_HOLDER} → {to['to_name'] or NO_HOLDER}{tail})"
    if action == ACTION_REMOVE:
        who = decision.target_name if decision is not None and decision.target_name else NO_HOLDER
        return f"{label} 시작 취소 ({who}, {actor_name(user)})"
    if action == ACTION_JOIN:
        if decision is not None and decision.joined_late:
            return f"{label} 같이 작업 (먼저 시작: {_who(mc.names(before.crew))})"
        were = mc.names(before.crew) or ([f"기본 {before.basic['name'] or NO_HOLDER}"] if before.basic is not None else [])
        return f"{label} 같이 작업 ({_who(were)} → {_who(mc.names(after))})"
    if action == ACTION_BASIC and after:
        return f"{label} {basic_word(part)} (작업 중: {_who(mc.names(after))})"
    if action == ACTION_RELEASE:
        who = decision.target_name if decision is not None and decision.target_name else before.picked_by_name
        note = f"{label} 시작 취소 ({who or NO_HOLDER})"
    else:
        note = f"{label} {state_words(part, before.state, before.crew)} → {state_words(part, target, after)}"
    if not override:
        return note
    return note + (" (관리자 덮어쓰기)" if admin_tail else " (대신 처리)")
