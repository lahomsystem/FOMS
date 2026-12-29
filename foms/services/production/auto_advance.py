"""공장이 ERP 를 안 쓸 때 — 시공일이 다가온 생산 주문을 시공으로 넘긴다(설계서 2026-12-09-construction-team-flow-without-production).

밤 단계 ``tools/cron/auto_advance_production.py`` 가 부른다. 쓰는 길은 사람이 [제작 완료]를 누를 때와 같다
(전이 엔진 ``PRODUCTION_COMPLETE`` → :func:`foms.services.production.complete_order._apply_complete_side_effects`).
다른 점은 생산 단계 할 일 검사(``QUEST_INCOMPLETE``)를 보지 않고, 공정 칸 · 파트 카드에 진행 기록이 하나도 없는 주문은
[제작 완료] 검사를 거치지 않고 넘긴다는 것이다. 공장이 기록을 하나라도 남겼는데 아직 다 끝나지 않은 주문(:func:`complete_ready`
가 False)은 공장이 하는 중이니 넘기지 않는다(``production_in_progress``, 2026-12-16). 이 규칙은 스위치
``FOMS_AUTO_ADVANCE_WAIT_FACTORY=1`` 일 때만 본다 — 처음 값은 꺼짐(2026-12-17 사장님: 공장이 카드를 쓰다 검수까지 안 눌러 그날 시공
12건이 생산에 남았다. 공장이 ERP 를 제대로 쓸 때까지는 날짜만 보고 넘긴다). 보류 중 · 도면 고치는 중 · AS · 초안 주문도
넘기지 않고 건너뛴 까닭만 돌려준다.

이벤트 ``source_screen`` · ``batch`` 에 배치 이름(``advance-YYYY-MM-DD``)과 ``auto_advance=true`` 를 싣는다 — 되돌릴 때 이 이름으로 찾는다.

**날짜 나눔 주문**(설계서 2026-12-17-split-date-production §6 · §13): 제품마다 시공일이 달라 생산 탭에서 날짜 묶음으로 나뉜 주문은
묶음마다 따로 본다. 그 날이 다가온(``day <= today + days_ahead``) 묶음 가운데 도면 고치는 중이 아니고 공장이 하는 중도 아닌 묶음에만
날짜 완료 표시(``source=auto``, ``batch``)를 쓰고, **남은 묶음이 모두 끝날 때만** 주문이 시공 대기로 넘어간다(지금 넘기는 길 그대로).
나눔 주문이 아니거나 스위치(``FOMS_PRODUCTION_DATE_SPLIT_ENABLED``)가 꺼져 있으면 옛 길 그대로다.
"""

from __future__ import annotations

import copy
import datetime
import logging
import os
from typing import Any, Optional

from sqlalchemy.orm.attributes import flag_modified

from foms.services.erp_display import _ensure_dict
from foms.services.orders.drawing_fix import blocked, blocked_entries, complete_blocked
from foms.services.orders.order_transition_service import transition_order
from foms.services.orders.revision import execute_order_mutation, lock_order_row
from foms.services.orders.stage_override import AS_OVERLAY_STATUSES
from foms.services.orders.state_axes import read_hold, read_main_stage
from foms.services.production.complete_order import _apply_complete_side_effects
from foms.services.production.order_write_helpers import (
    _hold_active,
    _is_rework_completion,
    _merge_event_payload,
    _request_hash,
    _scope_hash,
)
from foms.services.production.date_groups import (
    DATE_DONE_KEY,
    SOURCE_AUTO,
    DateGroup,
    date_groups,
    group_complete_state,
    order_date_groups,
    remaining_groups,
    split_groups,
    write_date_done,
)
from foms.services.production.part_marks_query import order_marks
from foms.services.production.part_progress import cards_used, complete_ready
from models import Order, OrderEvent

logger = logging.getLogger(__name__)

PRODUCTION_STAGE_CODES = ("PRODUCTION", "생산")
DATE_PATTERN = r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$"
ADVANCED = "advanced"
#: 날짜 나눔 주문 — 날짜 완료 표시만 쓰고 주문은 생산에 그대로(호출자가 커밋한다).
DATES_MARKED = "dates_marked"
#: 날짜 나눔 주문인데 아직 시공일이 다가온 묶음이 없어 건너뜀(음성 대조).
DATE_WAITING = "date_waiting"
POLICY_DATE_DONE_AUTO = "PRODUCTION_DATE_DONE_AUTO"
DATE_COMPLETED_EVENT = "PRODUCTION_DATE_COMPLETED"
AUTO_REASON = "시공일이 다가와 자동으로 시공 대기로 넘김(공장 ERP 미사용)"
#: 켜면(``1``) 공장이 하는 중인 주문 · 묶음을 넘기지 않는다. 처음 값 꺼짐(2026-12-17).
WAIT_FACTORY_ENV = "FOMS_AUTO_ADVANCE_WAIT_FACTORY"


def wait_for_factory() -> bool:
    """공장이 하는 중(``production_in_progress``)이면 넘기지 않을지 — :data:`WAIT_FACTORY_ENV` 가 ``1`` 일 때만."""
    return str(os.environ.get(WAIT_FACTORY_ENV) or "").strip() == "1"


def batch_name(today: datetime.date) -> str:
    """그날 배치 이름 — 이벤트 ``source_screen`` 에 실린다."""
    return f"advance-{today.isoformat()}"


def candidate_ids(db: Any, *, today: datetime.date, days_ahead: int) -> list[int]:
    """생산 단계 ERP 주문 중 시공일이 ``today + days_ahead`` 이하인 주문 id(지난 날짜 포함, id 순).

    날짜 나눔 주문(설계서 2026-12-17 §6-1)은 주문 칸 첫 날보다 이른 제품 날이 있을 수 있어, 생산 단계 ERP 주문을 한 번 더 읽어
    :func:`split_groups`(지방 상차일 주문은 한 덩어리)로 거른다(밤에 한 번이라 화면 성능과 무관). 스위치가 꺼졌으면 늘 빈 목록이라 옛 결과와 같다.
    """
    limit = (today + datetime.timedelta(days=days_ahead)).isoformat()
    base = (
        Order.deleted_at.is_(None),
        Order.status != "DELETED",
        Order.is_erp_order.is_(True),
        Order.erp_stage_code.in_(PRODUCTION_STAGE_CODES),
    )
    rows = (
        db.query(Order.id)
        .filter(*base, Order.erp_construction_date.op("~")(DATE_PATTERN), Order.erp_construction_date <= limit)
        .order_by(Order.id)
        .all()
    )
    ids = {int(r[0]) for r in rows}
    try:
        rows = db.query(Order.id, Order.structured_data, Order.is_regional, Order.shipping_scheduled_date)
        for oid, sd, regional, loading in rows.filter(*base).order_by(Order.id).all():
            if int(oid) in ids:
                continue
            groups = split_groups(_ensure_dict(sd), regional=regional, loading_date=loading)  # 지방 상차일 = 한 덩어리
            if groups and groups[0].day <= limit:
                ids.add(int(oid))
    except Exception:  # 날짜 나눔 후보 읽기가 깨져도 주문 칸 날짜로 고른 주문은 그대로 넘긴다
        logger.exception("[PRODUCTION] auto-advance split candidates failed limit=%s", limit)
        db.rollback()
    return sorted(ids)


def skip_reason(order: Any, marks: Any = (), *, per_group: bool = False) -> str | None:
    """넘기면 안 되는 주문이면 까닭, 넘겨도 되면 None. 잠근 행으로 다시 본다.

    ``marks`` 는 그 주문의 파트 카드 표시 줄(:func:`order_marks`). 공정 칸 · 카드를 하나도 안 쓴 주문은
    :func:`complete_ready` 가 True 라 그대로 넘어가고, 하나라도 썼는데 덜 끝났으면 ``production_in_progress`` 다
    (:func:`wait_for_factory` 가 켜져 있을 때만 — 꺼져 있으면 날짜만 보고 넘긴다).

    ``per_group=True`` 는 날짜 나눔 주문 — 주문 단위 까닭(없음 · 초안 · 단계 · AS · 보류 · 도면 통째 고치는 중)만 보고,
    도면별 막힘 · 공장이 하는 중은 묶음마다 :func:`advance_one` 이 따로 본다.
    """
    if order is None or order.status == "DELETED" or order.deleted_at is not None:
        return "gone"
    sd = _ensure_dict(order.structured_data)
    meta = sd.get("meta") if isinstance(sd.get("meta"), dict) else {}
    if order.status == "DRAFT" or meta.get("draft") is True:
        return "draft"
    if read_main_stage(order) != "PRODUCTION":
        return "stage_changed"
    if order.status in AS_OVERLAY_STATUSES or getattr(order, "as_axis_status", None):
        return "as"
    if order.status == "ON_HOLD" or read_hold(order) == "HELD" or _hold_active(sd)[0]:  # 일부 제품만 보류해도 건너뛴다
        return "on_hold"
    block = blocked(sd)  # [제작 완료]의 도면 고치는 중 판정과 같은 함수(jsonify 없이 — 밤 단계는 Flask 앱을 안 띄운다)
    if per_group:
        return "drawing_revising" if block.whole else None
    if block.whole or complete_blocked(sd, block=block):
        return "drawing_revising"
    if wait_for_factory() and not complete_ready(sd, marks):
        return "production_in_progress"
    return None


def advance_one(db: Any, order_id: int, user: Any, *, batch: str, limit: Optional[str] = None,
                notes: Optional[list[str]] = None) -> str:
    """한 주문을 생산 → 시공으로 넘긴다. 넘기면 ``"advanced"``, 아니면 건너뛴 까닭. 커밋은 호출자가 한다.

    ``limit``(``YYYY-MM-DD`` = 오늘 + 앞날 수)를 주면 날짜 나눔 주문을 묶음마다 본다(:func:`_advance_split`). 주문을 안 넘기고
    날짜 완료 표시만 쓴 때는 ``"dates_marked"`` 다(호출자가 커밋). ``notes`` 를 주면 묶음마다 ``advanced_date:<날>`` ·
    ``skip_date:<날>:<까닭>`` 을 덧붙인다(아침 보고용). 나눔 주문이 아니면 옛 길 그대로다.
    """
    order = lock_order_row(db, order_id)
    marks = order_marks(db, order.id) if order is not None else ()
    groups = order_date_groups(order) if order is not None and limit is not None else []
    if groups:
        return _advance_split(db, order, marks, groups, user, batch=batch, limit=limit, notes=notes)
    reason = skip_reason(order, marks)
    if reason is not None:
        return reason
    return _transition(db, order, user, batch=batch)


def _transition(db: Any, order: Any, user: Any, *, batch: str) -> str:
    """주문을 생산 → 시공 대기로 넘긴다(사람이 [제작 완료]를 누를 때와 같은 길)."""
    order_id = order.id
    sd = _ensure_dict(order.structured_data)
    body = {"batch": batch}
    result = transition_order(
        db, command_id="PRODUCTION_COMPLETE", order_id=order_id,
        actor_user_id=user.id, expected_from="PRODUCTION", target_value="CONSTRUCTION",
        scope_hash=_scope_hash("PRODUCTION_COMPLETE", order_id), request_hash=_request_hash(body),
        reason=AUTO_REASON, source_screen=batch,
    )
    _apply_complete_side_effects(db, order, user, user.id, False, False, _is_rework_completion(sd),
                                 result.event_id, audit=_no_audit)
    # 보강 함수가 화면 이름을 [제작 완료] 화면으로 덮어쓰므로 그 뒤에 자동 넘김 표식을 다시 싣는다(되돌릴 때 배치 이름으로 찾는다).
    _merge_event_payload(db, result.event_id, {"source_screen": batch, "batch": batch, "auto_advance": True,
                                               "change_method": "AUTO", "reason": AUTO_REASON})
    return ADVANCED


def group_in_progress(sd: Any, marks: Any, group: DateGroup) -> bool:
    """그 묶음을 공장이 하는 중인가 — 완료할 수 없는데(:func:`group_complete_state`) 그 묶음 장에 진행 기록이 있다.

    카드를 안 쓴 주문은 공정 칸이 주문에 하나뿐이라 지금 주문 규칙 그대로다(칸을 하나라도 켰는데 덜 끝났으면 하는 중, 설계서 §13-3).
    카드를 쓴 주문은 그 묶음 장에 상태가 미정이 아닌 줄이 하나라도 있을 때만 하는 중이다(손도 안 댄 묶음은 넘긴다).
    """
    marks = list(marks)
    state = group_complete_state(sd, marks, group)
    if state["ready"]:
        return False
    if not state["uses_cards"]:
        return True
    need = set(group.need_keys)
    return bool(cards_used(m for m in marks if str(getattr(m, "drawing_key", "") or "") in need))


def _advance_split(db: Any, order: Any, marks: Any, groups: list[DateGroup], user: Any, *, batch: str, limit: str,
                   notes: Optional[list[str]]) -> str:
    """날짜 나눔 주문 — 다가온 묶음마다 날짜 완료 표시, 남은 묶음이 없어지면 주문을 시공 대기로."""
    notes = notes if notes is not None else []
    reason = skip_reason(order, marks, per_group=True)
    if reason is not None:
        return reason
    sd = _ensure_dict(order.structured_data)
    block = blocked(sd)
    blocked_keys = {entry["key"] for entry in blocked_entries(sd, block=block)}
    to_mark: list[DateGroup] = []
    skipped: list[str] = []
    lines: list[tuple[str, str]] = []   # (날, 보고 줄) — 끝에 날 순으로 notes 에 붙인다
    for group in remaining_groups(sd, groups=groups):
        if group.day > limit:
            continue
        if blocked_keys & set(group.need_keys):
            why = "drawing_revising"
        elif wait_for_factory() and group_in_progress(sd, marks, group):
            why = "production_in_progress"
        else:
            to_mark.append(group)
            continue
        skipped.append(why)
        lines.append((group.day, f"skip_date:{group.day}:{why}"))
    if to_mark:
        _write_date_marks(db, order, to_mark, user, batch=batch)
        lines.extend((group.day, f"advanced_date:{group.day}") for group in to_mark)
        sd = _ensure_dict(order.structured_data)
    notes.extend(text for _day, text in sorted(lines))
    left = remaining_groups(sd)
    if not left and groups[-1].day <= limit and not complete_blocked(sd, block=block):
        # 날짜 표시가 다 살아 있어도 주문 통째로 다시 본다 — [수정 제작]으로 다시 연 카드 · 단계를 생산으로 되돌린 뒤 공장이
        # 다시 하는 중인 주문은 나눔 아닌 주문과 똑같이 넘기지 않는다(카드 · 칸을 하나도 안 쓴 주문은 True 라 그대로 넘긴다).
        if wait_for_factory() and not complete_ready(sd, marks):
            return "production_in_progress"
        return _transition(db, order, user, batch=batch)
    if to_mark:
        return DATES_MARKED
    return skipped[0] if skipped else DATE_WAITING


def _write_date_marks(db: Any, order: Any, to_mark: list[DateGroup], user: Any, *, batch: str) -> None:
    """묶음마다 날짜 완료 표시(``source=auto``, ``batch``)를 쓴다 — REV-00 콜백 안, 버전 +1 · 이벤트 한 줄씩."""
    order_id = int(order.id)
    days = [group.day for group in to_mark]

    def _mutate(sess: Any, locked: list[Order]) -> dict[int, list[str]]:
        target = locked[0]
        sd = copy.deepcopy(_ensure_dict(target.structured_data))
        fresh = {group.day: group for group in date_groups(sd)}
        at_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
        for day in days:
            if day in fresh:
                write_date_done(sd, fresh[day], user, source=SOURCE_AUTO, batch=batch, at_iso=at_iso)
                sess.add(OrderEvent(order_id=order_id, event_type=DATE_COMPLETED_EVENT, created_by_user_id=user.id,
                                    payload={"date": day, "uids": list(fresh[day].uids),
                                             "keys": list(fresh[day].need_keys), "batch": batch, "source_screen": batch, "auto_advance": True,
                                             "change_method": "AUTO", "domain": "PRODUCTION_DOMAIN"}))
        target.structured_data = sd
        flag_modified(target, "structured_data")
        return {order_id: [f"ORDER_DETAIL:{order_id}", "ORDERS_INDEX"]}

    execute_order_mutation(db, actor_user_id=user.id, policy_id=POLICY_DATE_DONE_AUTO, order_ids=[order_id],
                           scope_hash=_scope_hash(POLICY_DATE_DONE_AUTO, order_id),
                           request_hash=_request_hash({"batch": batch, "days": days}), mutation=_mutate)


def revert_date_marks(sd: dict[str, Any], batch: str) -> list[str]:
    """그 배치 이름으로 쓴 날짜 완료 표시를 ``sd``(부르는 쪽 deepcopy)에서 지운다 — 사람이 쓴 표시 · 다른 배치 표시는 그대로.

    Returns:
        지운 날들(날 순). 되돌리기 도구가 주문마다 이 함수를 deepcopy 사본에 부르고 재대입 → ``flag_modified`` 한다.
    """
    production = sd.get("production") if isinstance(sd.get("production"), dict) else None
    table = production.get(DATE_DONE_KEY) if production is not None else None
    if not isinstance(table, dict):
        return []
    mine = sorted(day for day, entry in table.items()
                  if isinstance(entry, dict) and entry.get("source") == SOURCE_AUTO and entry.get("batch") == batch)
    if mine:
        production[DATE_DONE_KEY] = {day: entry for day, entry in table.items() if day not in mine}
    return mine


def _no_audit(*_args: Any, **_kwargs: Any) -> None:
    """감사 한 줄은 API 층 몫이다 — 밤 단계는 이벤트 · 단계 이력만 남긴다."""
