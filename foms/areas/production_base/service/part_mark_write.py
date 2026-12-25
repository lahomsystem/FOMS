"""도면 카드 누름 하나를 주문을 잠근 채 판정하고 표시 · 이벤트 · 공정 칸 · 감사를 한 트랜잭션에 쓴다."""

from __future__ import annotations

import copy
import datetime
import hashlib
import json
from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any, Optional

from sqlalchemy import insert, update
from sqlalchemy.orm.attributes import flag_modified

from foms.areas.production_base.queries.part_receivers import receiver
from foms.areas.production_base.queries.part_steps_sync import (
    step_change_body,
    step_event_rows,
)
from foms.areas.production_base.schemas.start_run import VIA_PART_MARKS
from foms.areas.production_base.service.date_groups import order_date_groups, ready_day
from foms.areas.production_base.service.factory_home import factory_ready
from foms.areas.production_base.service.factory_scope import factory_gate
from foms.areas.production_base.service.order_card import is_order_key, order_entry
from foms.areas.production_base.service.part_access import (
    can_revert_completed,
    is_part_admin,
)
from foms.areas.production_base.service.part_constants import (
    MARK_STATE_BASIC,
    MARK_STATE_DONE,
    MARK_STATE_NONE,
    PART_INSPECT,
    PRODUCTION_PART_LABELS,
)
from foms.areas.production_base.service.part_mark_decide import decide_mark
from foms.areas.production_base.service.part_mark_gates import (
    Gate,
    _hold_active,
    hand_step_gate,
    inspect_gate,
    order_gate,
)
from foms.areas.production_base.service.part_mark_notes import (
    actor_name,
    event_payload,
    gave_body,
    holders_before,
    mark_note,
)
from foms.areas.production_base.service.part_mark_rules import (
    ACTION_BASIC,
    ACTION_CHECK,
    ACTION_DONE,
    ACTION_JOIN,
    ACTION_TAKE,
    ACTION_TAKEOVER,
    DECISION_APPLY,
    DECISION_CONFLICT,
    DECISION_FORBIDDEN,
    DECISION_INVALID,
    DECISION_SAME,
    RECEIVER_NOT_ALLOWED,
    SEEN_BY_UNSET,
    TARGET_GONE,
    MarkDecision,
    MarkSnapshot,
    mark_payload,
    next_mark_values,
    receiver_not_allowed_message,
    target_gone_message,
)
from foms.areas.production_base.service.part_marks_query import (
    order_marks,
    orders_with_current_run,
)
from foms.areas.production_base.service.part_progress import complete_state
from foms.areas.production_base.service.part_receivers import can_receive
from foms.areas.production_base.service.part_steps_sync import (
    apply_part_step_changes,
    plan_part_step_changes,
)
from foms.areas.production_base.service.restart_card import RESTART_ACTIONS, VIA_RESTART
from foms.areas.production_base.service.restart_card import closing as restart_closing
from foms.areas.production_base.service.start_rollback import (
    check_cancel_notice,
    plan_start_rollback,
    run_tail,
)
from foms.areas.production_base.service.start_run import (
    CARD_START_NOTE,
    PRODUCTION_START_POLICY_ID,
    card_start_audit_values,
    new_run_values,
    record_start_in_sd,
    started_event_values,
)
from foms.areas.production_base.service.write_access import can_write_production
from foms.services.audit_message_display import action_label, describe_order_action
from foms.services.datetime_kst import now_utc_naive
from foms.services.drawing_confirm_cleanup import resolve_final_drawing_files
from foms.services.orders.audit_order_context import order_audit_context
from foms.services.orders.drawing_factory import (
    factory_done_entry,
    has_second_factory,
    present_factories,
    sheet_factory,
)
from foms.services.orders.drawing_fix import (
    complete_blocked,
    factory_complete_blocked,
    file_successor,
)
from foms.services.orders.revision import execute_order_mutation, lock_order_row
from foms.services.orders.state_axes import read_main_stage
from models import (
    Order,
    OrderEvent,
    ProductionPartMark,
    ProductionRun,
    SecurityLog,
    User,
)

PART_MARK_EVENT = "PRODUCTION_PART_MARKED"

#: 공정 칸을 카드에 맞춰 바꿀 때의 정책 id. 손으로 체크하는 공정 API 와 같다.
STEP_SYNC_POLICY_ID = "PRODUCTION_STEP_CHECK"

#: 아직 시작 안 한 주문에서 누르면 제작이 시작되는 누름.
STARTING_ACTIONS: tuple[str, ...] = (ACTION_TAKE, ACTION_BASIC, ACTION_TAKEOVER, ACTION_JOIN, ACTION_CHECK)
NOT_CURRENT_MESSAGE = "도면이 바뀌었어요. [다시 받기]를 눌러 주세요."
NOT_IN_PRODUCTION_MESSAGE = "생산 단계 주문이 아니에요. [다시 받기]를 눌러 주세요."
NOT_FOUND_MESSAGE = "주문을 찾을 수 없어요."


class MarkRefusal(Exception):
    """요청을 거절하는 까닭(상태 · 코드 · 글 · 자료). API 가 응답으로 바꾼다."""

    def __init__(self, status: int, code: str, message: str, extra: Optional[dict[str, Any]] = None) -> None:
        super().__init__(message)
        self.status, self.code, self.message, self.extra = status, code, message, extra or {}

    @classmethod
    def from_gate(cls, gate: Gate, extra: Optional[dict[str, Any]] = None) -> "MarkRefusal":
        """막는 까닭(:class:`Gate`)을 거절로 바꾼다."""
        return cls(gate.status, gate.code, gate.message, {**gate.extra, **(extra or {})})


@dataclass(frozen=True)
class MarkRequest:
    """도면 한 장의 누름. 화면이 본 상태 · 담당 · 내 몫과, 대상(자리를 내주는 사람), 받는 사람(없으면 누른 사람)을 담는다."""

    order_id: int
    key: str
    part: str
    action: str
    seen: str
    seen_by: Any = SEEN_BY_UNSET
    seen_me: Optional[str] = None
    target_uid: Optional[int] = None
    to_uid: Optional[int] = None


@dataclass(frozen=True)
class MarkWrite:
    """쓸 표시 하나. 새 칸 값 · 이벤트 · 바뀌기 전 모습을 가지며 ``row_id`` 가 없으면 새 줄이다."""

    row_id: Optional[int]
    values: dict[str, Any]
    event: dict[str, Any]
    before: MarkSnapshot

    @property
    def view(self) -> Any:
        """``mark_payload`` 가 읽을 수 있는 줄 모습."""
        return SimpleNamespace(**self.values)


def check_order(order: Optional[Order]) -> Order:
    """잠근 주문이 살아 있는 ERP 주문이고 생산 단계인지 본다(아니면 404 · 409)."""
    if order is None or order.status == "DELETED" or order.deleted_at is not None or not order.is_erp_order:
        raise MarkRefusal(404, "NOT_FOUND", NOT_FOUND_MESSAGE)
    if read_main_stage(order) != "PRODUCTION":
        raise MarkRefusal(409, "NOT_IN_PRODUCTION", NOT_IN_PRODUCTION_MESSAGE)
    return order


def current_entry(order: Order, key: str, *, order_card: bool = True) -> dict[str, Any]:
    """지금 확정 도면에서 누른 도면을 찾는다. 교체된 옛 도면이거나 빠졌으면 409 다.

    확정 도면이 없는 주문은 주문 카드 ``@order`` 를 도면 한 장처럼 받는다(``order_card`` 가 거짓이면 받지 않는다). 도면이 한 장이라도
    있으면 ``@order`` 도 409 다.
    """
    files = resolve_final_drawing_files(order.structured_data)
    entry = next((e for e in files if e["key"] == key), None)
    if entry is None and order_card and not files and is_order_key(key):
        return order_entry()
    if entry is None:
        raise MarkRefusal(409, "DRAWING_NOT_CURRENT", NOT_CURRENT_MESSAGE)
    return entry


def plan_write(order: Order, entry: dict[str, Any], row: Optional[ProductionPartMark], *, part: str, target: str,
               user: Any, action: str, override: bool, decision: Optional[MarkDecision] = None,
               now: Optional[datetime.datetime] = None) -> MarkWrite:
    """표시 하나의 새 값과 이벤트 ``PRODUCTION_PART_MARKED`` 를 만든다. 쓰지는 않는다.

    ``decision`` 이 없으면 ``part_mark_rules.default_crew`` 로 사람 목록을 만든다.
    """
    now = now or now_utc_naive()
    before = MarkSnapshot.from_row(row)
    values = next_mark_values(row, order_id=int(order.id), drawing_key=entry["key"], part=part,
                              sheet_id=entry.get("sheet_id"), target=target, actor_id=user.id,
                              actor_name=actor_name(user), now=now, action=action, decision=decision)
    event = {"order_id": int(order.id), "event_type": PART_MARK_EVENT, "created_by_user_id": user.id, "created_at": now,
             "payload": event_payload(entry, before, part=part, target=target, user=user, action=action,
                                      override=override, decision=decision, crew_after=values["holders"])}
    return MarkWrite(row.id if row is not None else None, values, event, before)


def flush_writes(db: Any, writes: list[MarkWrite]) -> None:
    """표시 줄과 이벤트를 표마다 한 번에 쓴다. 도면 수가 늘어도 쿼리 수가 늘지 않아야 한다.

    두 표는 테이블 버전 신호(``VERSIONED_TABLES``)를 쓰지 않아 세션 훅을 거치지 않아도 된다.
    """
    inserts = [w.values for w in writes if w.row_id is None]
    updates = [{"id": w.row_id, **w.values} for w in writes if w.row_id is not None]
    if inserts:
        db.execute(insert(ProductionPartMark), inserts)
    if updates:
        db.execute(update(ProductionPartMark), updates)
    if writes:
        db.execute(insert(OrderEvent), [w.event for w in writes])


def restart_writes(order: Order, entry: dict[str, Any], rows: list[Any], user: Any, part: str, action: str,
                   target: Optional[str], now: datetime.datetime) -> list[MarkWrite]:
    """새 도면을 누를 때 같은 시트 · 같은 공정의 옛 도면 줄을 완료로 닫는 쓰기를 만든다(``restart_card.closing``).

    새 도면에서 시작 · 같이 작업을 눌렀으면 누른 사람 몫만 닫는다. 새 도면에서 그 공정이 끝났으면 남은 몫을 모두 닫는다. 끝난 뒤에는 다시
    시작 카드가 안 떠서 달리 닫을 길이 없기 때문이다. 이미 읽은 줄만 보고 DB 는 읽지 않는다.
    """
    finished = target in (MARK_STATE_DONE, MARK_STATE_BASIC)
    if action not in RESTART_ACTIONS and not finished:
        return []
    sd = order.structured_data if isinstance(order.structured_data, dict) else {}
    keys = {e["key"] for e in resolve_final_drawing_files(sd)}
    out = []
    for row, decision in restart_closing(int(order.id), rows, entry, keys, part, user.id, actor_name(user), now,
                                         file_successor(sd).get(entry["key"], ""), everyone=finished):
        write = plan_write(order, {"key": row.drawing_key, "sheet_id": row.sheet_id}, row, part=part, target=decision.target,
                           user=user, action=ACTION_DONE, override=False, decision=decision, now=now)
        write.event["payload"]["via"] = VIA_RESTART
        out.append(write)
    return out


def write_audit(db: Any, user: Any, note: str, detail: dict[str, Any], order: Optional[Order] = None,
                order_count: int = 0) -> None:
    """감사 한 줄을 같은 트랜잭션에 쓴다. 요청 하나에 한 줄이고, 여러 주문을 바꿨으면 주문 수를 적는다."""
    if order is not None:
        context = order_audit_context(order)
        message = describe_order_action(order_id=order.id, action=PART_MARK_EVENT, note=note, **context)
        target_id: Optional[int] = int(order.id)
    else:
        context, target_id = {}, None
        message = f"주문 {order_count}건 — {action_label(PART_MARK_EVENT)}: {note}"
    db.add(SecurityLog(user_id=user.id, action=PART_MARK_EVENT, target_type="order", target_id=target_id,
                       message=message, detail={**detail, **context}))


def after_views(rows: list[Any], writes: list[MarkWrite]) -> dict[int, list[Any]]:
    """이번 쓰기를 반영한 표시 줄을 주문마다 준다. 읽은 줄 위에 새 값을 덮으며 DB 를 다시 읽지 않는다."""
    views: dict[tuple[int, str, str], Any] = {
        (int(r.order_id), str(r.drawing_key), str(r.part)): r for r in rows}
    for w in writes:
        views[(int(w.values["order_id"]), str(w.values["drawing_key"]), str(w.values["part"]))] = w.view
    out: dict[int, list[Any]] = {}
    for (order_id, _key, _part), view in views.items():
        out.setdefault(order_id, []).append(view)
    return out


def step_note(changes: list[dict[str, Any]]) -> str:
    """감사 글 뒤에 붙는 " · 공정 재단 켬". 바뀐 칸이 없으면 빈 글."""
    words = [f"{PRODUCTION_PART_LABELS.get(c['key'], c['key'])} {'켬' if c['done'] else '끔'}" for c in changes]
    return f" · 공정 {', '.join(words)}" if words else ""


def apply_order_changes(db: Any, orders: list[Order], marks: dict[int, list[Any]], user: Any, *,
                        parts: tuple[str, ...], starting: set[int],
                        cleared: tuple[str, ...] = (), closing: Any = None) -> tuple[list[dict[str, Any]], list[int]]:
    """표시가 바뀐 주문의 공정 칸을 맞추고, 필요하면 제작을 시작한다.

    ``execute_order_mutation`` 을 한 번만 불러 주문마다 버전이 한 번만 오른다. 바꿀 것이 없으면 DB 도 버전도 건드리지 않는다.
    제작이 시작되면 정책이 ``STATE_PRODUCTION_START``, 아니면 공정 API 와 같은 ``PRODUCTION_STEP_CHECK`` 다.

    Args:
        orders: 표시가 바뀐 주문(이미 잠겨 있다).
        marks: 이번 쓰기를 반영한 주문별 표시 줄.
        parts: 맞출 공정(누른 공정).
        starting: 제작을 시작할 주문 id. 잠근 뒤 회차가 없는 것을 확인한 것이다.
        cleared: 완료 줄이 미정이 된 공정.
        closing: 제작 시작을 되돌릴 계획(``start_rollback``).

    Returns:
        (바뀐 공정 칸 ``[{order_id, key, done}]``, 제작이 시작된 주문 id).
    """
    changed = sorted({int(o.id) for o in orders if int(o.id) in starting or closing
                      or plan_part_step_changes(o.structured_data, marks.get(int(o.id), []), parts, cleared)})
    if not changed:
        return [], []
    out: list[dict[str, Any]] = []
    started: list[int] = []

    def _mutate(sess: Any, locked: list[Order]) -> dict[int, list[str]]:
        at_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
        events: list[dict[str, Any]] = []
        runs: list[dict[str, Any]] = []
        audits: list[dict[str, Any]] = []
        for order in locked:
            oid = int(order.id)
            sd = copy.deepcopy(order.structured_data if isinstance(order.structured_data, dict) else {})
            changes = plan_part_step_changes(sd, marks.get(oid, []), parts, cleared)
            apply_part_step_changes(sd, changes, at_iso=at_iso)
            events += step_event_rows(oid, changes, actor_user_id=user.id, actor_name=actor_name(user))
            out.extend(step_change_body(oid, c) for c in changes)
            if oid in starting:  # 회차가 없는 것은 잠근 채 확인했다. 겹쳐도 부분 유일 색인이 막는다
                record_start_in_sd(order, sd, user, note=CARD_START_NOTE)
                runs.append(new_run_values(oid, sd))
                events.append(started_event_values(oid, user.id, via=VIA_PART_MARKS))
                audits.append(card_start_audit_values(order, user))
                started.append(oid)
            elif closing:  # 표시가 모두 미정이면 도면이 시작한 회차를 닫는다(재대입도 거기서 한다)
                closing.apply(order, sd, user, events, audits)
            else:
                order.structured_data = sd
                flag_modified(order, "structured_data")
        for table, rows in ((ProductionRun, runs), (OrderEvent, events), (SecurityLog, audits)):
            if rows:  # 표마다 INSERT 한 번(주문 수와 무관)
                sess.execute(insert(table), rows)
        return {int(o.id): ["ORDERS_INDEX", f"ORDER_DETAIL:{o.id}"] for o in locked}

    policy = PRODUCTION_START_POLICY_ID if starting else closing.policy_id if closing else STEP_SYNC_POLICY_ID
    scope = hashlib.sha256(f"{policy}:part_marks:{changed}".encode("utf-8")).hexdigest()
    body = json.dumps({"orders": changed, "user": user.id, "start": sorted(starting)}, sort_keys=True)
    execute_order_mutation(db, actor_user_id=user.id, policy_id=policy, order_ids=changed, scope_hash=scope,
                           request_hash=hashlib.sha256(body.encode("utf-8")).hexdigest(), mutation=_mutate)
    return out, started


def mark_body(row: Any, order_id: int, key: str, part: str) -> dict[str, Any]:
    """응답에 싣는 표시 하나(``mark_payload`` 에 주문 · 도면 · 공정을 붙인다)."""
    return {**mark_payload(row), "order_id": order_id, "drawing_key": key, "part": part}


def _complete_blocked(sd: Any) -> bool:
    """제작 완료가 막힌 주문인지. 보류이거나, 주문 전체 또는 도면 하나라도 고치는 중이면 막힌다. 제작 완료 API 와 같은 판정이다."""
    return _hold_active(sd) or complete_blocked(sd)


def _factory_complete_blocked(sd: Any, entry: dict[str, Any]) -> bool:
    """그 도면이 속한 공장의 [N공장 완료]가 막혔는지. 공장 완료 API 와 같은 판정이고, 마지막 공장이면 [제작 완료] 판정도 본다."""
    factory = sheet_factory(sd, entry)
    final = all(factory_done_entry(sd, f) is not None for f in present_factories(sd) if f != factory)
    return _hold_active(sd) or factory_complete_blocked(sd, factory, final=final)


def order_ready(order: Order, views: list[Any], user: Any, req: MarkRequest, target: Optional[str]) -> Optional[dict]:
    """마지막 검수를 완료한 뒤 "제작 완료할까요?"를 물을지 정한다. DB 는 읽지 않는다.

    주문이 다 끝났고, 생산 단계이고, 보류나 도면 고치는 중이 아니고, 누른 사람에게 생산 쓰기 권한이 있을 때만 ``{order_id}`` 를 준다.
    """
    if req.part != PART_INSPECT or target != MARK_STATE_DONE:
        return None
    sd = order.structured_data if isinstance(order.structured_data, dict) else {}
    if read_main_stage(order) != "PRODUCTION" or _complete_blocked(sd) or not can_write_production(user):
        return None
    if has_second_factory(sd):  # 두 공장이 섞인 주문은 공장마다 묻는다(_factory_ready)
        return None
    return {"order_id": int(order.id)} if complete_state(sd, views)["ready"] else None


def date_ready(order: Order, views: list[Any], user: Any, req: MarkRequest, target: Optional[str],
               ready: Optional[dict]) -> dict[str, Any]:
    """날짜를 나눈 주문에서 이 검수로 앞 날짜의 도면이 다 끝났으면 ``{"date_ready": {order_id, date}}`` 를 준다.

    아니면 빈 사전이다. 주문 전체 제작 완료를 묻는 때(``ready``)는 그쪽이 먼저다. 막는 조건은 :func:`order_ready` 와 같다.
    """
    if ready is not None or req.part != PART_INSPECT or target != MARK_STATE_DONE:
        return {}
    sd = order.structured_data if isinstance(order.structured_data, dict) else {}
    if read_main_stage(order) != "PRODUCTION" or _complete_blocked(sd) or not can_write_production(user):
        return {}
    day = ready_day(sd, views, req.key, groups=order_date_groups(order, sd))
    return {"date_ready": {"order_id": int(order.id), "date": day}} if day else {}


def _factory_ready(order: Order, entry: dict[str, Any], views: list[Any], user: Any, req: MarkRequest,
                   target: Optional[str]) -> Optional[dict]:
    """두 공장이 섞인 주문에서 "2공장 제작 완료할까요?"를 물을지 정한다(``factory_home.factory_ready``). DB 는 읽지 않는다."""
    sd = order.structured_data if isinstance(order.structured_data, dict) else {}
    return factory_ready(sd, entry, views, user, order_id=int(order.id), part=req.part, target=target,
                         stage=read_main_stage(order), hold=_factory_complete_blocked(sd, entry))  # 막혔으면 묻지 않는다


def _note(req: MarkRequest, write: MarkWrite, decision: MarkDecision, user: Any) -> str:
    """감사 글. 남의 몫을 바꿨으면 관리자는 "(관리자 덮어쓰기)", 반장은 "(대신 처리)"가 붙는다."""
    return mark_note(req.part, decision.action or req.action, write.before, decision.target, write.values["holders"],
                     user=user, override=decision.override, admin_tail=is_part_admin(user), decision=decision)


def _refusal(db: Any, decision: MarkDecision, server_mark: dict[str, Any]) -> MarkRefusal:
    """판정의 거절을 응답 거절로 바꾼다. 고른 사람이 빠졌을 때(``TARGET_GONE``)만 그 이름을 사용자 표에서 읽는다."""
    if decision.kind == DECISION_CONFLICT:
        return MarkRefusal(409, "MARK_CONFLICT", decision.message, server_mark)
    if decision.kind == DECISION_FORBIDDEN:
        return MarkRefusal(403, decision.code, decision.message)
    message = decision.message
    if decision.code == TARGET_GONE and decision.target_uid is not None:
        gone = db.get(User, decision.target_uid)
        message = target_gone_message(actor_name(gone) or "") if gone is not None else message
    return MarkRefusal(decision.status, decision.code, message, server_mark)


def _decide(db: Any, req: MarkRequest, order: Order, entry: dict[str, Any], rows: list[Any], row: Any, user: Any,
            admin: bool, now: datetime.datetime) -> MarkDecision:
    """상태 바뀜 표와 막는 까닭을 차례로 보고 받아들인 결정을 돌려준다. 막히면 :class:`MarkRefusal` 을 던진다.

    차례: 잘못된 짝(400) → 이미 된 결과(막힘을 안 보고 성공) → 남의 공장 도면(403) → 보류 · 도면 고치는 중 · 손 체크 칸(409) →
    경합(409) → 받는 사람(409) → 권한(403)과 그 밖의 거절 → 검수 순서(409).
    막는 까닭은 시작과 같이 작업을 바꿔 준 뒤의 누름으로 본다. 경합 · 막힘 응답에는 서버의 지금 표시(``mark``)를 싣는다.
    남에게 줄 때만 받는 사람을 잠근 뒤에 한 번 읽는다. 그사이 바뀐 값으로 판정하지 않기 위해서다.
    """
    sd = order.structured_data
    giving = req.action == ACTION_TAKEOVER and req.to_uid not in (None, user.id)
    taker = receiver(db, req.to_uid) if giving else None
    decision = decide_mark(MarkSnapshot.from_row(row), action=req.action, seen=req.seen, actor_id=user.id, admin=admin,
                           seen_by=req.seen_by, seen_me=req.seen_me, target_uid=req.target_uid,
                           actor_name=actor_name(user), now=now, label=PRODUCTION_PART_LABELS[req.part],
                           to_uid=req.to_uid if giving else None, to_name=actor_name(taker) if taker is not None else None)
    if decision.kind == DECISION_INVALID:
        raise MarkRefusal(400, "BAD_REQUEST", decision.message)
    if decision.kind == DECISION_SAME:
        return decision  # 같은 사람이 같은 결과를 이미 냈으면 막힘을 보지 않고 성공으로 답한다
    action = decision.action or req.action
    server_mark = {"mark": mark_body(row, req.order_id, req.key, req.part)}
    gate = (factory_gate(user, sd, entry, action=action, row=row)
            or order_gate(sd, action, entry, lead=can_revert_completed(user)) or hand_step_gate(sd, rows, req.part))
    if gate is not None:
        raise MarkRefusal.from_gate(gate, server_mark)
    if giving and decision.kind != DECISION_CONFLICT and not can_receive(taker, req.part, sheet_factory(sd, entry)):
        name = actor_name(taker) if taker is not None else ""  # 그사이 꺼졌거나 그 공정 · 공장 사람이 아니거나 없는 계정
        raise MarkRefusal(409, RECEIVER_NOT_ALLOWED, receiver_not_allowed_message(name or ""), server_mark)
    if decision.kind != DECISION_APPLY:
        raise _refusal(db, decision, server_mark)
    gate = inspect_gate(sd, rows, req.key, req.part, action, seen_basic=str(getattr(row, "state", "")) == MARK_STATE_BASIC)
    if gate is not None:
        raise MarkRefusal.from_gate(gate, server_mark)
    return decision


def mark_one(db: Any, user: Any, admin: bool, req: MarkRequest, *, dry: bool = False, seen_cancel: Optional[bool] = None) -> dict[str, Any]:
    """도면 한 장의 누름을 처리한다. 잠금 → 검사와 판정 → 표시 쓰기 → 주문 쓰기 → 감사 차례이고, 커밋은 부르는 쪽이 한다.

    ``dry`` 는 [시작 취소] 창의 미리 보기다. 잠금과 쓰기 없이 제작 시작까지 되돌아가는지만 본다. ``seen_cancel`` 은 그 창이 보여 준
    값이고, 지금 판정과 다르면 409 ``CANCEL_NOTICE_STALE`` 이다(None 이면 견주지 않는다).

    Returns:
        ``{mark, order_step, changed, run_started, run_cancelled, order_ready, factory_ready, joined_late,
        notice, proxied}``.
        이미 된 결과면 ``changed`` 가 False 다. 바뀌었으면 알람이 읽는 ``holders_before``(담당 바꾸기면 ``gave`` 도)가 붙는다. 두 공장이
        섞인 주문은 ``order_ready`` 대신 ``factory_ready``, 날짜를 나눈 주문은 앞 날짜가 끝났을 때 ``date_ready`` 가 있다.
        ``joined_late`` · ``notice`` 는 늦은 시작이 같이 작업으로 바뀐 것, ``proxied`` 는 PC [완료 처리]가 대신 완료가 된 것이다.
    """
    order = check_order(db.get(Order, req.order_id, populate_existing=True) if dry else lock_order_row(db, req.order_id))
    entry = current_entry(order, req.key)
    rows = order_marks(db, req.order_id)  # 네 공정을 한 번에 읽는다. 검수 순서 · 손 체크 · 완료 물음이 모두 쓴다
    row = next((r for r in rows if r.drawing_key == req.key and r.part == req.part), None)
    now = now_utc_naive()
    decision = _decide(db, req, order, entry, rows, row, user, admin, now)
    extra = {"joined_late": decision.joined_late, "notice": decision.notice or None, "proxied": decision.proxied}
    if decision.kind != DECISION_APPLY:
        ready = order_ready(order, rows, user, req, decision.target)
        return {"mark": mark_body(row, req.order_id, req.key, req.part), "order_step": None, "changed": False,
                "run_started": False, "run_cancelled": False, "order_ready": ready,
                "factory_ready": _factory_ready(order, entry, rows, user, req, decision.target), **extra,
                **date_ready(order, rows, user, req, decision.target, ready)}
    action = decision.action or req.action
    write = plan_write(order, entry, row, part=req.part, target=decision.target, user=user, action=action,
                       override=decision.override, decision=decision, now=now)
    # 옛 도면 닫기
    closes = restart_writes(order, entry, rows, user, req.part, action, decision.target, now) if not dry else []
    if not dry:
        flush_writes(db, [write, *closes])
    starting = set()
    if action in STARTING_ACTIONS and decision.target != MARK_STATE_NONE:
        starting = {req.order_id} - orders_with_current_run(db, [req.order_id])  # 잠근 채 회차를 찾는다
    views = after_views(rows, [write, *closes])
    finished_before = write.before.state in (MARK_STATE_DONE, MARK_STATE_BASIC)  # 완료 · 기본에서 미정이 되면 공정 칸도 맞춘다
    cleared = (req.part,) if finished_before and decision.target == MARK_STATE_NONE else ()
    closing = plan_start_rollback(db, order, views[req.order_id], (req.part,), cleared, target=decision.target)
    if dry:  # 미리 보기는 여기까지 읽기만 한다
        return {"changed": False, "run_cancelled": bool(closing)}
    check_cancel_notice(seen_cancel, closing, MarkRefusal)  # 창에 보인 것과 다르면 409. 위 표시 쓰기는 API 가 되돌린다
    steps, started = apply_order_changes(db, [order], views, user, parts=(req.part,), starting=starting, cleared=cleared,
                                         closing=closing)
    write_audit(db, user, _note(req, write, decision, user) + step_note(steps) + run_tail(started, closing),
                {"key": req.key, "part": req.part, "action": action, "from": write.before.state,
                 "to": decision.target, "override": decision.override, "order_steps": steps, "run_started": bool(started),
                 "run_cancelled": bool(closing), "joined_late": decision.joined_late}, order=order)
    if action == ACTION_TAKEOVER:  # 화면 알림과 알람이 누가 누구 자리를 누구에게 줬는지 읽는다
        extra["gave"] = gave_body(req.order_id, req.key, req.part, user, decision)
    extra["holders_before"] = holders_before(write.before)
    after = views.get(req.order_id, [])
    ready = order_ready(order, after, user, req, decision.target)
    return {"mark": mark_body(write.view, req.order_id, req.key, req.part), "order_step": steps[0] if steps else None,
            "changed": True, "run_started": bool(started), "run_cancelled": bool(closing), "order_ready": ready,
            "factory_ready": _factory_ready(order, entry, after, user, req, decision.target), **extra,
            **date_ready(order, after, user, req, decision.target, ready)}
