"""[제작 완료]를 처리한다. 막을 까닭을 살피고, 시공 단계로 옮기고, 함께 바꿀 기록을 쓴다. 공장 완료 표지도 여기서 쓰고 지운다."""

from __future__ import annotations

import copy
import datetime
from typing import Any, Callable, Optional

from sqlalchemy.orm.attributes import flag_modified

from foms.areas.production_base.service import floor_alarm
from foms.areas.production_base.service.date_groups import (
    SOURCE_FINAL,
    DateGroup,
    order_date_groups,
    remaining_groups,
    write_date_done,
)
from foms.areas.production_base.service.factory_constants import (
    FACTORIES,
    account_production_factory,
)
from foms.areas.production_base.service.factory_marks import (
    clear_factory_marks,
    done_table,
)
from foms.areas.production_base.service.order_write_helpers import (
    close_current_production_run,
    enrich_production_completed_event,
    hold_active,
    hold_block_response,
    is_rework_completion,
    release_hold_in_sd,
    replay_from,
    request_hash,
    revising_block_response,
    scope_hash,
    stage_quest_block,
    steps_incomplete_block,
    transition_error_response,
)
from foms.areas.production_base.service.part_access import (
    LEAD_ONLY_STEPS_CODE,
    RELEASE_LEAD_ONLY_MESSAGE,
    can_revert_completed,
    is_part_admin,
)
from foms.areas.production_base.service.part_mark_gates import DRAWING_REVISING
from foms.areas.production_base.service.part_marks_query import order_marks
from foms.areas.production_base.service.start_run import append_stage_history
from foms.core.clock import now_utc_naive
from foms.core.order_doc import read_doc
from foms.services.erp_sync_columns import sync_erp_flat_columns
from foms.services.error_logging import log_handled_exception
from foms.services.orders.admin_override import (
    GATE_STEPS_INCOMPLETE,
    admin_override_error,
    log_admin_override_denied,
    record_admin_override_event,
    resolve_admin_override,
)
from foms.services.orders.drawing_factory import (
    FACTORY_DONE_KEY,
    current_factories,
    factory_done_entry,
    has_second_factory,
    present_factories,
)
from foms.services.orders.gate_helpers import (
    idempotency_receipt_exists as _idempotency_receipt_exists,
)
from foms.services.orders.gate_helpers import punch_or_return as _punch_or_return
from foms.services.orders.hold_axis_release import reproject_legacy_status
from foms.services.orders.order_transition_service import (
    TransitionError,
    transition_order,
)
from foms.core.order_doc import RevisionError, lock_order_row
from foms.services.orders.state_axes import read_main_stage
from models import Order

#: 감사 한 줄을 쓰는 함수 ``(order, action, user_id, *, note=None, extra=None)``. 주소 쪽에서 넘겨받는다.
AuditFn = Callable[..., None]
POLICY_PRODUCTION_COMPLETE = "STATE_PRODUCTION_COMPLETE"

#: 단계를 옮기지 않는 공장 완료 · 완료 취소의 영수증 정책 이름.
POLICY_FACTORY_DONE = "PRODUCTION_FACTORY_DONE"
FACTORY_COMPLETED_EVENT = "PRODUCTION_FACTORY_COMPLETED"
FACTORY_UNCOMPLETED_EVENT = "PRODUCTION_FACTORY_UNCOMPLETED"
COMPLETE_ROUTE = "erp_orders_production.api_production_complete"


def apply_complete_side_effects(db: Any, order: Order, user: Any, user_id: Any, release_hold: bool,
                                 hold_was_active: bool, is_rework: bool, event_id: Any, *, audit: AuditFn) -> None:
    """시공 단계로 옮긴 뒤 같은 트랜잭션에서 함께 바꿀 것 — 단계 기록, 수정 제작 · 보류 풀기, 이벤트 보강, 회차 닫기.

    두 공장이 나눠 만드는 주문과 날짜를 나눈 주문은 아직 안 남긴 완료 표지를 누른 사람 이름으로 같은 사본에 쓴다.
    """
    sd = copy.deepcopy(read_doc(order.structured_data))
    note = "제작 완료 (재제작)" if is_rework else "제작 완료 (시공/출고 대기)"
    append_stage_history(sd, "CONSTRUCTION", note, user)
    mark_remaining_factories(sd, user)
    mark_remaining_dates(sd, user, groups=order_date_groups(order, sd))
    if is_rework:
        production = sd.get("production")
        rework = production.get("rework") if isinstance(production, dict) else None
        if isinstance(rework, dict):
            rework["active"] = False  # 까닭 · 횟수 · 누른 사람은 남기고 active 만 끈다
            # 완료 취소가 이 값으로 '수정 제작을 끝낸 완료'였는지 알고, 그렇다면 수정 제작을 다시 켠다
            rework["completed_at"] = now_utc_naive().isoformat()
    hold_axis_released = False
    if hold_was_active and not hold_active(sd)[0]:  # 넘기기 전에 물어 이미 풀었다. 현장에 알리기만 한다
        floor_alarm.note(db, "hold_released", order.id, user)
    elif release_hold and hold_was_active:
        hold_axis_released = release_hold_in_sd(sd, db, order, user_id, "release_on_complete",
                                                 user.name if user else None)
        floor_alarm.note(db, "hold_released", order.id, user)  # 커밋 전에는 적기만 한다
    order.structured_data = sd
    flag_modified(order, "structured_data")
    if hold_axis_released:
        reproject_legacy_status(order)  # 보류를 풀었으니 상태 글을 다시 계산한다
    sync_erp_flat_columns(order, sd)
    enrich_production_completed_event(db, event_id, is_rework)
    close_current_production_run(db, order.id)
    audit(order, "PRODUCTION_COMPLETED", user_id,
                      extra={"is_rework": bool(is_rework), "new_stage": "CONSTRUCTION"})


def factory_keys(sd: Any, factory: int) -> list[str]:
    """그 공장의 지금 확정 도면 key(도면 번호 순)."""
    return [entry["key"] for entry, f in current_factories(sd) if f == factory]


def write_factory_done(sd: dict[str, Any], factory: int, user: Any, *, at_iso: Optional[str] = None) -> dict[str, Any]:
    """공장 완료 표지 하나를 ``sd``(부르는 쪽이 만든 사본)에 쓴다 — 그때의 도면 key · 때 · 누른 사람."""
    entry = {"keys": factory_keys(sd, factory), "at": at_iso or datetime.datetime.now(datetime.timezone.utc).isoformat(),
             "by_name": getattr(user, "name", None) or getattr(user, "username", None),
             "by_user_id": getattr(user, "id", None)}
    table = done_table(sd)
    table[str(factory)] = entry
    production = sd.get("production") if isinstance(sd.get("production"), dict) else {}
    production[FACTORY_DONE_KEY] = table
    sd["production"] = production
    return entry


def mark_remaining_factories(sd: dict[str, Any], user: Any) -> list[int]:
    """두 공장이 나눠 만드는 주문의 아직 없는 공장 완료 표지를 모두 쓰고 그 공장 번호를 돌려준다. 한 공장 주문은 빈 목록."""
    if not has_second_factory(sd):
        return []
    at_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
    wrote = [f for f in present_factories(sd) if factory_done_entry(sd, f) is None]
    for factory in wrote:
        write_factory_done(sd, factory, user, at_iso=at_iso)
    return wrote


def mark_remaining_dates(sd: dict[str, Any], user: Any, *, groups: Optional[list[DateGroup]] = None) -> list[str]:
    """날짜를 나눈 주문의 아직 없는 날짜 완료 표시를 모두 ``final`` 로 쓰고 그 날들을 돌려준다.

    날짜를 나눈 주문이 아니거나 기능이 꺼져 있으면 쓰지 않는다. ``groups`` 는 지방 상차일까지 살핀 묶음
    (:func:`~foms.areas.production_base.service.date_groups.order_date_groups`)이다.
    """
    left = remaining_groups(sd, groups=groups)
    at_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
    for group in left:
        write_date_done(sd, group, user, source=SOURCE_FINAL, at_iso=at_iso)
    return [group.day for group in left]


def uncomplete_factories(user: Any, sd: Any, requested: Any) -> Optional[tuple[int, ...]]:
    """완료를 취소할 때 표지를 지울 공장. 한 공장 주문은 None.

    관리자는 고른 공장(``factories``)을 지우고, 안 골랐거나 틀리면 둘 다 지운다. 그 밖의 사람은 자기 공장만 지운다.
    """
    if not has_second_factory(sd):
        return None
    if is_part_admin(user):
        picked = tuple(f for f in FACTORIES if isinstance(requested, list) and f in requested)
        return picked or FACTORIES
    return (account_production_factory(user) or FACTORIES[0],)


def reopen_after_uncomplete(user: Any, sd: dict[str, Any], requested: Any) -> list[int]:
    """완료를 취소하며 공장 표지를 지우고, 지운 공장 번호를 돌려준다. ``sd`` 는 부르는 쪽이 만든 사본이다.

    누른 사람의 공장 도면이 주문에 없으면 지울 것이 없어, 생산으로 돌아왔는데 모든 공장이 '완료'로 남는다.
    그때만 주문에 있는 공장을 모두 다시 연다.
    """
    picked = uncomplete_factories(user, sd, requested)
    if picked is None:
        return []
    removed = clear_factory_marks(sd, picked)
    present = present_factories(sd)
    if present and all(factory_done_entry(sd, f) is not None for f in present):
        removed += [f for f in clear_factory_marks(sd, present) if f not in removed]
    return removed


def complete_production(db: Any, order_id: int, user: Any, user_id: Any, body: dict[str, Any], idem_key: Optional[str],
                        *, audit: AuditFn, route: str = COMPLETE_ROUTE) -> Any:
    """제작 완료 — 생산에서 시공 단계로 옮기고 응답 튜플을 돌려준다.

    살피는 차례는 주문 있음(404) → 생산 단계 → 보류 → 도면 고치는 중 → 승인 → 검수까지 끝남(모두 409)이다.
    관리자는 사유를 적은 ``admin_override`` 로 뚫을 수 있다. 같은 요청 번호로 다시 오면 쓰지 않고 같은 답을 준다.
    """
    try:
        # 처음부터 행을 잠근다. 카드 쓰기도 같은 행을 잠그므로 낡은 표시로 판정하지 않는다
        order = lock_order_row(db, order_id)
        if not order or order.status == "DELETED" or order.deleted_at is not None:
            return {"success": False, "message": "주문을 찾을 수 없어요."}, 404
        release_hold = body.get("release_hold") is True
        err = admin_override_error(user, body)
        if err is not None:
            log_admin_override_denied(db, order_id=order_id, gate=err[0].get_json().get("code"), route=route, user=user)
            return err
        override = resolve_admin_override(user, body)
        punched: list = []
        sd = read_doc(order.structured_data)
        hold_was_active = hold_active(sd)[0]
        is_rework = is_rework_completion(sd)
        from_stage = read_main_stage(order)
        replay = _idempotency_receipt_exists(db, user_id, POLICY_PRODUCTION_COMPLETE, idem_key)
        if not replay:
            blocked = _complete_gates(db, order, sd, release_hold, override, punched,
                                      may_release=can_revert_completed(user))
            if blocked is not None:
                return blocked
        try:  # 같은 열쇠로 다시 온 요청은 앞 단계 검사에 막히지 않고 엔진 영수증에 닿는다
            result = transition_complete(db, order_id, user_id, replay_from("PRODUCTION_COMPLETE", from_stage, replay), body,
                                          idem_key, override)
        except (TransitionError, RevisionError) as exc:
            db.rollback()
            return transition_error_response(exc)
        if not result.replayed:
            apply_complete_side_effects(db, order, user, user_id, release_hold, hold_was_active, is_rework,
                                         result.event_id, audit=audit)
        if override is not None and punched:
            record_admin_override_event(db, order, override=override, gates=punched, route=route, axis="MAIN",
                                        from_value=from_stage, to_value="CONSTRUCTION")
        db.commit()
        floor_alarm.flush(db)  # 커밋 바로 뒤에 보낸다. 실패해도 완료를 되감지 않는다
        return {"success": True, "message": "제작이 완료됐어요. (시공 대기로 바뀜)", "new_status": "CONSTRUCTION"}
    except Exception:  # noqa: BLE001 — 뜻밖의 오류도 되감고 정해진 답을 주려고 모두 잡는다(단계 이동 오류는 위에서 따로 받는다)
        log_handled_exception("제작 완료")
        db.rollback()
        return {"success": False, "message": "처리하지 못했어요. 잠시 뒤 다시 눌러 주세요."}, 500


def _complete_gates(db: Any, order: Order, sd: dict[str, Any], release_hold: bool, override: Any, punched: list, *,
                    may_release: bool) -> Any:
    """제작 완료를 막을 까닭을 차례로 살핀다. 막히면 응답 튜플, 지나면 None. 관리자가 뚫은 것은 ``punched`` 에 담는다.

    도면 고치는 중이면 ``release_hold`` 가 있어도 보류를 풀지 않는다. ``may_release`` 는 보류를 풀 수 있는 사람(반장 · 관리자)인지다.
    아닌 사람이 보류 중인 주문에 ``release_hold`` 를 보내면 [보류 해제]와 같은 403 ``LEAD_REQUIRED`` 로 막는다.
    """
    if order.erp_stage_code not in ("생산", "PRODUCTION"):
        if override is None:
            return {"success": False, "code": "INVALID_STAGE",
                            "message": "제작 중일 때만 제작을 완료할 수 있어요."}, 409
        punched.append("INVALID_STAGE")
    if release_hold and not may_release and hold_active(sd)[0]:
        return {"success": False, "code": LEAD_ONLY_STEPS_CODE, "message": RELEASE_LEAD_ONLY_MESSAGE}, 403
    blocked = _punch_or_return(hold_block_response(sd, release_hold), "HOLD_ACTIVE", override, punched)
    if blocked is not None:
        return blocked
    blocked = _punch_or_return(revising_block_response(sd), DRAWING_REVISING, override, punched)
    if blocked is not None:
        return blocked
    blocked = _punch_or_return(stage_quest_block(sd, "PRODUCTION", "생산"), "QUEST_INCOMPLETE", override, punched)
    if blocked is not None:
        return blocked
    marks = order_marks(db, order.id)  # 카드를 쓴 주문은 카드 표시로 판정한다
    return _punch_or_return(steps_incomplete_block(sd, marks), GATE_STEPS_INCOMPLETE, override, punched)


def transition_complete(db: Any, order_id: int, user_id: Any, from_stage: Any, body: dict[str, Any],
                         idem_key: Optional[str], override: Any) -> Any:
    """단계를 한 번 옮긴다 — 잠근 채 지금 단계를 다시 확인하고 버전 · 영수증 · 이벤트를 남긴다."""
    return transition_order(
        db, command_id="PRODUCTION_COMPLETE", order_id=order_id,
        actor_user_id=user_id, expected_from=from_stage, target_value="CONSTRUCTION",
        scope_hash=scope_hash("PRODUCTION_COMPLETE", order_id),
        request_hash=request_hash(body), idempotency_key=idem_key,
        emergency_override=bool(override),
        reason=(override.reason if override is not None else None),
    )
