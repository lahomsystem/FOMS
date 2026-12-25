"""part_marks.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

from typing import Any

from flask import g, request
from sqlalchemy.exc import SQLAlchemyError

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
from foms.areas.production_marks.routes.part_mark_answers import _fail, _ok, _run
from foms.core.db import get_db
from foms.services.orders.drawing_factory import sheet_factory

#: 일괄 기본 한 번의 장 수 상한(화면 한 장 카드 캡과 같다).
BULK_MAX_ITEMS = 200

#: '기본'(재단) · '조립 없음'(조립)이 없는 파트(엣지 · 검수)에 그 누름이 올 때의 거절.
BASIC_NOT_ALLOWED = "BASIC_NOT_ALLOWED"
BASIC_NOT_ALLOWED_MESSAGE = "이 파트에는 없는 처리예요."

#: PC [완료 처리](``check``)는 감독 단추라 반장 · 관리자만 누른다.
CHECK_FORBIDDEN_MESSAGE = "[완료 처리]는 반장이나 관리자만 할 수 있어요."

#: 미리 보기가 받는 누름 — 표시 줄을 미정으로 돌릴 수 있는 취소 셋(내 시작 취소 · 반장이 남의 시작 취소 · 완료 취소/기본 취소).
PREVIEW_ACTIONS: tuple[str, ...] = (ACTION_RELEASE, ACTION_REMOVE, ACTION_UNDO)
_PREVIEW_TEXT_ARGS = ("drawing_key", "part", "action", "seen", "seen_me")
_PREVIEW_ID_ARGS = ("order_id", "seen_by", "target_user_id")
_READ_FAILED = "확인하지 못했어요. 잠시 뒤 다시 해 주세요."


def _with_crew(data: dict[str, Any], user: Any) -> dict[str, Any]:
    """응답 표시마다 누른 사람 몫 칸(``crew`` — 이름 줄 · 내 몫, :func:`~part_card_crew.crew_view`)을 붙인다(쿼리 0)."""
    attach_crew(data.get("mark"), user)
    for item in data.get("applied") or []:
        attach_crew(item, user)
    for item in data.get("skipped") or []:
        attach_crew(item.get("mark"), user)
    return data


def _int_id(value: Any) -> int:
    """양의 정수 id(불린 · 글은 거절)."""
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


#: 보기만 하는 파트(엣지 — 사장님 2026-12-10)에 쓰려 할 때. 화면에는 단추가 없으니 낡은 화면 · 직접 부른 요청만 여기 닿는다.
PART_VIEW_ONLY = "PART_VIEW_ONLY"
PART_VIEW_ONLY_MESSAGE = "엣지는 보기만 하는 공정이에요. 누르지 않아도 다음 공정으로 넘어가요."


def _work_part(value: Any) -> str:
    """쓰기 요청의 파트 — 네 key 중 하나이고 보기만 하는 파트(:data:`VIEW_ONLY_PARTS`)가 아니어야 한다."""
    part = _choice(value, PRODUCTION_PART_KEYS, "파트")
    if part in VIEW_ONLY_PARTS:
        raise MarkRefusal(403, PART_VIEW_ONLY, PART_VIEW_ONLY_MESSAGE)
    return part


def _seen_by(body: dict[str, Any], action: str) -> Any:
    """``seen_by`` — 안 보냄(:data:`SEEN_BY_UNSET`) · null(담당 없음으로 봄) · 양의 정수. 담당 바꾸기는 이것이나 대상을 꼭 보낸다."""
    if "seen_by" not in body:
        if action == ACTION_TAKEOVER and body.get("target_user_id") is None:
            raise MarkRefusal(400, "BAD_REQUEST", "본 담당 값이 올바르지 않아요.")
        return SEEN_BY_UNSET
    value = body.get("seen_by")
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise MarkRefusal(400, "BAD_REQUEST", "본 담당 값이 올바르지 않아요.")
    return value


def _seen_me(body: dict[str, Any]) -> Any:
    """``seen_me`` — 안 보냄(None — 옛 화면, 견주지 않음) · none · held · done."""
    if body.get("seen_me") is None:
        return None
    return _choice(body.get("seen_me"), SHARE_VALUES, "본 내 몫")


def _target_uid(body: dict[str, Any]) -> Any:
    """``target_user_id`` — 안 보냄(None) · 양의 정수(바꾸기 · 시작 취소 대상)."""
    value = body.get("target_user_id")
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise MarkRefusal(400, "BAD_REQUEST", "고른 사람 값이 올바르지 않아요.")
    return value


def _to_uid(body: dict[str, Any]) -> Any:
    """``to_user_id`` — 안 보냄(None — 누른 사람이 받는다) · 양의 정수(담당 바꾸기에서 받는 사람)."""
    value = body.get("to_user_id")
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise MarkRefusal(400, "BAD_REQUEST", "받는 사람 값이 올바르지 않아요.")
    return value


def _seen_cancel(body: dict[str, Any]) -> Any:
    """``seen_cancel`` — 안 보냄(None — 옛 화면 · 다른 화면, 견주지 않음) · true(줄이 보였다) · false(안 보였다). 그 밖은 400."""
    value = body.get("seen_cancel")
    if value is not None and not isinstance(value, bool):
        raise MarkRefusal(400, "BAD_REQUEST", "본 취소 안내 값이 올바르지 않아요.")
    return value


def _actor() -> Any:
    """로그인한 사람(``_set_current_user`` 가 비활성 · 끊긴 세션은 이미 비웠다)."""
    user = getattr(g, "current_user", None)
    if user is None:
        raise MarkRefusal(401, "AUTH_REQUIRED", "로그인이 필요해요.")
    return user


def _gate_part(user: Any, part: str) -> bool:
    """파트 문(D53 · D55 · 2026-11-23 §4-12 · §5). 통과하면 남의 장을 대신 처리할 수 있는지(관리자 · 대신)를 돌려준다.

    관리자 · 대신(반장) = 네 파트 모두 + 덮어쓰기. 파트 계정 = 계정 파트들 중 하나만(여러 파트도 됨).

    Raises:
        MarkRefusal: 쓸 수 없는 계정 403 ``PART_REQUIRED`` · 내 파트 밖 403 ``PART_FORBIDDEN``.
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
    """한 장 몸 → :class:`MarkRequest`(검사 순서: 주문 · 장 · 파트 · 누름 · 본 상태 · 본 담당 · 본 내 몫 · 대상 · 받는 사람)."""
    order_id, key = _int_id(body.get("order_id")), _drawing_key(body.get("drawing_key"))
    part = _work_part(body.get("part"))
    action = _choice(body.get("action"), MARK_ACTIONS, "누름")
    seen = _choice(body.get("seen"), SEEN_VALUES, "본 상태")
    return MarkRequest(order_id=order_id, key=key, part=part, action=action, seen=seen, seen_by=_seen_by(body, action),
                       seen_me=_seen_me(body), target_uid=_target_uid(body), to_uid=_to_uid(body))


def api_part_mark():
    """도면 한 장 · 내 파트 표시 하나를 바꾼다(작업 시작 · 같이 작업 · 기본 · 완료 · 되돌리기 · 시작 취소 · 담당 바꾸기 ·
    PC [완료 처리]). 멱등 다시 보냄은 200."""

    def _handle(db: Any) -> dict[str, Any]:
        user = _actor()
        body = request.get_json(silent=True) or {}
        req, shown = _parse_one(body), _seen_cancel(body)  # 몸 검사(400)는 지금처럼 파트 문(403)보다 먼저
        override = _gate_part(user, req.part)
        if req.action == ACTION_BASIC and req.part not in BASIC_ALLOWED_PARTS:
            raise MarkRefusal(400, BASIC_NOT_ALLOWED, BASIC_NOT_ALLOWED_MESSAGE)
        if req.action == ACTION_CHECK and not override:
            raise MarkRefusal(403, "PART_FORBIDDEN", CHECK_FORBIDDEN_MESSAGE)
        if req.action == ACTION_TAKEOVER and (req.to_uid not in (None, user.id) or req.seen == "none") and not override:
            raise MarkRefusal(403, GIVE_FORBIDDEN, GIVE_FORBIDDEN_MESSAGE)  # 남에게 주기 · 미정 카드 주기는 반장 · 관리자만(11-28)
        data = mark_one(db, user, override, req, seen_cancel=shown)
        floor_alarm.note_mark(db, user, req, data)  # 커밋 전 — 세션 주머니에 적기만(약속 3)
        return _with_crew(data, user)

    return _run(_handle)


def _parse_bulk(body: dict[str, Any]) -> tuple[str, list[tuple[int, str]]]:
    """일괄 몸 → (파트, 보낸 순서의 (주문, 장) 목록 · 겹침 제거)."""
    part = _work_part(body.get("part"))
    word = basic_word(part)  # 재단 "기본" · 조립 "조립 없음"(둘 다 받침으로 끝나 '으로')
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
    """재단 [남은 N장 모두 기본] · 조립 [남은 N장 모두 조립 없음] — 화면이 보낸 목록만. 맞는 장만 바꾸고 나머지는 ``skipped`` 로(전부 실패해도 200)."""

    def _handle(db: Any) -> dict[str, Any]:
        user = _actor()
        part, pairs = _parse_bulk(request.get_json(silent=True) or {})
        override = _gate_part(user, part)
        if part not in BASIC_ALLOWED_PARTS:
            raise MarkRefusal(400, BASIC_NOT_ALLOWED, BASIC_NOT_ALLOWED_MESSAGE)
        return _with_crew(bulk_basic(db, user, override, pairs, part), user)

    return _run(_handle)


def _preview_body(args: Any) -> dict[str, Any]:
    """미리 보기 질의 → 한 장 쓰기 몸과 같은 꼴(같은 :func:`_parse_one` 이 검사한다). 번호 칸은 정수로, 빈 ``seen_by`` 는 null(담당 없음으로 봄)."""
    body: dict[str, Any] = {key: args.get(key) for key in _PREVIEW_TEXT_ARGS if key in args}
    for key in _PREVIEW_ID_ARGS:
        if key not in args:
            continue
        text = (args.get(key) or "").strip()
        if text.isascii() and text.isdigit():
            body[key] = int(text)
        else:
            body[key] = None if key == "seen_by" and not text else text  # 숫자가 아닌 글은 _parse_one 이 400 으로 거절
    return body


def api_part_mark_cancel_preview():
    """[<파트> 시작 취소] · [<파트> 완료 취소] · [기본 취소]를 누르기 전 — 지금 그 취소를 누르면 제작 시작도 같이 취소되는지(``run_cancelled``). 읽기 전용.

    문 · 검사 · 판정은 한 장 쓰기와 같다(같은 ``_parse_one`` · ``_gate_part`` · ``mark_one`` — ``dry`` 라 잠금 · 쓰기만 없다). 누르면 거절될
    누름(409 — 낡은 화면 · 막힌 주문)은 같이 취소될 것도 없으니 ``False``, 그 밖 거절(400 · 401 · 403 · 404)은 쓰기와 같은 답이다.
    """
    db = get_db()
    try:
        user = _actor()
        req = _parse_one(_preview_body(request.args))
        override = _gate_part(user, req.part)
        if req.action not in PREVIEW_ACTIONS:
            raise MarkRefusal(400, "BAD_REQUEST", "누름 값이 올바르지 않아요.")
        cancelled = bool(mark_one(db, user, override, req, dry=True)["run_cancelled"])
    except MarkRefusal as refusal:
        db.rollback()
        if refusal.status == 409:
            return _ok({"run_cancelled": False})
        return _fail(MarkRefusal(refusal.status, refusal.code, refusal.message))
    except SQLAlchemyError:
        db.rollback()
        return _fail(MarkRefusal(500, "READ_FAILED", _READ_FAILED))
    db.rollback()  # 읽기만 했다 — 세션에 남은 것이 있어도 버린다
    return _ok({"run_cancelled": cancelled})


def api_part_mark_receivers():
    """반장 · 관리자의 [담당 바꾸기 ›] 창 "누구에게 줄까요?" — 그 도면을 넘겨받을 수 있는 사람들(맨 앞 '나'). 읽기 전용 · 쿼리 2.

    문은 쓰기와 같다(로그인 · 파트 문 · 반장/관리자 — 파트 계정 403 ``GIVE_FORBIDDEN`` · 남의 공장 도면 403 ``OTHER_FACTORY``). 판정은
    쓰기와 같은 함수(:func:`~foms.services.production.part_receivers.can_receive`)라 목록에 있는 사람은 쓰기도 받는다(그사이 바뀌면 쓰기가 409).
    """
    db = get_db()
    try:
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
        people = list_people(db, user, part, sheet_factory(order.structured_data, entry), row, seat)
    except MarkRefusal as refusal:
        db.rollback()
        return _fail(MarkRefusal(refusal.status, refusal.code, refusal.message))
    except SQLAlchemyError:
        db.rollback()
        return _fail(MarkRefusal(500, "READ_FAILED", _READ_FAILED))
    db.rollback()  # 읽기만 했다
    return _ok({"people": people})
