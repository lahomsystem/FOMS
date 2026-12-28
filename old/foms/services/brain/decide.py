"""제안함 결정 — 넣기 · 고쳐 넣기 · 거절 · 한꺼번에 넣기(등급 A 만) · AI 제안 저절로 닫기(설계서 7.5 승인 흐름 · D101 · D103).

**정본을 쓰는 길은 여전히 :func:`.apply.apply_change` 하나**다. 여기는 그 앞에서 결정마다 다시 확인한다:

1. **권한**(:func:`.access.approval_problem` — 반영 동작이 한 번 더 본다) · **보기 범위**(그 항목 · 새 보기 범위를 볼 수 있어야 —
   볼 수 없으면 없는 제안과 같은 답).
2. **기준 판** — 화면이 보낸 기준 판이 제안의 기준 판과 같아야 하고, 반영 동작이 지금 판과 다시 견준다.
3. **고쳐 넣기** — 승인자가 고친 '후' 값으로 제안을 고치고(처음 값은 ``proposed`` 로 남김) 꼴 · 글 관문을 다시 돌린 뒤 넣는다.
4. **등급 B** — 핵심 값 하나(:func:`.review_rules.confirm_value`)를 화면이 보낸 글과 견준다.

결정 시간(화면이 잰 밀리초) · 제안 나이 · 고쳐 넣음 · 한꺼번에는 감사 줄에 숫자 · 코드로만 남는다(:mod:`.metrics` 가 센다).
커밋은 호출자 몫이다.
"""

from __future__ import annotations

import copy
import datetime
from typing import Any, Iterable, Mapping, Optional

from sqlalchemy import select, update
from sqlalchemy.orm import aliased
from sqlalchemy.orm.attributes import flag_modified

from foms.persistence.brain.models import BrainChange, BrainObject
from foms.services.brain.access import approval_problem, wide_bins
from foms.services.brain.answers import drop_answer
from foms.services.brain.apply import ApplyResult, apply_change, reject_change
from foms.services.brain.constants import (
    BULK_MAX, CHANGE_APPLIED, DIRECT_ACTION, CHANGE_EXPIRED, CHANGE_OPEN, CHANGE_REJECTED, GRADE_A, GRADE_B, HUMAN_EDIT_FIELDS, LINK_OPS,
    BUNDLE_ACTIONS, MERGE_ACTION, OP_CREATE, OP_LINK_ADD, OP_LINK_REMOVE, OP_UPDATE, OWNER_CARD_ACTIONS, RECHECK_ACTION,
)
from foms.services.brain.errors import (
    BrainConfirmError, BrainConflictError, BrainError, BrainPermissionError, BrainShapeError, BrainTargetError,
)
from foms.services.brain.gates import merge_gates, payload_gates, text_gates
from foms.services.brain.inbox import capped_clause, current_join, link_versions, visible_clause
from foms.services.brain.inbox_bins import BIN_RULES, bulk_ok_any_grade, card_bin, change_ends, label_only_change
from foms.services.brain.proposals import Proposer, known_text, link_target_type, propose_link, propose_rollback
from foms.services.brain.reject_notes import clean_line, drop_decision, drop_unsure, is_unsure, keep_decision
from foms.services.brain.review_rules import ai_cutoff, clamp_ms, confirm_value
from foms.services.brain.schemas import PAYLOAD, edit_props
from foms.services.brain.scope import viewer_of
from foms.services.brain.store import current_link, current_object, values_of
from foms.services.datetime_kst import now_utc_naive
from models import SecurityLog


#: '방금 정한 것 되돌리기'를 받는 동안(거절한 때부터) · 같이 되돌리는 지식 고침의 까닭 글.
REOPEN_WINDOW = datetime.timedelta(hours=24)
REASON_REOPEN = "방금 정한 것 되돌리기 — 그 답으로 넣은 고침을 앞 글로"
REASON_REOPEN_LINK = "방금 정한 것 되돌리기 — 다른 곳으로 고르며 넣은 연결을 뺌"
#: ⑥ 카드에서 '다른 곳'을 골라 닫은 처음 제안의 결정 동작(:mod:`.link_pick` — 거절로 닫혀 같은 짝이 다시 오지 않는다).
PICK_OTHER_ACTION = "link_pick_other"
_REOPENABLE = ("reject", PICK_OTHER_ACTION)


def expire_ai_proposals(session: Any, *, now: datetime.datetime) -> int:
    """만든 뒤 4주가 지난 **AI 제안만** '기간 끝남'으로 닫는다(사람 제안은 그대로). 닫은 수를 돌려주고 감사 한 줄."""
    result = session.execute(update(BrainChange).where(
        BrainChange.status == CHANGE_OPEN, capped_clause(), BrainChange.created_at < ai_cutoff(now),
    ).values(status=CHANGE_EXPIRED, decided_at=now, decided_action="expire")
        .execution_options(synchronize_session="fetch"))
    count = int(result.rowcount or 0)
    if count:
        session.add(SecurityLog(user_id=None, action="BRAIN_EXPIRE", target_type="brain_change", target_id=None,
                                timestamp=now, message=f"BRAIN_EXPIRE count={count}", detail={"count": count}))
    return count


def flag_stale_bases(session: Any, *, now: datetime.datetime) -> int:
    """열린 항목 제안 가운데 기준 판이 지금 판과 다른데 표시가 없는 것에 '기준 판 바뀜' 시각을 적는다(밤 단계 — 반영 동작이
    바로 적지 못한 옛 제안까지 맞춘다). 적은 수를 돌려준다."""
    cur = aliased(BrainObject)
    rows = session.execute(select(BrainChange.id, BrainChange.op, BrainChange.base_version, cur.version)
                           .outerjoin(cur, current_join(cur))
                           .where(BrainChange.status == CHANGE_OPEN, BrainChange.base_changed_at.is_(None),
                                  BrainChange.op.notin_(LINK_OPS))).all()
    stale = [i for i, op, base, version in rows if (version is not None if op == OP_CREATE else version != base)]
    if stale:
        session.execute(update(BrainChange).where(BrainChange.id.in_(stale)).values(base_changed_at=now)
                        .execution_options(synchronize_session="fetch"))
    return len(stale)


def record_proposal(session: Any, change: BrainChange, *, actor_id: int, now: datetime.datetime) -> None:
    """사람이 화면에서 만든 제안 — 감사 한 줄(제안 번호 · 동작 · 키 · 등급 — 글 없음)."""
    session.add(SecurityLog(user_id=actor_id, action="BRAIN_PROPOSE", target_type="brain_change", target_id=change.id,
                            timestamp=now, message=f"BRAIN_PROPOSE change={change.id} op={change.op} key={change.item_key}",
                            detail={"op": change.op, "grade": change.grade,
                                    "rollback_of": change.rollback_of_version}))


def _locked(session: Any, change_id: Any, actor: Any) -> BrainChange:
    """제안을 잠가 읽고 결정할 사람인지 본다 — 없음 · 결정할 수 없음 · 볼 수 없음은 모두 권한 오류(호출자가 같은 404)."""
    try:
        number = int(change_id)
    except (TypeError, ValueError):
        raise BrainPermissionError("제안 번호가 아니다") from None
    change = session.get(BrainChange, number, with_for_update=True, populate_existing=True)
    if change is None:
        raise BrainPermissionError("없는 제안이다")
    _check_reader(session, change, actor)
    return change


def _locked_open(session: Any, change_id: Any, actor: Any) -> BrainChange:
    """:func:`_locked` 뒤 열린 제안인지 본다 — 닫힌 제안은 대상 오류(409). 차례가 이래야 볼 수 없는 제안의 닫힘 여부도
    새지 않는다."""
    change = _locked(session, change_id, actor)
    if change.status != CHANGE_OPEN:
        raise BrainTargetError(f"열린 제안이 아니다: {change.id}")
    return change


def _check_reader(session: Any, change: BrainChange, actor: Any) -> None:
    """결정할 수 있고 볼 수 있는 사람인가 — 아니면 권한 오류(호출자가 없는 제안과 같은 404)."""
    viewer = viewer_of(actor)
    types = [change.item_type] + ([link_target_type(session, change.link_to)] if change.op in LINK_OPS else [])
    problem = approval_problem(viewer, op=change.op, layer=change.layer, types=types,
                               label_only=label_only_change(change.op, change.fields),
                               merge=change.action in OWNER_CARD_ACTIONS)  # 합치기 · 다시 보기 카드는 사장님만
    if problem is not None:
        raise BrainPermissionError(problem)
    cur = aliased(BrainObject)
    seen = session.execute(select(BrainChange.id).outerjoin(cur, current_join(cur)).where(
        BrainChange.id == change.id, visible_clause(viewer, cur))).first()
    if seen is None:
        raise BrainPermissionError("볼 수 없는 제안이다")


def _current_version(session: Any, change: BrainChange) -> Optional[int]:
    """그 제안이 닿는 것의 지금 판(링크면 링크 판)."""
    if change.op in LINK_OPS:
        return link_versions(session, [change]).get((change.link_kind, change.link_from, change.link_to))
    current = current_object(session, change.item_key)
    return current.version if current is not None else None


def _timing(change: BrainChange, view_ms: Any, now: datetime.datetime, pick: Optional[str] = None,
            **flags: int) -> dict[str, Any]:
    """감사 줄 숫자 · 코드 — 화면이 잰 결정 시간(``ms`` — 1 이상 · 잰 때만) · 제안 나이(초) · 표시(``bulk`` · ``ms_share`` ·
    ``noted`` …) · 묶음 코드(``bin``) · 고른 것(``pick`` — 카드 다듬기 1단계 4). 글은 싣지 않는다."""
    detail: dict[str, Any] = {key: int(value) for key, value in flags.items() if value}
    ms = clamp_ms(view_ms)
    if ms is not None:
        detail["ms"] = ms
    if change.created_at is not None:
        detail["age_s"] = max(0, int((now - change.created_at).total_seconds()))
    detail["bin"] = card_bin(change.op, change.item_type, change.fields, change.link_kind, **change_ends(change))
    if pick:
        detail["pick"] = pick
    return detail


def _apply_edits(session: Any, change: BrainChange, edits: Mapping[str, Any]) -> None:
    """고쳐 넣기 — 바뀐 칸의 '후' 값만 고친다(처음 값은 ``proposed``). 고친 뒤 바뀐 칸이 없으면 대상 오류."""
    if change.op not in (OP_CREATE, OP_UPDATE):
        raise BrainShapeError(["edits: 새로 만듦 · 고침 제안만 고쳐 넣는다"])
    editable = set(HUMAN_EDIT_FIELDS) | {p.path for p in edit_props(change.item_type)}
    unknown = sorted(str(n)[:40] for n in edits if n not in editable)
    if unknown:
        raise BrainShapeError([f"edits: {sorted(editable)} 칸만 고쳐 넣는다 — {unknown}"])
    fields = copy.deepcopy(change.fields or {})
    current = values_of(current_object(session, change.item_key)) if change.op == OP_UPDATE else {}
    for name, value in edits.items():
        if name.startswith(PAYLOAD):
            _edit_payload(fields, current, name[len(PAYLOAD):], value)
            continue
        entry = fields.get(name) or {"before": current.get(name)}
        entry.setdefault("proposed", entry.get("after"))
        entry["after"] = value
        fields[name] = entry
    fields = {n: e for n, e in fields.items() if change.op == OP_CREATE or e.get("before") != e.get("after")}
    if not fields:
        raise BrainTargetError("바뀐 칸이 없다")
    change.fields = fields
    flag_modified(change, "fields")
    texts = [(fields.get(n) or {}).get("after") for n in ("name", "text") if n in fields]
    payload = fields.get("payload") or {}
    rechecked = merge_gates(text_gates(texts, known_text(session)),
                            payload_gates(payload.get("after"), payload.get("before")) if "payload" in fields else {})
    change.gates = {**(change.gates or {}), **rechecked}
    flag_modified(change, "gates")
    session.flush()  # 반영 동작이 제안을 DB 에서 다시 읽는다(populate_existing) — 고친 값을 먼저 내려 둔다


def _edit_payload(fields: dict[str, Any], current: Mapping[str, Any], sub: str, value: Any) -> None:
    """고쳐 넣기 — 실음 칸 속성 하나(``payload.<칸>``)의 '후' 값을 고친다(처음 실음 칸 전체는 ``proposed``). 빈 값은 칸 빼기."""
    base = current.get("payload") if isinstance(current.get("payload"), dict) else {}
    entry = fields.get("payload") or {"before": copy.deepcopy(base) or None, "after": copy.deepcopy(base)}
    entry.setdefault("proposed", copy.deepcopy(entry.get("after")))
    after = dict(entry.get("after") or {})
    if value is None or value == "" or value == []:
        after.pop(sub, None)
    else:
        after[sub] = value
    entry["after"] = after
    fields["payload"] = entry


def _check_confirm(change: BrainChange, confirm: Optional[Mapping[str, Any]],
                   typed: Optional[Mapping[str, Any]] = None) -> None:
    """등급 B — 핵심 값 하나를 화면이 보낸 글과 견준다(고쳐 넣기면 고친 값). 그 핵심 칸을 사람이 직접 고쳐 넣었으면(``typed``)
    고쳐 쓴 것이 확인이다(사장님 D177 — 이름표만 바꾸는 카드에서 내용을 고치면 핵심 칸이 내용으로 바뀐다)."""
    if change.grade != GRADE_B:
        return
    field, value = confirm_value(change.op, change.fields, change.item_type)
    if typed and field in typed:
        return
    got = confirm or {}
    if got.get("field") != field or str(got.get("value", "")) != value:
        raise BrainConfirmError(field)


def _picked_only(change: BrainChange, via_pick: bool) -> None:
    """다시 보기 카드는 고르기(:mod:`.link_pick` — 맞아요 · 옮기기 · 빼기)로만 정한다 — 그냥 거절로 닫으면 나중에 사람이 그 연결을
    빼려 할 때 '같은 제안이 거절됨'에 막히고, 그냥 승인은 까닭 한 줄 없이 연결을 뺀다(설계 글 3단계 4)."""
    if change.action == RECHECK_ACTION and not via_pick:
        raise BrainShapeError(["action: 다시 보기 카드는 맞아요 · 옮기기 · 빼기로 정한다"])


def apply_decision(session: Any, change_id: Any, *, actor: Any, base_version: Any = None,
                   confirm: Optional[Mapping[str, Any]] = None, edits: Optional[Mapping[str, Any]] = None,
                   view_ms: Any = None, now: Optional[datetime.datetime] = None,
                   bulk: bool = False, ms_share: Optional[int] = None, pick: Optional[str] = None,
                   noted: bool = False, via_pick: bool = False, direct: bool = False,
                   group: Optional[str] = None) -> ApplyResult:
    """넣기 · 고쳐 넣기 — 권한 · 보기 범위 · 기준 판 · (고친 값) · 등급 B 확인을 다시 본 뒤 반영 동작 한 곳으로.

    ``ms_share`` 는 한꺼번에 승인의 표 시간 ÷ 줄 수, ``pick`` · ``noted`` · ``via_pick`` 은 ⑥ 카드 고르기(:mod:`.link_pick`), ``direct`` 는 사장님 바로 저장(:data:`DIRECT_ACTION` 로 남긴다), ``group`` 은 묶음 승인의 묶음 번호(:mod:`.group_decide` — 감사 줄에 남긴다).

    Raises:
        BrainTargetError · BrainPermissionError · BrainShapeError · BrainConflictError · BrainConfirmError.
    """
    now = now or now_utc_naive()
    expire_ai_proposals(session, now=now)
    change = _locked_open(session, change_id, actor)
    _picked_only(change, via_pick)
    if base_version != change.base_version:
        raise BrainConflictError(_current_version(session, change))
    if edits:
        _apply_edits(session, change, edits)
    ends = change_ends(change)
    if not (bulk_ok_any_grade(change.op, change.item_type, change.fields, change.link_kind, wide_bins(viewer_of(actor)),
                              **ends) or card_bin(change.op, change.item_type, change.fields, change.link_kind,
                                                  **ends) == BIN_RULES or pick is not None):
        # ① 이름표만 · ④ 사본 링크만 · ⑤ 계산기 항목 · ⑥ · 고르기 연결(끝 이름이 적힌 단추가 확인)은 확인할 핵심 값(글 · 금액)이 없다
        _check_confirm(change, confirm, edits)
    detail = _timing(change, view_ms, now, pick, edited=bool(edits), bulk=bulk, ms_share=ms_share or 0, noted=noted)
    if group:
        detail["group"] = group
    action = DIRECT_ACTION if direct else "bulk_apply" if bulk else ("edit_apply" if edits else "apply")
    result = apply_change(session, change.id, actor=actor, now=now, detail=detail, action=action)
    if is_unsure(change.gates):  # 모르겠음으로 미뤄 둔 카드 — 넣었으니 표시를 지운다
        drop_unsure(change)
        session.flush()
    return result


def reject_decision(session: Any, change_id: Any, *, actor: Any, code: str, view_ms: Any = None,
                    now: Optional[datetime.datetime] = None, note: Any = None, pick: Optional[str] = None,
                    via_pick: bool = False, group: Optional[str] = None) -> BrainChange:
    """거절(까닭 칩 + 한 줄) — 권한 · 보기 범위를 다시 본다. 기준 판은 보지 않는다(거절은 정본을 쓰지 않는다).

    ``note`` 는 사람이 적은 까닭 한 줄(비워도 받는다 — 옛 화면, :func:`.reject_notes.clean_line`). 있으면 ``gates.decision`` 에
    남기고 감사 줄에 ``noted`` 1(글은 감사 줄에 두지 않는다)."""
    now = now or now_utc_naive()
    expire_ai_proposals(session, now=now)
    change = _locked_open(session, change_id, actor)
    _picked_only(change, via_pick)
    line = clean_line(note, "note")
    detail = _timing(change, view_ms, now, pick, noted=line is not None)
    if group:  # 묶음에서 틀림 표시 — 묶음 번호를 감사 줄에 남긴다(:mod:`.group_decide`)
        detail["group"] = group
    out = reject_change(session, change.id, actor=actor, code=code, now=now, detail=detail)
    if line is not None or pick:
        keep_decision(out, pick=pick or "reject", note=line)
    else:
        drop_unsure(out)  # 모르겠음으로 미뤄 둔 카드 — 거절했으니 표시를 지운다
    session.flush()
    return out


def _undo_own_edit(session: Any, edit_id: int, actor: Any, actor_id: int, now: datetime.datetime) -> int:
    """되돌리는 답과 같이 내가 곧바로 넣은 지식 고침 하나를 앞 판으로(되돌리기 제안 → 반영 동작). 넣은 제안 번호.

    내가 올려 내가 승인한 고침만, 그 지식이 뒤에 또 바뀌지 않았을 때만(남의 고침을 덮지 않는다)."""
    edit = session.get(BrainChange, edit_id, with_for_update=True, populate_existing=True)
    if (edit is None or edit.status != CHANGE_APPLIED or edit.op != OP_UPDATE or edit.base_version is None
            or edit.decided_by != actor_id or edit.proposed_by != Proposer.user(actor_id).name
            or edit.decided_at is None or now - edit.decided_at > REOPEN_WINDOW):
        raise BrainTargetError("방금 내가 넣은 지식 고침이 아니다")
    current = current_object(session, edit.item_key)
    if current is None or current.change_id != edit.id:
        raise BrainTargetError("그 뒤에 또 바뀐 지식이다 — 회사 지식에서 직접 고친다")
    made = propose_rollback(session, key=current.item_key, to_version=int(edit.base_version), reason=REASON_REOPEN,
                            proposer=Proposer.user(actor_id), now=now, action="reopen")
    apply_change(session, made.id, actor=actor, now=now, action="reopen")
    return int(made.id)


def _undo_own_link(session: Any, link_id: int, actor: Any, actor_id: int, now: datetime.datetime) -> int:
    """⑥ 카드에서 '다른 곳'을 고르며 내가 곧바로 넣은 연결 하나를 뺀다(빼기 제안 → 반영 동작). 넣은 빼기 제안 번호.

    내가 올려 내가 넣은 연결만, 그 연결이 뒤에 또 바뀌지 않았을 때만(:func:`_undo_own_edit` 와 같은 꼴)."""
    added = session.get(BrainChange, link_id, with_for_update=True, populate_existing=True)
    if (added is None or added.status != CHANGE_APPLIED or added.op != OP_LINK_ADD or added.decided_by != actor_id
            or added.proposed_by != Proposer.user(actor_id).name or added.decided_at is None
            or now - added.decided_at > REOPEN_WINDOW):
        raise BrainTargetError("방금 내가 넣은 연결이 아니다")
    link = current_link(session, added.link_kind, added.link_from, added.link_to)
    if link is None or link.change_id != added.id:
        raise BrainTargetError("그 뒤에 또 바뀐 연결이다 — 회사 지식에서 직접 뺀다")
    made = propose_link(session, op=OP_LINK_REMOVE, kind=added.link_kind, from_key=added.link_from, to_key=added.link_to,
                        base_version=link.version, reason=REASON_REOPEN_LINK, proposer=Proposer.user(actor_id), now=now,
                        action="reopen", allow_rejected=True)
    apply_change(session, made.id, actor=actor, now=now, action="reopen")
    return int(made.id)


def reopen_decision(session: Any, change_id: Any, *, actor: Any, undo_edit: Optional[int] = None,
                    now: Optional[datetime.datetime] = None, undo_link: Optional[int] = None) -> BrainChange:
    """방금 정한 것 되돌리기(사장님 2026-11-20 '잘못 선택했는데 고치려면?') — **내가** :data:`REOPEN_WINDOW` 안에 거절한
    제안(③ 질문 카드의 답 셋도 거절로 닫힌다)을 다시 연다. 권한 · 보기 범위는 결정과 같다.

    ``undo_edit`` 은 그 답을 하며 곧바로 넣은 지식 고침(바깥 글이 맞아요 · 둘 다 맞아요)의 제안 번호 — 그 지식을 앞 판으로
    되돌린 뒤에 연다(:func:`_undo_own_edit` — 못 되돌리면 제안도 열지 않는다, 커밋은 호출자라 반쯤 되지 않는다). 거절해 둔
    동안 대상 지식이 바뀌었으면 '기준 판 바뀜' 시각을 적는다(:func:`flag_stale_bases` 와 같은 판정).

    ⑥ 카드에서 '다른 곳'을 골라 닫은 처음 제안(:data:`PICK_OTHER_ACTION`)도 다시 연다 — ``undo_link`` 는 그때 곧바로 넣은 연결의
    제안 번호(:func:`_undo_own_link` 로 뺀다). 남긴 거절 · 고르기 까닭(``gates.decision``)도 같이 뺀다."""
    now = now or now_utc_naive()
    change = _locked(session, change_id, actor)
    actor_id = int(viewer_of(actor).user_id or 0)
    if (change.status != CHANGE_REJECTED or change.decided_action not in _REOPENABLE or change.decided_by != actor_id
            or change.decided_at is None or now - change.decided_at > REOPEN_WINDOW):
        raise BrainTargetError("방금 내가 거절한 제안이 아니다")
    undone = _undo_own_edit(session, undo_edit, actor, actor_id, now) if undo_edit is not None else None
    if undo_link is not None:
        undone = _undo_own_link(session, undo_link, actor, actor_id, now)
    code = change.reject_code
    change.status, change.reject_code = CHANGE_OPEN, None
    change.decided_by = change.decided_at = change.decided_action = None
    drop_answer(change)  # ③ 질문 카드에 남긴 사장님 답(한 번에 저장 — :mod:`.answers`)도 같이 뺀다
    drop_decision(change)  # 거절 · 고르기 까닭 한 줄(:mod:`.reject_notes`)도
    if change.op not in LINK_OPS and change.base_changed_at is None:
        current = current_object(session, change.item_key)
        version = current.version if current is not None else None
        if (version is not None) if change.op == OP_CREATE else (version != change.base_version):
            change.base_changed_at = now
    detail = {"code": code, "action": "reopen", **({"undone_by": undone} if undone is not None else {})}
    session.add(SecurityLog(user_id=actor_id, action="BRAIN_REOPEN", target_type="brain_change", target_id=change.id,
                            timestamp=now, message=f"BRAIN_REOPEN change={change.id} op={change.op} key={change.item_key} "
                                                   f"code={code}", detail=detail))
    session.flush()
    return change


def bulk_apply(session: Any, change_ids: Iterable[Any], *, actor: Any,
               now: Optional[datetime.datetime] = None, view_ms: Any = None) -> dict[str, Any]:
    """한꺼번에 승인 — 등급 A, 또는 관리자의 ① 이름표만 · ④ 사본 링크만 · ⑤ 계산기 제품 · 옵션 · 상담팀장의 ① 제안(등급
    상관없음 — 설계서 7.9 · D151 · D167 · 온톨로지 4.1 D192).

    하나라도 받을 수 없는 제안이 섞이면 아무것도 쓰지 않는다(합치기 카드 · ⑥ 규칙 잇기 · 다시 보기 카드는 늘 한 장씩 — 설계 글
    2026-11-29 3절 · 카드 다듬기 2단계 1). ① · ④ 는 확인할 핵심 값이 글 · 금액이 아니라서 등급 B 확인 글을 서버가 채운다(표에서
    보인 값 그대로). 하나씩 저장점에서 넣고 막힌 것은 코드로 알린다. ``view_ms`` 는 표가 보인 시간 — 줄마다 감사 줄에 줄 수로 나눈
    몫(``ms_share``)과 ``bulk`` 1 을 남긴다(한 장 시간과 따로 센다)."""
    now = now or now_utc_naive()
    ids = list(dict.fromkeys(change_ids))
    if not ids or len(ids) > BULK_MAX or not all(isinstance(i, int) and not isinstance(i, bool) for i in ids):
        raise BrainShapeError([f"ids: 제안 번호 1 ~ {BULK_MAX}개여야 한다"])
    rows = {r.id: r for r in session.execute(select(
        BrainChange.id, BrainChange.grade, BrainChange.op, BrainChange.item_type, BrainChange.fields,
        BrainChange.link_kind, BrainChange.proposed_by, BrainChange.link_from, BrainChange.link_to, BrainChange.action)
        .where(BrainChange.id.in_(ids))).all()}
    if any(r.action == MERGE_ACTION or r.action in BUNDLE_ACTIONS for r in rows.values()):
        raise BrainShapeError(["ids: 합치기 · 묶음 · 결정 기록 카드는 한꺼번에 승인하지 않는다 — 한 장씩 본다"])
    if any(card_bin(r.op, r.item_type, r.fields, r.link_kind, **change_ends(r)) == BIN_RULES for r in rows.values()):
        raise BrainShapeError(["ids: 규칙 잇기 · 다시 보기 카드는 한꺼번에 승인하지 않는다 — 한 장씩 본다"])
    total = clamp_ms(view_ms)
    share = max(1, round(total / len(ids))) if total is not None else None
    bins = wide_bins(viewer_of(actor))
    wide = {i for i, r in rows.items()
            if bulk_ok_any_grade(r.op, r.item_type, r.fields, r.link_kind, bins, **change_ends(r))}
    if any(i not in rows or (rows[i].grade != GRADE_A and i not in wide) for i in ids):
        raise BrainShapeError(["ids: 한꺼번에 승인은 등급 A, 또는 관리자의 이름표만 · 사본 링크만 · 계산기 제품 · 옵션 · "
                               "상담팀장의 이름표만 제안만 받는다"])
    applied, failed = [], []
    for change_id in ids:
        base = session.execute(select(BrainChange.base_version).where(BrainChange.id == change_id)).scalar()
        try:
            confirm = None
            if change_id in wide:
                field, value = confirm_value(rows[change_id].op, rows[change_id].fields, rows[change_id].item_type)
                confirm = {"field": field, "value": value}
            with session.begin_nested():
                result = apply_decision(session, change_id, actor=actor, base_version=base, confirm=confirm, now=now,
                                        bulk=True, ms_share=share)
            applied.append({"id": change_id, "version": result.version, "release": result.release_no})
        except BrainError as exc:
            failed.append({"id": change_id, "code": exc.code})
    return {"applied": applied, "failed": failed}
