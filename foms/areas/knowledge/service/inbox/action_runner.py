"""액션 이름 → 서비스 — actions 목록의 얇은 실행 층. 엔진은 그대로 apply.apply_change."""

from __future__ import annotations

import copy
import datetime
from typing import Any, Callable, Mapping, Optional

from foms.areas.knowledge.service.ask.chat_reports import build_conflict_proposal
from foms.areas.knowledge.service.inbox import learned, link_pick
from foms.areas.knowledge.service.inbox.actions import ActionType, parse
from foms.areas.knowledge.service.inbox.decide import (
    apply_decision,
    bulk_apply,
    record_proposal,
    reject_decision,
    reopen_decision,
)
from foms.areas.knowledge.service.inbox.direct_save import save_directly
from foms.areas.knowledge.service.inbox.group_decide import decide_group
from foms.areas.knowledge.service.inbox.group_undo import undo_group
from foms.areas.knowledge.service.inbox.question_answer import answer_question
from foms.areas.knowledge.service.inbox.recheck import confirm_still_true
from foms.areas.knowledge.service.inbox.unsure import mark_unsure
from foms.areas.knowledge.service.items.constants import DIRECT_ACTION
from foms.areas.knowledge.service.items.errors import BrainPermissionError, BrainShapeError
from foms.areas.knowledge.service.items.read import current_item, item_history
from foms.areas.knowledge.service.items.schemas import PAYLOAD, payload_props
from foms.areas.knowledge.service.items.scope import Viewer, viewer_of
from foms.areas.knowledge.service.links import bundle_apply, merge_apply
from foms.areas.knowledge.service.links.link_life_act import decide_link
from foms.areas.knowledge.service.propose import apply as engine
from foms.areas.knowledge.service.propose.proposals import (
    Proposer,
    propose_create,
    propose_delete,
    propose_retire,
    propose_rollback,
    propose_update,
)
from foms.areas.knowledge.service.propose.rollback import rollback_release
from foms.services.datetime_kst import now_utc_naive

Handler = Callable[[Any, Any, dict[str, Any], datetime.datetime], dict[str, Any]]


def _seen_item(session: Any, actor: Any, key: str) -> tuple[Viewer, dict[str, Any]]:
    """제안하는 사람 · 그 항목(볼 수 없거나 없으면 같은 권한 오류)."""
    viewer = viewer_of(actor)
    item = current_item(session, viewer, key) if viewer.user_id is not None else None
    if item is None:
        raise BrainPermissionError("볼 수 없는 항목이다")
    return viewer, item


def expand_after(item: Mapping[str, Any], after: Mapping[str, Any]) -> dict[str, Any]:
    """``payload.<칸>`` 꼴 고칠 칸 → payload 칸 통째(지금 payload 칸에 덮어씀 · 빈 값은 칸 빼기). 틀 밖 칸은 꼴 오류."""
    allowed = {p.path for p in payload_props(item.get("type"))}
    unknown = sorted(k for k in after if k.startswith(PAYLOAD) and k not in allowed)
    if unknown:
        raise BrainShapeError([f"after: {item.get('type')} 속성 틀에 없는 칸 {unknown}"])
    out = {k: v for k, v in after.items() if not k.startswith(PAYLOAD)}
    subs = {k[len(PAYLOAD):]: v for k, v in after.items() if k.startswith(PAYLOAD)}
    if subs:
        payload = copy.deepcopy(item.get("payload") or {})
        for name, value in subs.items():
            if value is None or value == "" or value == []:
                payload.pop(name, None)
            else:
                payload[name] = value
        out["payload"] = payload
    return out


def _proposed(session: Any, viewer: Viewer, change: Any, now: datetime.datetime) -> dict[str, Any]:
    """사람 제안 감사 한 줄 + 돌려줄 값."""
    record_proposal(session, change, actor_id=int(viewer.user_id or 0), now=now)
    return {"change_id": change.id, "op": change.op, "grade": change.grade, "action": change.action}


def _propose_edit(session: Any, actor: Any, p: dict[str, Any], now: datetime.datetime) -> dict[str, Any]:
    viewer, item = _seen_item(session, actor, p["key"])
    direct = bool(p.get("direct")) and viewer.is_admin  # 관리자가 아니면 direct 는 무시 — 승인 대기로 간다

    def make() -> Any:
        return propose_update(session, key=p["key"], base_version=p["base_version"], after=expand_after(item, p["after"]),
                              reason=p["reason"], proposer=Proposer.user(int(viewer.user_id or 0)), now=now,
                              action=DIRECT_ACTION if direct else "propose_edit")

    if direct:  # 글 관문에 걸리면 반영하지 않고 까닭을 돌려준다(:mod:`.direct_save`)
        return save_directly(session, actor, make, ack=bool(p.get("ack")), now=now)
    return _proposed(session, viewer, make(), now)


def _propose_end(maker: Callable[..., Any], name: str) -> Handler:
    def run(session: Any, actor: Any, p: dict[str, Any], now: datetime.datetime) -> dict[str, Any]:
        viewer, _item = _seen_item(session, actor, p["key"])
        change = maker(session, key=p["key"], base_version=p["base_version"], reason=p["reason"],
                       proposer=Proposer.user(int(viewer.user_id or 0)), now=now, action=name)
        return _proposed(session, viewer, change, now)
    return run


def _item_rollback(session: Any, actor: Any, p: dict[str, Any], now: datetime.datetime) -> dict[str, Any]:
    viewer, _item = _seen_item(session, actor, p["key"])
    if p["to_version"] not in {v["version"] for v in item_history(session, viewer, p["key"])}:
        raise BrainPermissionError("볼 수 없는 판이다")
    change = propose_rollback(session, key=p["key"], to_version=p["to_version"], reason=p["reason"],
                              proposer=Proposer.user(int(viewer.user_id or 0)), now=now)
    return _proposed(session, viewer, change, now)


def _apply(session: Any, actor: Any, p: dict[str, Any], now: datetime.datetime) -> dict[str, Any]:
    result = apply_decision(session, p["change_id"], actor=actor, base_version=p["base_version"], confirm=p["confirm"],
                            edits=p.get("edits"), view_ms=p["view_ms"], now=now)
    return {"change_id": result.change_id, "version": result.version, "release": result.release_no}


def _reject(session: Any, actor: Any, p: dict[str, Any], now: datetime.datetime) -> dict[str, Any]:
    change = reject_decision(session, p["change_id"], actor=actor, code=p["code"], view_ms=p["view_ms"], now=now,
                             note=p.get("note"))
    return {"change_id": change.id, "code": change.reject_code}


def _unsure(session: Any, actor: Any, p: dict[str, Any], now: datetime.datetime) -> dict[str, Any]:
    return mark_unsure(session, p["change_id"], actor=actor, view_ms=p.get("view_ms"), now=now)


def _reopen(session: Any, actor: Any, p: dict[str, Any], now: datetime.datetime) -> dict[str, Any]:
    change = reopen_decision(session, p["change_id"], actor=actor, undo_edit=p.get("undo_edit"), now=now,
                             undo_link=p.get("undo_link"))
    return {"change_id": change.id}


def _pick(session: Any, actor: Any, p: dict[str, Any], now: datetime.datetime) -> dict[str, Any]:
    return link_pick.pick(session, p["change_id"], actor=actor, pick=p["pick"], to=p.get("to"), when=p.get("when"),
                          note=p.get("note"), base_version=p.get("base_version"), view_ms=p.get("view_ms"), now=now)


def _answer(session: Any, actor: Any, p: dict[str, Any], now: datetime.datetime) -> dict[str, Any]:
    return answer_question(session, p["change_id"], actor=actor, code=p["code"], text=p.get("text"),
                           base_version=p.get("base_version"), money_ok=bool(p.get("money_ok")), view_ms=p.get("view_ms"),
                           now=now)


def _bulk(session: Any, actor: Any, p: dict[str, Any], now: datetime.datetime) -> dict[str, Any]:
    return bulk_apply(session, p["ids"], actor=actor, now=now, view_ms=p.get("view_ms"))


def _group(session: Any, actor: Any, p: dict[str, Any], now: datetime.datetime) -> dict[str, Any]:
    return decide_group(session, actor, p["ids"], p.get("wrong"), p.get("seen_ms"), now=now)


def _group_undo(session: Any, actor: Any, p: dict[str, Any], now: datetime.datetime) -> dict[str, Any]:
    out = undo_group(session, actor, p["group"], now=now)
    n, left = len(out["undone"]), len(out["blocked"])
    if not n:
        message = "되돌릴 수 있는 줄이 없습니다."
    else:
        message = f"{n}건을 되돌렸습니다. 승인 대기에서 다시 처리해 주세요."
    if left:
        message += f" 되돌리지 못한 것이 {left}건 있습니다."
    return {**out, "message": message}


def _recheck(session: Any, actor: Any, p: dict[str, Any], now: datetime.datetime) -> dict[str, Any]:
    result = confirm_still_true(session, p["key"], actor=actor, version=p["version"], view_ms=p["view_ms"], now=now)
    if result is None:
        return {"already": True, "version": p["version"], "message": "오늘 이미 확인한 지식입니다."}
    return {"version": result.version, "release": result.release_no}


def _release_rollback(session: Any, actor: Any, p: dict[str, Any], now: datetime.datetime) -> dict[str, Any]:
    return rollback_release(session, p["number"], p["layer"], actor=actor, confirm_number=p["confirm_number"], now=now)


_propose_retire = _propose_end(propose_retire, "propose_retire")
_propose_delete = _propose_end(propose_delete, "propose_delete")

#: 실행 길이 있는 액션 이름(:func:`_dispatch` 갈래와 같다 — 시험이 액션 목록과 견준다).
HANDLED: frozenset[str] = frozenset({"propose_edit", "propose_retire", "propose_delete", "item_rollback", "apply",
                                     "edit_apply", "reject", "reopen", "answer_question", "bulk_apply", "recheck",
                                     "release_rollback", "learned_seen", "learned_fix", "learned_undo", "merge_undo",
                                     "recheck_link", "link_pick", "bundle_undo", "unsure",
                                     "group_decide", "group_undo"})


_PROPOSALS = frozenset({"propose_edit", "propose_retire", "propose_delete", "item_rollback"})
_UNDOS = frozenset({"release_rollback", "learned_seen", "learned_fix", "learned_undo", "merge_undo", "bundle_undo"})


def _dispatch(name: str, session: Any, actor: Any, p: dict[str, Any], now: datetime.datetime) -> dict[str, Any]:
    """이름 → 서비스 — 표로 만들지 않고 부르는 것을 그대로 적는다(정적 감사 범위 스캐너가 감사 줄을 쓰는 서비스까지 따라가게)."""
    if name in _PROPOSALS:
        return _dispatch_proposal(name, session, actor, p, now)
    if name in _UNDOS:
        return _dispatch_undo(name, session, actor, p, now)
    return _dispatch_decision(name, session, actor, p, now)


def _dispatch_proposal(name: str, session: Any, actor: Any, p: dict[str, Any], now: datetime.datetime) -> dict[str, Any]:
    """고칠 것을 새로 올리는 액션."""
    if name == "propose_edit":
        return _propose_edit(session, actor, p, now)
    if name == "propose_retire":
        return _propose_retire(session, actor, p, now)
    if name == "propose_delete":
        return _propose_delete(session, actor, p, now)
    return _item_rollback(session, actor, p, now)


def _dispatch_undo(name: str, session: Any, actor: Any, p: dict[str, Any], now: datetime.datetime) -> dict[str, Any]:
    """이미 들어간 것을 확인하거나 고치거나 되돌리는 액션. 되돌리기 둘에는 반영 동작 모듈을 넘긴다(그쪽이 불러오지 않게)."""
    if name == "release_rollback":
        return _release_rollback(session, actor, p, now)
    if name == "learned_seen":
        return learned.mark_seen(session, p["change_id"], actor=actor, now=now)
    if name == "learned_fix":
        return learned.fix(session, p["change_id"], actor=actor, after=p["after"], now=now)
    if name == "learned_undo":
        return learned.undo(session, p["change_id"], actor=actor, now=now)
    if name == "merge_undo":
        return merge_apply.undo_merge(session, p["change_id"], actor=actor, now=now, host=engine)
    return bundle_apply.undo_bundle(session, p["change_id"], actor=actor, now=now, host=engine)


def _dispatch_decision(name: str, session: Any, actor: Any, p: dict[str, Any], now: datetime.datetime) -> dict[str, Any]:
    """열린 제안 · 질문 · 연결을 사람이 정하는 액션."""
    if name in ("apply", "edit_apply"):
        return _apply(session, actor, p, now)
    if name == "reject":
        return _reject(session, actor, p, now)
    if name in ("unsure", "reopen"):  # 모르겠음은 열린 채 맨 뒤로 보낸다(결정이 아니다)
        return _unsure(session, actor, p, now) if name == "unsure" else _reopen(session, actor, p, now)
    if name == "answer_question":
        return _answer(session, actor, p, now)
    if name == "bulk_apply":
        return _bulk(session, actor, p, now)
    if name in ("group_decide", "group_undo"):
        return _group(session, actor, p, now) if name == "group_decide" else _group_undo(session, actor, p, now)
    if name in ("recheck", "recheck_link"):
        return _recheck(session, actor, p, now) if name == "recheck" else _recheck_link(session, actor, p, now)
    if name == "link_pick":
        return _pick(session, actor, p, now)
    raise BrainShapeError([f"action: 실행 길이 없는 액션 {name}"])


def _recheck_link(session: Any, actor: Any, p: dict[str, Any], now: datetime.datetime) -> dict[str, Any]:
    """연결 다시 보기 — 그대로 두기 · 닫기(관리자만)."""
    return decide_link(session, actor=actor, kind=p["kind"], from_key=p["from"], to_key=p["to"], version=p["version"],
                       answer=p["answer"], view_ms=p["view_ms"], now=now)


def perform_agent(session: Any, name: Any, *, agent: str, body: Mapping[str, Any],
                  now: Optional[datetime.datetime] = None) -> tuple[ActionType, dict[str, Any]]:
    """코드(에이전트) 길 액션 하나 — 꼴 검사(:data:`.actions.AGENT_ACTION_TYPES`) → 서비스. 제안만 만든다(원본은 그대로).

    제안한 이는 늘 ``agent:<이름>`` 이라 관문 셋(:mod:`.ai_gates`)이 돈다. 커밋은 호출자 몫이다.

    Raises:
        BrainError 갈래(꼴 · 대상 · 관문).
    """
    action, params = parse(name, body, agent=True)
    when = now or now_utc_naive()
    if action.name == "report_conflict":
        change = build_conflict_proposal(session, key=params["key"], proposer=Proposer.agent_named(agent), now=when,
                                         propose_create=propose_create)
        return action, {"message": action.done, "change_id": change.id, "op": change.op, "grade": change.grade}
    raise BrainShapeError([f"action: 실행 길이 없는 액션 {action.name}"])  # pragma: no cover


def perform(session: Any, name: Any, *, actor: Any, body: Mapping[str, Any],
            now: Optional[datetime.datetime] = None) -> tuple[ActionType, dict[str, Any]]:
    """액션 하나 — 꼴 검사 → 서비스. 돌려주는 값: (액션, 결과 값 — 끝난 말 ``message`` 포함).

    Raises:
        BrainError 갈래(꼴 · 권한 · 대상 · 기준 판 · 확인 · 막힘).
    """
    action, params = parse(name, body)
    data = _dispatch(action.name, session, actor, params, now or now_utc_naive())
    return action, {"message": action.done, **data}
