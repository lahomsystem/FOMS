"""도면 카드의 누름(시작 · 완료 · 되돌리기 · 담당 바꾸기 …) 하나를 받아들일지 정한다. DB 는 읽지 않는다."""

from __future__ import annotations

import datetime
from dataclasses import dataclass, replace
from typing import Any, Optional

from foms.areas.production_base.service import mark_crew as mc
from foms.areas.production_base.service.part_constants import (
    MARK_STATE_BASIC,
    MARK_STATE_DONE,
    MARK_STATE_NEED,
    MARK_STATE_NONE,
)
from foms.areas.production_base.service.part_mark_rules import (
    ACTION_BASIC,
    ACTION_CHECK,
    ACTION_DONE,
    ACTION_JOIN,
    ACTION_RELEASE,
    ACTION_REMOVE,
    ACTION_TAKE,
    ACTION_TAKEOVER,
    ACTION_UNDO,
    DECISION_APPLY,
    DECISION_CONFLICT,
    DECISION_FORBIDDEN,
    DECISION_INVALID,
    DECISION_REFUSE,
    DECISION_SAME,
    JOIN_DONE,
    JOIN_DONE_MESSAGE,
    NEW_ACTIONS,
    RECEIVER_ALREADY_IN,
    RELEASE_AFTER_DONE,
    RELEASE_AFTER_DONE_MESSAGE,
    RELEASE_NOT_HOLDER,
    RELEASE_NOT_HOLDER_MESSAGE,
    REMOVE_FORBIDDEN,
    REMOVE_FORBIDDEN_MESSAGE,
    SEEN_BY_UNSET,
    STALE_MESSAGE,
    TARGET_DONE,
    TARGET_DONE_MESSAGE,
    TARGET_GONE,
    TARGET_REQUIRED,
    TARGET_REQUIRED_REMOVE,
    TARGET_REQUIRED_SWAP,
    UNDO_NOT_MINE,
    MarkDecision,
    MarkSnapshot,
    action_target,
    basic_beside_work,
    basic_first_message,
    conflict_message,
    crew_line,
    holder_changed_message,
    new_action_conflict_message,
    receiver_already_in_message,
    target_gone_message,
    took_first_message,
    undo_not_mine_message,
)
from foms.services.datetime_kst import now_utc_naive


@dataclass(frozen=True)
class _Press:
    """판정에 쓰는 재료. 누른 사람과 권한, 시각, 화면이 본 값, 담당 바꾸기에서 받는 사람(없으면 누른 사람)."""

    actor_id: int
    actor_name: Optional[str]
    admin: bool
    now: datetime.datetime
    seen_by: Any
    seen_me: Optional[str]
    target_uid: Optional[int]
    label: str
    to_uid: Optional[int] = None
    to_name: Optional[str] = None


def _undone_already(crew: tuple[dict[str, Any], ...], me: int, target_uid: Optional[int], seen_me: Optional[str],
                    admin: bool, last_me: bool) -> bool:
    """[되돌리기]로 바라는 결과가 이미 되어 있는지 본다.

    사람이 없는 줄은 마지막으로 바꾼 사람이 나인지, 본인 몫은 내 몫이 이미 작업 중인지, 고른 사람은 그 사람 몫이 이미 작업 중인지를
    본다. 반장 · 관리자가 대상 없이 눌렀으면 완료한 사람이 하나도 없어야 이미 된 것이다. 목록 밖 반장이 마지막으로 바꾼 줄이라도 완료한
    사람이 남아 있으면 되돌릴 것이 있다.
    """
    if not crew:
        return last_me
    if admin and target_uid is None:
        return last_me and not any(mc.is_done(m) for m in crew)
    if target_uid in (None, me):
        return mc.share_of(crew, me) == mc.SHARE_HELD and seen_me in (None, mc.SHARE_DONE)
    item = mc.find(crew, target_uid)
    return last_me and item is not None and not mc.is_done(item)


def _left_already(crew: tuple[dict[str, Any], ...], me: int, target_uid: Optional[int], seen_me: Optional[str],
                  admin: bool) -> bool:
    """[시작 취소]로 뺄 사람이 이미 없는지 본다. 마지막으로 바꾼 사람이 나인지는 부르는 쪽이 본다.

    반장 · 관리자가 옛 화면에서 대상 없이 남의 도면을 취소하면 실제로는 아직 완료 안 한 사람을 뺀다. 그래서 그런 사람이 남아 있으면
    내가 목록에 없어도 이미 된 것으로 보지 않는다.
    """
    if target_uid is not None:
        return mc.find(crew, target_uid) is None
    if mc.find(crew, me) is not None:
        return False
    return not (admin and seen_me != mc.SHARE_HELD and any(not mc.is_done(m) for m in crew))


def _same_result(snap: MarkSnapshot, action: str, target: str, me: int, target_uid: Optional[int] = None,
                 seen_me: Optional[str] = None, admin: bool = False, to_uid: Optional[int] = None) -> bool:
    """바라는 결과가 이미 되어 있고 그렇게 만든 사람이 나인지 본다.

    연결이 끊겨 같은 요청이 두 번 와도 거절하지 않고 ``changed: false`` 로 답하려는 것이다. 남이 만든 같은 결과는 여기서 거르지 않아야
    경합으로 알려진다.
    """
    crew, state = snap.crew, snap.state
    share = mc.share_of(crew, me)
    last_me = snap.updated_by_user_id == me
    if action == ACTION_TAKEOVER and to_uid is not None:  # 남에게 주기를 두 번 눌렀으면 받는 사람이 이미 그 자리에 있다
        return (state == MARK_STATE_NEED and last_me and mc.find(crew, to_uid) is not None
                and (target_uid is None or mc.find(crew, target_uid) is None))
    if action in (ACTION_TAKE, ACTION_JOIN, ACTION_TAKEOVER):
        return state == MARK_STATE_NEED and share != mc.SHARE_NONE
    if action == ACTION_CHECK:
        return state in (MARK_STATE_DONE, MARK_STATE_BASIC)
    if action == ACTION_DONE:
        return share == mc.SHARE_DONE or (state == MARK_STATE_DONE and snap.done_by_user_id == me)
    if action == ACTION_BASIC:
        return snap.basic is not None and snap.basic["uid"] == me  # 작업 중 · 완료로 넘어간 재단 줄에도 기본은 남는다
    if action == ACTION_UNDO and target == MARK_STATE_NEED and admin and state == MARK_STATE_NONE and not crew:
        return last_me  # 한 번에 완료한 도면은 [완료 취소]하면 미정이 된다
    if action == ACTION_UNDO and target == MARK_STATE_NEED:
        return state == MARK_STATE_NEED and _undone_already(crew, me, target_uid, seen_me, admin, last_me)
    if action in (ACTION_RELEASE, ACTION_REMOVE):  # 기본으로 돌아온 재단 줄도 사람이 빠진 결과다
        return (state != MARK_STATE_BASIC or basic_beside_work(snap)) and last_me and _left_already(crew, me, target_uid, seen_me, admin)
    return state == target and last_me


def _seen_by_ok(snap: MarkSnapshot, seen_by: Any) -> bool:
    """옛 화면이 본 담당 id 가 지금과 맞는지 본다. 담당이 한 명 이하면 같아야 하고, 여럿이면 그중 한 사람이면 된다."""
    if len(snap.crew) <= 1:
        return snap.picked_by_user_id == seen_by
    return mc.find(snap.crew, seen_by) is not None


def _applied(crew: list[dict[str, Any]], action: str, *, empty_state: str = MARK_STATE_NONE, **extra: Any) -> MarkDecision:
    """받아들인 결정. 새 상태는 사람 목록에서 정하고, 목록이 비면 ``empty_state`` 다."""
    summary = mc.summarize(crew)
    target = summary["state"] if summary is not None else empty_state
    return MarkDecision(DECISION_APPLY, target=target, action=action, crew=tuple(crew), **extra)


def _refuse(code: str, message: str, status: int = 409, **extra: Any) -> MarkDecision:
    """거절 결정(409 · 400)."""
    return MarkDecision(DECISION_REFUSE, message=message, code=code, status=status, **extra)


def _forbid(code: str, message: str) -> MarkDecision:
    """권한이 없어 거절하는 결정(403)."""
    return MarkDecision(DECISION_FORBIDDEN, message=message, code=code, status=403)


def _pick_target(crew: list[dict[str, Any]], target_uid: Optional[int]) -> tuple[Optional[dict[str, Any]], bool]:
    """바꾸기 · 시작 취소의 대상을 찾는다. 고르지 않았으면 아직 완료 안 한 사람이 하나일 때만 그 사람이다.

    Returns:
        (대상 칸 또는 None, 고른 사람이 이미 빠졌는지).
    """
    if target_uid is not None:
        item = mc.find(crew, target_uid)
        return item, item is None
    pending = [m for m in crew if not mc.is_done(m)]
    if len(crew) == 1:
        return crew[0], False
    return (pending[0] if len(pending) == 1 else None), False


def _decide_done(snap: MarkSnapshot, p: _Press) -> MarkDecision:
    """[완료]를 정한다. 목록에 있는 사람은 반장이라도 자기 몫만 완료한다.

    목록 밖의 반장 · 관리자가 누르면(옛 화면) 남은 사람 몫을 한 번에 완료하고, 목록 밖의 파트 계정이면 경합이다. 새 화면의
    [대신 완료]는 :func:`_decide_check` 로 온다.
    """
    crew = list(snap.crew)
    if mc.share_of(crew, p.actor_id) == mc.SHARE_HELD:
        return _applied(mc.finish(crew, p.actor_id, by_uid=p.actor_id, by_name=p.actor_name, now=p.now), ACTION_DONE)
    if not crew:  # 맡은 사람이 없는 작업 필요 줄은 누른 사람이 완료한다
        return _applied([], ACTION_DONE, empty_state=MARK_STATE_DONE)
    if p.admin:  # 대신 완료는 남은 사람 몫을 한 번에 한다
        return _applied(mc.finish_rest(crew, by_uid=p.actor_id, by_name=p.actor_name, now=p.now), ACTION_DONE, override=True)
    return MarkDecision(DECISION_CONFLICT, message=conflict_message(snap), action=ACTION_DONE)


def _owned_by_other(snap: MarkSnapshot, p: _Press) -> bool:
    """완료한 사람이 적혀 있고 그 사람이 누른 사람이 아닌가."""
    return snap.done_by_user_id is not None and snap.done_by_user_id != p.actor_id


def _undo_cut_basic(snap: MarkSnapshot, p: _Press) -> MarkDecision:
    """재단 기본을 취소한다. 남이 한 것은 반장 · 관리자만 취소한다."""
    other = _owned_by_other(snap, p)
    if other and not p.admin:
        return MarkDecision(DECISION_CONFLICT, message=conflict_message(snap))
    return _applied([], ACTION_UNDO, override=other)


def _undo_nameless(snap: MarkSnapshot, p: _Press) -> MarkDecision:
    """사람 목록이 없는 완료를 되돌린다. 남이 한 것은 반장 · 관리자만 되돌린다."""
    other = _owned_by_other(snap, p)
    if other and not p.admin:
        return _forbid(UNDO_NOT_MINE, undo_not_mine_message((snap.done_by_name or "").strip()))
    return _applied([], ACTION_UNDO, empty_state=MARK_STATE_NEED, override=other)


def _undo_own(crew: list[dict[str, Any]], p: _Press) -> Optional[MarkDecision]:
    """대상 없이 눌렀거나 본인을 대상으로 눌렀을 때의 결정. 되돌릴 몫이 없으면 None."""
    if p.admin and p.target_uid is None:  # 대상이 없으면 완료한 사람 모두(자기 몫 포함)
        finished = [m.get("uid") for m in crew if mc.is_done(m)]
        if not finished:
            return None
        return _applied(mc.unfinish(crew, finished), ACTION_UNDO, override=any(uid != p.actor_id for uid in finished))
    if p.target_uid in (None, p.actor_id) and mc.share_of(crew, p.actor_id) == mc.SHARE_DONE:  # 본인 몫만
        return _applied(mc.unfinish(crew, [p.actor_id]), ACTION_UNDO)
    return None


def _undo_others(crew: list[dict[str, Any]], p: _Press) -> Optional[MarkDecision]:
    """남의 몫을 되돌린다. 반장 · 관리자가 아니면 403, 되돌릴 남의 몫이 없으면 None."""
    others = [m for m in crew if mc.is_done(m) and m.get("uid") != p.actor_id
              and (p.target_uid is None or m.get("uid") == p.target_uid)]
    if not others:
        return None
    if not p.admin:
        return _forbid(UNDO_NOT_MINE, undo_not_mine_message(mc.name_sentence(mc.done_names(others))))
    return _applied(mc.unfinish(crew, [m.get("uid") for m in others]), ACTION_UNDO, override=True)


def _decide_undo(snap: MarkSnapshot, p: _Press, seen: str) -> MarkDecision:
    """[되돌리기]를 정한다. 파트 계정은 자기 몫만, 반장 · 관리자는 고른 사람 몫을 되돌린다.

    반장 · 관리자가 대상 없이 누르면 완료한 사람 모두를 되돌린다(자기 몫만 되돌릴 때는 화면이 본인을 대상으로 보낸다). 반장 · 관리자가
    시작 없이 한 번에 완료한 도면은 되돌려도 '작업 중'인 적이 없으므로 미정으로 간다.
    """
    crew = list(snap.crew)
    if seen == "basic":
        return _undo_cut_basic(snap, p)
    if p.admin and mc.done_at_once(crew) and p.target_uid in (None, crew[0].get("uid")):  # 한 번에 완료한 도면은 미정으로 되돌린다
        return _applied([], ACTION_UNDO, override=crew[0].get("uid") != p.actor_id)
    decided = _undo_own(crew, p) or _undo_others(crew, p)
    if decided is not None:
        return decided
    if not crew and snap.state == MARK_STATE_DONE:
        return _undo_nameless(snap, p)
    return MarkDecision(DECISION_CONFLICT, message=STALE_MESSAGE)


def _leave(crew: list[dict[str, Any]], item: dict[str, Any], action: str, **extra: Any) -> MarkDecision:
    """한 사람을 뺀 결정. 남은 사람이 없으면 NONE, 남은 사람이 모두 완료했으면 DONE, 그 밖에는 NEED."""
    return _applied(mc.leave(crew, item.get("uid")), action, target_uid=item.get("uid"),
                    target_name=str(item.get("name") or ""), **extra)


def _decide_release(snap: MarkSnapshot, p: _Press) -> MarkDecision:
    """[시작 취소]를 정한다. 자기를 빼며, 이미 완료했으면 409 다. 반장 · 관리자는 남의 도면에서 고른 사람을 빼고 파트 계정은 403."""
    crew = list(snap.crew)
    mine = mc.find(crew, p.actor_id)
    if mine is not None:
        if mc.is_done(mine):
            return _refuse(RELEASE_AFTER_DONE, RELEASE_AFTER_DONE_MESSAGE.format(label=p.label))
        return _leave(crew, mine, ACTION_RELEASE)
    if not crew:  # 맡은 사람이 없는 작업 필요 줄은 안 본 상태로 돌린다
        return _applied([], ACTION_RELEASE)
    if not p.admin:
        return _forbid(RELEASE_NOT_HOLDER, RELEASE_NOT_HOLDER_MESSAGE)
    return _remove_one(crew, p, ACTION_RELEASE)


def _remove_one(crew: list[dict[str, Any]], p: _Press, action: str) -> MarkDecision:
    """반장 · 관리자가 고른 사람의 시작을 취소한다. 고르지 않았으면 한 명일 때 그 사람이다."""
    item, gone = _pick_target(crew, p.target_uid)
    if gone:
        return _refuse(TARGET_GONE, target_gone_message(""), target_uid=p.target_uid)
    if item is None:
        return _refuse(TARGET_REQUIRED, TARGET_REQUIRED_REMOVE, status=400)
    if mc.is_done(item):
        return _refuse(RELEASE_AFTER_DONE, RELEASE_AFTER_DONE_MESSAGE.format(label=p.label))
    return _leave(crew, item, action, override=item.get("uid") != p.actor_id)


def _decide_remove(snap: MarkSnapshot, p: _Press) -> MarkDecision:
    """[(이름) 시작 취소]를 정한다. 고른 사람이 이미 빠졌으면 409 ``TARGET_GONE``, 파트 계정이면 403 ``REMOVE_FORBIDDEN``."""
    crew = list(snap.crew)
    if p.target_uid is not None and mc.find(crew, p.target_uid) is None:
        return _refuse(TARGET_GONE, target_gone_message(""), target_uid=p.target_uid)
    if not p.admin:
        return _forbid(REMOVE_FORBIDDEN, REMOVE_FORBIDDEN_MESSAGE)
    return _remove_one(crew, p, ACTION_REMOVE)


def _decide_takeover(snap: MarkSnapshot, p: _Press) -> MarkDecision:
    """[담당 바꾸기]를 정한다. 고른 한 사람의 자리를 받는 사람에게 넘긴다. 완료한 사람의 자리는 못 넘긴다.

    받는 사람은 ``to_uid`` 이고 없으면 누른 사람이다. 받는 사람이 그사이 같은 도면에 들어왔으면 409 ``RECEIVER_ALREADY_IN`` 으로 막고
    아무것도 바꾸지 않는다.
    """
    crew = list(snap.crew)
    uid, name = (p.to_uid, p.to_name) if p.to_uid is not None else (p.actor_id, p.actor_name)
    to = {"to_uid": uid, "to_name": str(name or "")}
    if mc.find(crew, uid) is not None:
        return _refuse(RECEIVER_ALREADY_IN, receiver_already_in_message(to["to_name"]))
    if not crew:  # 맡은 사람이 없는 줄이면 받는 사람이 시작한다
        return _applied(mc.join([], uid, name, p.now), ACTION_TAKEOVER, **to)
    item, gone = _pick_target(crew, p.target_uid)
    if gone:
        return _refuse(TARGET_GONE, target_gone_message(""), target_uid=p.target_uid)
    if item is None:
        return _refuse(TARGET_REQUIRED, TARGET_REQUIRED_SWAP, status=400)
    if mc.is_done(item):
        return _refuse(TARGET_DONE, TARGET_DONE_MESSAGE)
    return _applied(mc.swap(crew, item.get("uid"), uid, name, p.now), ACTION_TAKEOVER,
                    target_uid=item.get("uid"), target_name=str(item.get("name") or ""), **to)


def _decide_check(snap: MarkSnapshot, p: _Press) -> MarkDecision:
    """PC [완료 처리]와 반장 · 관리자 [대신 완료]를 정한다. 빈 줄이면 시작과 완료를 한 번에 하고, 작업 중이면 남은 사람 몫을 모두 완료한다.

    목록 밖에 있던 사람은 완료해도 목록에 넣지 않는다.
    """
    crew = list(snap.crew)
    if snap.state == MARK_STATE_NONE:
        mine = mc.join([], p.actor_id, p.actor_name, p.now)  # 시작과 완료를 한 요청이 적으므로 '한 번에 완료' 표지를 남긴다
        return _applied(mc.finish(mine, p.actor_id, by_uid=p.actor_id, by_name=p.actor_name, now=p.now, once=True), ACTION_CHECK)
    if not crew:
        return _applied([], ACTION_CHECK, empty_state=MARK_STATE_DONE)
    proxied = any(not mc.is_done(m) and m.get("uid") != p.actor_id for m in crew)
    return _applied(mc.finish_rest(crew, by_uid=p.actor_id, by_name=p.actor_name, now=p.now), ACTION_CHECK,
                    override=proxied, proxied=proxied)


def _decide_apply(snap: MarkSnapshot, action: str, seen: str, p: _Press) -> MarkDecision:
    """경합 검사를 지난 누름을 종류마다 정한다."""
    crew = list(snap.crew)
    if action == ACTION_TAKE:
        return _applied(mc.join([], p.actor_id, p.actor_name, p.now), ACTION_TAKE)
    if action == ACTION_JOIN:
        return _applied(mc.join(crew, p.actor_id, p.actor_name, p.now), ACTION_JOIN)
    if action == ACTION_BASIC:  # 남이 작업 중인 재단 도면이면 목록은 두고 기본을 누른 사람만 적는다
        if snap.basic is not None:
            return MarkDecision(DECISION_CONFLICT, message=basic_first_message(snap), action=ACTION_BASIC)
        return _applied(crew, ACTION_BASIC, empty_state=MARK_STATE_BASIC)
    handlers = {ACTION_DONE: _decide_done, ACTION_RELEASE: _decide_release, ACTION_REMOVE: _decide_remove,
                ACTION_TAKEOVER: _decide_takeover, ACTION_CHECK: _decide_check}
    if action == ACTION_UNDO:
        return _decide_undo(snap, p, seen)
    return handlers[action](snap, p)


def _fit_beside_work(snap: MarkSnapshot, action: str, seen: str) -> str:
    """재단 [같이 작업]이 본 상태를 지금 상태에 맞춘다.

    그사이 기본 도면에 남이 작업을 시작했거나 작업하던 사람이 빠져 기본으로 돌아왔어도, 같이 작업하려는 뜻은 같아 경합으로 막지 않는다.
    """
    fits = action == ACTION_JOIN and basic_beside_work(snap) and snap.state in (MARK_STATE_NEED, MARK_STATE_BASIC)
    return snap.seen_key if fits and seen in ("need", "basic") else seen


def _back_to_basic(snap: MarkSnapshot, action: str, seen: str, decision: MarkDecision) -> MarkDecision:
    """작업하는 사람이 모두 빠져 미정이 될 줄에 기본을 누른 사람이 남아 있으면 ``BASIC`` 으로 돌린다. 기본 취소는 그대로 미정이다."""
    if (decision.kind != DECISION_APPLY or decision.target != MARK_STATE_NONE or snap.basic is None
            or (action == ACTION_UNDO and seen == "basic")):
        return decision
    return replace(decision, target=MARK_STATE_BASIC)


def decide_mark(snapshot: MarkSnapshot, *, action: str, seen: str, actor_id: int, admin: bool,
                seen_by: Any = SEEN_BY_UNSET, seen_me: Optional[str] = None, target_uid: Optional[int] = None,
                actor_name: Optional[str] = None, now: Optional[datetime.datetime] = None,
                label: str = "", to_uid: Optional[int] = None, to_name: Optional[str] = None) -> MarkDecision:
    """누름 하나를 판정한다. 막는 까닭과 검수 순서는 부르는 쪽이 따로 본다.

    차례: 없는 짝이면 invalid → 같은 사람이 같은 결과를 이미 냈으면 same → 시작과 같이 작업을 서로 바꿔 줌 → 화면이 본 상태 · 담당 ·
    내 몫이 지금과 다르면 conflict → 누름마다의 결정. same 을 conflict 보다 먼저 보아야 두 번 온 요청이 거절되지 않는다.

    Args:
        snapshot: 서버의 지금 모습(사람 목록 포함).
        action: :data:`MARK_ACTIONS` 중 하나.
        seen: 화면이 본 상태.
        actor_id · actor_name: 누른 사람.
        admin: 반장 · 관리자로서 남의 몫을 바꿀 수 있는지.
        seen_by: 옛 화면이 본 담당 id(None 은 담당 없음). 안 보내면 견주지 않는다.
        seen_me: 새 화면이 본 내 몫(none · held · done). None 이면 견주지 않는다.
        target_uid: 바꾸기 · 시작 취소 · 대신 되돌리기의 대상.
        now: 쓰는 시각(UTC naive, 없으면 지금).
        label: 거절 글에 넣을 공정 이름.
        to_uid · to_name: 담당 바꾸기에서 받는 사람(없으면 누른 사람).
    """
    seen = _fit_beside_work(snapshot, action, seen)
    target = action_target(action, seen)
    beside = (action, seen) in ((ACTION_BASIC, "need"), (ACTION_JOIN, "basic"))
    if target is None or (beside and snapshot.part is not None and not basic_beside_work(snapshot)):
        return MarkDecision(DECISION_INVALID, message="이 상태에서는 그렇게 바꿀 수 없어요.", code="BAD_REQUEST", status=400)
    if to_uid == actor_id or action != ACTION_TAKEOVER:
        to_uid, to_name = None, None
    if _same_result(snapshot, action, target, actor_id, target_uid, seen_me, admin, to_uid):
        return MarkDecision(DECISION_SAME, target=snapshot.state, action=action)
    crew = list(snapshot.crew)
    action, seen, late = mc.late_join(action, seen, snapshot.state, crew, actor_id)
    if action != ACTION_CHECK and snapshot.seen_key != seen:
        if action == ACTION_JOIN and snapshot.state == MARK_STATE_DONE:
            return _refuse(JOIN_DONE, JOIN_DONE_MESSAGE.format(label=label), action=action)
        message = new_action_conflict_message(snapshot) if action in NEW_ACTIONS else conflict_message(snapshot, action)
        return MarkDecision(DECISION_CONFLICT, message=message, action=action)
    if (seen_by is not SEEN_BY_UNSET and seen == "need" and action not in (ACTION_JOIN, ACTION_CHECK)
            and not _seen_by_ok(snapshot, seen_by)):
        return MarkDecision(DECISION_CONFLICT, message=holder_changed_message(snapshot), action=action)
    if seen_me is not None and action != ACTION_CHECK and seen_me != mc.share_of(crew, actor_id):
        return MarkDecision(DECISION_CONFLICT, message=STALE_MESSAGE, action=action)
    press = _Press(actor_id, actor_name, admin, now or now_utc_naive(), seen_by, seen_me, target_uid, label, to_uid, to_name)
    decision = _back_to_basic(snapshot, action, seen, _decide_apply(snapshot, action, seen, press))
    if late and decision.kind == DECISION_APPLY:
        decision = replace(decision, joined_late=True, notice=took_first_message(crew_line(snapshot)))
    return decision
