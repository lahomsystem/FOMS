"""부품 표시를 바꾸는 주소와, 바꾸기 전에 물어보는 주소."""

from __future__ import annotations

from typing import Any

from flask import g, request

from foms.areas.production_base.service import floor_alarm
from foms.areas.production_base.service.factory_scope import factory_gate
from foms.areas.production_base.service.mark_crew import SHARE_VALUES
from foms.areas.production_base.service.part_access import (
    VIEW_ADMIN,
    VIEW_PART,
    VIEW_SUB,
    part_account_parts,
    part_view_mode,
)
from foms.areas.production_base.service.part_card_crew import attach_crew
from foms.areas.production_base.service.part_constants import (
    BASIC_ALLOWED_PARTS,
    PRODUCTION_PART_KEYS,
    VIEW_ONLY_PARTS,
    basic_word,
)
from foms.areas.production_base.service.part_mark_rules import (
    ACTION_BASIC,
    ACTION_CHECK,
    ACTION_RELEASE,
    ACTION_REMOVE,
    ACTION_TAKEOVER,
    ACTION_UNDO,
    GIVE_FORBIDDEN,
    GIVE_FORBIDDEN_MESSAGE,
    MARK_ACTIONS,
    SEEN_BY_UNSET,
    SEEN_VALUES,
)
from foms.areas.production_base.service.part_mark_write import (
    MarkRefusal,
    MarkRequest,
    check_order,
    current_entry,
    mark_one,
)
from foms.areas.production_base.service.part_receivers import (
    list_people,
    order_and_mark,
)
from foms.areas.production_marks.queries.part_mark_bulk import bulk_basic
from foms.areas.production_marks.routes.part_mark_answers import run_read, run_write
from foms.services.orders.drawing_factory import sheet_factory

#: 한 번에 바꿀 수 있는 도면 수. 화면 하나가 보여 주는 카드 수와 같다.
BULK_MAX_ITEMS = 200

#: '기본'이나 '조립 없음'이 없는 파트(엣지 · 검수)에 그 요청이 왔을 때의 거절.
BASIC_NOT_ALLOWED = "BASIC_NOT_ALLOWED"
BASIC_NOT_ALLOWED_MESSAGE = "이 파트에는 없는 처리예요."

#: PC 의 [완료 처리](``check``)는 반장과 관리자만 누른다.
CHECK_FORBIDDEN_MESSAGE = "[완료 처리]는 반장이나 관리자만 할 수 있어요."

#: 미리 물어볼 수 있는 취소 셋: 내 시작 취소, 남의 시작 취소, 완료나 기본 취소.
PREVIEW_ACTIONS: tuple[str, ...] = (ACTION_RELEASE, ACTION_REMOVE, ACTION_UNDO)
_PREVIEW_TEXT_ARGS = ("drawing_key", "part", "action", "seen", "seen_me")
_PREVIEW_ID_ARGS = ("order_id", "seen_by", "target_user_id")


def _with_crew(data: dict[str, Any], user: Any) -> dict[str, Any]:
    """답에 실은 표시마다 함께 일하는 사람 이름과 누른 사람의 몫을 붙인다."""
    attach_crew(data.get("mark"), user)
    for item in data.get("applied") or []:
        attach_crew(item, user)
    for item in data.get("skipped") or []:
        attach_crew(item.get("mark"), user)
    return data


def _int_id(value: Any) -> int:
    """주문 번호. 양의 정수가 아니면 거절한다."""
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise MarkRefusal(400, "BAD_REQUEST", "주문 번호가 올바르지 않아요.")
    return value


def _drawing_key(value: Any) -> str:
    text = value.strip() if isinstance(value, str) else ""
    if not text or len(text) > 500:
        raise MarkRefusal(400, "BAD_REQUEST", "도면 장이 올바르지 않아요.")
    return text


def _choice(value: Any, allowed: tuple[str, ...], label: str) -> str:
    text = value.strip().lower() if isinstance(value, str) else ""
    if text not in allowed:
        raise MarkRefusal(400, "BAD_REQUEST", f"{label} 값이 올바르지 않아요.")
    return text


#: 보기만 하는 파트(엣지)를 바꾸려 할 때의 거절. 화면에 단추가 없어 낡은 화면이 보낸 요청에서만 나온다.
PART_VIEW_ONLY = "PART_VIEW_ONLY"
PART_VIEW_ONLY_MESSAGE = "엣지는 보기만 하는 공정이에요. 누르지 않아도 다음 공정으로 넘어가요."


def _work_part(value: Any) -> str:
    """바꿀 파트. 모르는 파트이거나 보기만 하는 파트면 거절한다."""
    part = _choice(value, PRODUCTION_PART_KEYS, "파트")
    if part in VIEW_ONLY_PARTS:
        raise MarkRefusal(403, PART_VIEW_ONLY, PART_VIEW_ONLY_MESSAGE)
    return part


def _person_id(value: Any, label: str) -> Any:
    """사람 번호. 보내지 않으면 None, 양의 정수가 아니면 거절한다."""
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise MarkRefusal(400, "BAD_REQUEST", f"{label} 값이 올바르지 않아요.")
    return value


def _seen_by(body: dict[str, Any], action: str) -> Any:
    """화면이 본 담당. null 은 담당이 없었다는 뜻이고, 담당 바꾸기는 이것이나 ``target_user_id`` 를 꼭 보내야 한다."""
    if "seen_by" not in body:
        if action == ACTION_TAKEOVER and body.get("target_user_id") is None:
            raise MarkRefusal(400, "BAD_REQUEST", "본 담당 값이 올바르지 않아요.")
        return SEEN_BY_UNSET
    return _person_id(body.get("seen_by"), "본 담당")


def _seen_me(body: dict[str, Any]) -> Any:
    """화면이 본 내 몫(none · held · done). 보내지 않으면 None 이고 견주지 않는다."""
    if body.get("seen_me") is None:
        return None
    return _choice(body.get("seen_me"), SHARE_VALUES, "본 내 몫")


def _target_uid(body: dict[str, Any]) -> Any:
    """담당 바꾸기와 시작 취소의 대상."""
    return _person_id(body.get("target_user_id"), "고른 사람")


def _to_uid(body: dict[str, Any]) -> Any:
    """담당 바꾸기에서 받는 사람. 보내지 않으면 누른 사람이 받는다."""
    return _person_id(body.get("to_user_id"), "받는 사람")


def _seen_cancel(body: dict[str, Any]) -> Any:
    """제작 시작도 함께 취소된다는 안내를 화면이 보여 줬는지. 보내지 않으면 None 이고 견주지 않는다."""
    value = body.get("seen_cancel")
    if value is not None and not isinstance(value, bool):
        raise MarkRefusal(400, "BAD_REQUEST", "본 취소 안내 값이 올바르지 않아요.")
    return value


def _actor() -> Any:
    """로그인한 사람. 없으면 거절한다."""
    user = getattr(g, "current_user", None)
    if user is None:
        raise MarkRefusal(401, "AUTH_REQUIRED", "로그인이 필요해요.")
    return user


def _gate_part(user: Any, part: str) -> bool:
    """이 사람이 그 파트를 바꿀 수 있는지 보고, 남이 맡은 도면도 처리할 수 있는지를 돌려준다.

    관리자와 반장은 모든 파트를, 파트 계정은 자기 파트만 바꾼다.

    Raises:
        MarkRefusal: 파트가 없는 계정(``PART_REQUIRED``)이거나 자기 파트가 아닐 때(``PART_FORBIDDEN``).
    """
    mode = part_view_mode(user)
    if mode in (VIEW_ADMIN, VIEW_SUB):
        return True
    if mode != VIEW_PART:
        raise MarkRefusal(403, "PART_REQUIRED", "생산 파트가 정해진 계정만 작업할 수 있어요.")
    if part not in part_account_parts(user):
        raise MarkRefusal(403, "PART_FORBIDDEN", "자기 파트만 작업할 수 있어요.")
    return False


def _parse_one(body: dict[str, Any]) -> MarkRequest:
    """보낸 값을 읽는다. 여러 개가 틀리면 아래에 적힌 차례에서 맨 앞의 것으로 거절한다."""
    order_id, key = _int_id(body.get("order_id")), _drawing_key(body.get("drawing_key"))
    part = _work_part(body.get("part"))
    action = _choice(body.get("action"), MARK_ACTIONS, "누름")
    seen = _choice(body.get("seen"), SEEN_VALUES, "본 상태")
    return MarkRequest(order_id=order_id, key=key, part=part, action=action, seen=seen, seen_by=_seen_by(body, action),
                       seen_me=_seen_me(body), target_uid=_target_uid(body), to_uid=_to_uid(body))


def api_part_mark():
    """도면 한 장의 파트 표시 하나를 바꾼다. 이미 그렇게 된 것을 다시 보내면 성공으로 답한다."""

    def _handle(db: Any) -> dict[str, Any]:
        user = _actor()
        body = request.get_json(silent=True) or {}
        req, shown = _parse_one(body), _seen_cancel(body)  # 값이 틀린 것(400)을 권한(403)보다 먼저 알린다
        override = _gate_part(user, req.part)
        if req.action == ACTION_BASIC and req.part not in BASIC_ALLOWED_PARTS:
            raise MarkRefusal(400, BASIC_NOT_ALLOWED, BASIC_NOT_ALLOWED_MESSAGE)
        if req.action == ACTION_CHECK and not override:
            raise MarkRefusal(403, "PART_FORBIDDEN", CHECK_FORBIDDEN_MESSAGE)
        if req.action == ACTION_TAKEOVER and (req.to_uid not in (None, user.id) or req.seen == "none") and not override:
            raise MarkRefusal(403, GIVE_FORBIDDEN, GIVE_FORBIDDEN_MESSAGE)  # 남에게 주거나 아무도 안 맡은 것을 주는 일
        data = mark_one(db, user, override, req, seen_cancel=shown)
        floor_alarm.note_mark(db, user, req, data)  # 적어 두기만 한다. 보내는 것은 저장된 뒤다
        return _with_crew(data, user)

    return run_write(_handle)


def _parse_bulk(body: dict[str, Any]) -> tuple[str, list[tuple[int, str]]]:
    """파트와, 보낸 차례대로 겹치지 않게 모은 (주문, 도면) 목록."""
    part = _work_part(body.get("part"))
    word = basic_word(part)  # "기본"과 "조립 없음" 모두 받침으로 끝나 뒤에 '으로'가 붙는다
    if _choice(body.get("seen"), SEEN_VALUES, "본 상태") != "none":
        raise MarkRefusal(400, "BAD_REQUEST", f"안 본 도면만 한 번에 {word}으로 할 수 있어요.")
    items = body.get("items")
    if not isinstance(items, list) or not items:
        raise MarkRefusal(400, "BAD_REQUEST", f"{word}으로 할 도면을 골라 주세요.")
    if len(items) > BULK_MAX_ITEMS:
        raise MarkRefusal(400, "TOO_MANY", f"한 번에 {BULK_MAX_ITEMS}장까지만 할 수 있어요.")
    pairs: list[tuple[int, str]] = []
    for item in items:
        item = item if isinstance(item, dict) else {}
        pair = (_int_id(item.get("order_id")), _drawing_key(item.get("drawing_key")))
        if pair not in pairs:
            pairs.append(pair)
    return part, pairs


def api_part_marks_basic():
    """남은 도면을 한 번에 기본(조립은 조립 없음)으로 바꾼다. 바꾸지 못한 것은 ``skipped`` 에 담고, 모두 못 바꿔도 200 이다."""

    def _handle(db: Any) -> dict[str, Any]:
        user = _actor()
        part, pairs = _parse_bulk(request.get_json(silent=True) or {})
        override = _gate_part(user, part)
        if part not in BASIC_ALLOWED_PARTS:
            raise MarkRefusal(400, BASIC_NOT_ALLOWED, BASIC_NOT_ALLOWED_MESSAGE)
        return _with_crew(bulk_basic(db, user, override, pairs, part), user)

    return run_write(_handle)


def _preview_body(args: Any) -> dict[str, Any]:
    """주소에 실린 값을 표시 바꾸기 요청과 같은 꼴로 바꾼다. 빈 ``seen_by`` 는 담당이 없었다는 뜻이다."""
    body: dict[str, Any] = {key: args.get(key) for key in _PREVIEW_TEXT_ARGS if key in args}
    for key in _PREVIEW_ID_ARGS:
        if key not in args:
            continue
        text = (args.get(key) or "").strip()
        if text.isascii() and text.isdigit():
            body[key] = int(text)
        else:
            body[key] = None if key == "seen_by" and not text else text  # 숫자가 아닌 글은 _parse_one 이 거절한다
    return body


def _run_cancelled(db: Any) -> bool:
    """이 취소를 지금 누르면 제작 시작도 함께 취소되는지."""
    user = _actor()
    req = _parse_one(_preview_body(request.args))
    override = _gate_part(user, req.part)
    if req.action not in PREVIEW_ACTIONS:
        raise MarkRefusal(400, "BAD_REQUEST", "누름 값이 올바르지 않아요.")
    return bool(mark_one(db, user, override, req, dry=True)["run_cancelled"])


def api_part_mark_cancel_preview():
    """취소를 누르기 전에, 제작 시작도 함께 취소되는지(``run_cancelled``) 알려 준다.

    검사와 판정은 실제로 누를 때와 같다. 눌러도 거절될 취소(409)는 함께 취소될 것이 없으니 거짓으로 답한다.
    """

    def _handle(db: Any) -> dict[str, Any]:
        try:
            return {"run_cancelled": _run_cancelled(db)}
        except MarkRefusal as refusal:
            if refusal.status != 409:
                raise
            return {"run_cancelled": False}

    return run_read(_handle)


def api_part_mark_receivers():
    """그 도면을 넘겨받을 수 있는 사람들(맨 앞은 나). 반장과 관리자의 담당 바꾸기 창이 쓴다."""

    def _handle(db: Any) -> dict[str, Any]:
        user = _actor()
        body = _preview_body(request.args)
        order_id, key = _int_id(body.get("order_id")), _drawing_key(body.get("drawing_key"))
        part, seat = _work_part(body.get("part")), _target_uid(body)
        if not _gate_part(user, part):
            raise MarkRefusal(403, GIVE_FORBIDDEN, GIVE_FORBIDDEN_MESSAGE)
        order, row = order_and_mark(db, order_id, key, part)
        entry = current_entry(check_order(order), key)
        gate = factory_gate(user, order.structured_data, entry, action=ACTION_TAKEOVER, row=row)
        if gate is not None:
            raise MarkRefusal.from_gate(gate)
        return {"people": list_people(db, user, part, sheet_factory(order.structured_data, entry), row, seat)}

    return run_read(_handle)


#: 옛 endpoint 이름 → 새 view.
NEW_VIEWS = {
    "production_part_marks.api_part_mark": api_part_mark,
    "production_part_marks.api_part_marks_basic": api_part_marks_basic,
    "production_part_marks.api_part_mark_cancel_preview": api_part_mark_cancel_preview,
    "production_part_marks.api_part_mark_receivers": api_part_mark_receivers,
}
