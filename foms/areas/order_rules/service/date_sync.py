"""주문이 저장될 때 일정 표를 맞추고 시공일이 바뀐 것을 적는다."""

from __future__ import annotations

from typing import Any

from sqlalchemy import event, inspect as sa_inspect
from sqlalchemy.orm import Session

from foms.areas.order_rules.service.construction_time_mirror import mirror_construction_time
from foms.areas.order_rules.service.date_specs import (
    CONSTRUCTION_EVENT_GUARD,
    CONSTRUCTION_EVENT_STATE,
    DASHCACHE_ALL,
    DASHCACHE_DATES_KEY,
    DASHCACHE_MEMBERSHIP_KEY,
    committed_is_draft,
    construction_dates_from_rows,
    dates_from_rows,
    order_membership_changed,
    schedule_date_signature,
    logger,
    sync_order_dates,
)
from foms.areas.order_rules.service.order_flags import is_erp_order_draft
from foms.core.auth import event_actor_and_source
from foms.services.common.dashboard_cache import (
    ALL_DASHBOARD_FAMILIES,
    dashboard_families_for_schedule_change,
    invalidate_all_dashboard_slice_caches,
    invalidate_dashboard_families,
)
from foms.services.notifications.measure_same_day import detect_same_day_additions, register_measure_same_day_listener
from foms.services.notifications.shipment_change import register_shipment_change_alert_listener
from foms.services.partners.notify_listeners import register_partner_construction_date_listener
from models import Order, OrderEvent


def _collect_dashcache_scope(
    session: Any,
    order: Any,
    *,
    is_new: bool,
    schedule_changed: bool,
    before_signature: tuple[tuple[str, str, str, Any], ...],
) -> None:
    """커밋한 뒤 비울 대시보드 캐시를 이 주문 몫만큼 ``session.info`` 에 모은다.

    바뀐 일정 **종류**를 읽는 대시보드만 모은다(``dashboard_families_for_schedule_change``). 새 주문이 생겼거나,
    주문이 보이는 탭이 바뀌었거나(:func:`order_membership_changed`), 모르는 일정 종류면 모두 비운다. 초안은 어느
    대시보드에도 없으므로 아무것도 모으지 않는다.

    :param session: 지금 flush 하는 세션.
    :param order: 주문.
    :param is_new: 이번에 처음 저장하는 주문인지.
    :param schedule_changed: 이번에 일정 줄을 다시 만들었는지.
    :param before_signature: 다시 만들기 전 일정 줄(:func:`schedule_date_signature`).
    """
    if is_new:
        if not is_erp_order_draft(order):
            session.info.setdefault(DASHCACHE_DATES_KEY, set()).add(DASHCACHE_ALL)
        return
    if order_membership_changed(order):
        session.info[DASHCACHE_MEMBERSHIP_KEY] = True
    if not schedule_changed:
        return
    if is_erp_order_draft(order) and committed_is_draft(order):
        return
    # 출처(source)만 바뀐 줄은 날짜가 같아 화면이 달라지지 않는다. (종류, 날짜, 품목 자리)로만 견준다.
    def _dated(signature):
        return {(kind, date, item_index) for kind, date, _source, item_index in signature}

    changed_rows = _dated(before_signature) ^ _dated(
        schedule_date_signature(getattr(order, "schedule_dates", []))
    )
    if not changed_rows:
        return
    kinds = {row[0] for row in changed_rows}
    item_level = any(row[2] is not None for row in changed_rows)
    families = dashboard_families_for_schedule_change(kinds, item_level=item_level)
    session.info.setdefault(DASHCACHE_DATES_KEY, set()).update(families)


def _join_construction_dates(dates: set[str]) -> str:
    """시공일 집합을 안정 정렬 콤마 문자열로 만든다.

    정렬을 고정해 **순서만 다른 저장이 허위 변경으로 보이지 않게** 한다.

    Args:
        dates: 정규화된 시공일 집합.

    Returns:
        이른 날부터 쉼표로 이은 문자열(빈 집합이면 빈 문자열).
    """
    return ",".join(sorted(dates))


def _pending_event_state(session: Any) -> dict[Any, dict[str, Any]]:
    """트랜잭션 동안 주문별 시공일 이벤트를 **1건으로 합치기** 위한 상태 맵.

    한 요청이 여러 번 flush 하면(레거시 컬럼 먼저 → JSONB 나중 같은 2단 쓰기) 중간 상태마다
    diff 가 잡혀 이벤트가 2건 이상 난다. 그래서 트랜잭션 최초 값(origin)을 기억해 두고 이후
    flush 는 같은 이벤트의 ``to`` 만 갱신한다. 커밋/롤백 시 비운다.

    Args:
        session: 현재 SQLAlchemy 세션.

    Returns:
        ``{order_id: {"origin": set[str], "event": OrderEvent}}`` (없으면 새로 만들어 반환).
    """
    state = session.info.get(CONSTRUCTION_EVENT_STATE)
    if not isinstance(state, dict):
        state = {}
        session.info[CONSTRUCTION_EVENT_STATE] = state
    return state


def pending_construction_date_changes(session: Any) -> dict[int, dict[str, str]]:
    """이번에 바뀌었지만 **아직 커밋하지 않은** 주문별 시공일을 읽기만 하게 내준다.

    :data:`CONSTRUCTION_EVENT_STATE` 의 값만 베껴 준다. 출고 벨 알림 같은 쪽이 안쪽 상태나 아직 저장 중인
    ``OrderEvent`` 를 직접 만지지 않게 하려는 것이다. ``__all__`` 에는 넣지 않는다.

    :param session: 지금 세션.
    :return: ``{주문 번호: {"from": "...", "to": "..."}}``. 바뀐 것이 없으면 빈 dict.
    """
    changes: dict[int, dict[str, str]] = {}
    for order_id, entry in (session.info.get(CONSTRUCTION_EVENT_STATE) or {}).items():
        payload = getattr(entry.get("event"), "payload", None)
        if not isinstance(payload, dict):
            continue
        changes[int(order_id)] = {
            "from": str(payload.get("from") or ""),
            "to": str(payload.get("to") or ""),
        }
    return changes


def _discard_pending_event(session: Any, event: Any) -> None:
    """트랜잭션 중 값이 원래대로 되돌아왔을 때 이미 만든 이벤트를 취소한다.

    Args:
        session: 현재 SQLAlchemy 세션.
        event: 취소할 ``OrderEvent``(아직 flush 전이면 expunge, 이미 INSERT 됐으면 delete).

    Returns:
        None.
    """

    if sa_inspect(event).persistent:
        session.delete(event)
    else:
        session.expunge(event)


def _emit_construction_date_event(
    session: Any, order: Any, before: set[str], after: set[str]
) -> None:
    """시공일 집합이 달라졌으면 ``CONSTRUCTION_DATE_CHANGED`` 를 같은 flush 에 반영한다.

    같은 트랜잭션에서 이미 이벤트를 만들었다면 새로 추가하지 않고 그 이벤트의 ``to`` 만
    갱신한다(경로당 정확히 1건). 값이 트랜잭션 최초값으로 되돌아오면 이벤트를 취소한다.

    Args:
        session: 현재 flush 중인 SQLAlchemy 세션.
        order: 대상 주문(영속 상태, ``id`` 필요).
        before: 재빌드 이전 시공일 집합(정규화됨).
        after: 재빌드 이후 시공일 집합(정규화됨).

    Returns:
        None.
    """
    if before == after:
        return
    state = _pending_event_state(session)
    entry = state.get(order.id)
    actor_id, source = event_actor_and_source()
    if entry is None:
        event = OrderEvent(
            order_id=order.id,
            event_type="CONSTRUCTION_DATE_CHANGED",
            payload={
                "from": _join_construction_dates(before),
                "to": _join_construction_dates(after),
                "source": source,
            },
            created_by_user_id=actor_id,
        )
        session.add(event)
        state[order.id] = {"origin": set(before), "event": event}
        return

    origin, event = entry["origin"], entry["event"]
    if origin == after:
        _discard_pending_event(session, event)
        state.pop(order.id, None)
        return
    event.payload = {
        "from": _join_construction_dates(origin),
        "to": _join_construction_dates(after),
        "source": source,
    }


def _sync_order_and_emit_event(session: Any, order: Any, *, allow_event: bool) -> bool:
    """주문 1건의 일정 row 를 재빌드하고 필요 시 시공일 변경 이벤트를 남긴다.

    Args:
        session: 현재 flush 중인 SQLAlchemy 세션.
        order: 대상 주문.
        allow_event: 이벤트 emit 허용 여부(신규 생성·훅 재진입이면 False).

    Returns:
        일정 row 가 실제로 재빌드됐으면 True.
    """
    before = (
        construction_dates_from_rows(getattr(order, "schedule_dates", []))
        if allow_event
        else set()
    )
    changed = bool(sync_order_dates(order, session))
    if changed and allow_event:
        after = construction_dates_from_rows(getattr(order, "schedule_dates", []))
        _emit_construction_date_event(session, order, before, after)
    return changed


def _detect_measure_same_day(
    session: Any, order: Any, before: set[str], was_draft: bool
) -> None:
    """sync 뒤 실측일 집합을 구해 당일 실측 긴급 알림 판정기에 넘긴다(DB I/O 없음).

    Args:
        session: 현재 flush 중인 세션.
        order: 대상 주문.
        before: sync 전 실측일 집합(신규 주문이면 빈 집합).
        was_draft: 이번 flush 직전 드래프트였는지.

    Returns:
        None. 판정 상태는 ``session.info`` 에 쌓인다(발송은 커밋 뒤).
    """

    after = dates_from_rows(getattr(order, "schedule_dates", []), "measurement")
    detect_same_day_additions(
        session,
        order,
        before_dates=before,
        after_dates=after,
        was_draft=was_draft,
        is_draft=is_erp_order_draft(order),
    )


def _run_date_sync_flush(session: Any, order_cls: Any) -> None:
    """저장하는 주문의 일정 줄을 다시 만들고 시공일이 바뀐 이벤트를 남긴다.

    비울 대시보드 캐시는 ``session.info`` 에 모은다(:func:`_collect_dashcache_scope`).

    :param session: 지금 flush 하는 세션.
    :param order_cls: ``Order`` 모델. 서로 부르며 꼬이지 않게 밖에서 받는다.
    """
    changed_orders = [
        obj for obj in session.new.union(session.dirty) if isinstance(obj, order_cls)
    ]
    # 이 안에서 flush 가 또 돌아도 같은 변경을 두 번 기록하지 않게 한다.
    reentrant = bool(session.info.get(CONSTRUCTION_EVENT_GUARD))
    session.info[CONSTRUCTION_EVENT_GUARD] = True
    try:
        for order in changed_orders:
            # 시공시간 두 칸(주문 화면 일정 · 출고 화면)을 서로 맞춘다 — 어느 화면에서 바꿔도 같이 보인다.
            mirror_construction_time(order, session)
            is_new = order in session.new or getattr(order, "id", None) is None
            # 생성(신규·미영속)은 "이전 값"이 없으므로 시공일 이벤트 대상이 아니다.
            allow_event = not reentrant and not is_new
            # 당일 실측 긴급 알림은 신규 주문도 본다(이전 = 빈 집합). 재진입 flush 만 제외.
            allow_measure = not reentrant
            measure_before: set[str] = (
                dates_from_rows(getattr(order, "schedule_dates", []), "measurement")
                if allow_measure and not is_new
                else set()
            )
            was_draft = committed_is_draft(order) if allow_measure and not is_new else False
            before_signature = (
                () if is_new else schedule_date_signature(getattr(order, "schedule_dates", []))
            )
            order_schedule_changed = _sync_order_and_emit_event(
                session, order, allow_event=allow_event
            )
            if allow_measure:
                _detect_measure_same_day(session, order, measure_before, was_draft)
            _collect_dashcache_scope(
                session,
                order,
                is_new=is_new,
                schedule_changed=order_schedule_changed,
                before_signature=before_signature,
            )
    finally:
        session.info[CONSTRUCTION_EVENT_GUARD] = reentrant


def _sync_dates_before_flush(session: Any, flush_context: Any, instances: Any) -> None:
    _run_date_sync_flush(session, Order)


def _forget_construction_events(session: Any, previous_transaction: Any) -> None:
    """롤백된 트랜잭션의 이벤트 참조를 버린다. 다음 트랜잭션으로 새어가면 안 된다."""
    session.info.pop(CONSTRUCTION_EVENT_STATE, None)


def _clear_dashboards_after_commit(session: Any) -> None:
    """모아 둔 만큼 대시보드 캐시를 비운다.

    날짜 하나가 여러 현황판의 숫자를 바꾸므로 일정 종류마다 비울 곳이 정해져 있다. 단계 이동 · 삭제 · 초안
    등록이 섞이면 어느 탭이 바뀔지 모르므로 모두 비운다.
    """
    session.info.pop(CONSTRUCTION_EVENT_STATE, None)
    scope = session.info.pop(DASHCACHE_DATES_KEY, None)
    membership_changed = session.info.pop(DASHCACHE_MEMBERSHIP_KEY, None)
    if not scope:
        return
    try:
        families = tuple(f for f in ALL_DASHBOARD_FAMILIES if f in scope)
        if DASHCACHE_ALL in scope or membership_changed or families == ALL_DASHBOARD_FAMILIES:
            invalidate_all_dashboard_slice_caches()
        else:
            invalidate_dashboard_families(*families)
    except Exception as exc:  # noqa: BLE001 — 이미 커밋한 저장을 캐시 때문에 실패로 만들지 않는다
        logger.warning("[DashCache] after_commit invalidate failed (non-fatal): %s", exc, exc_info=True)


def register_date_sync_listener() -> None:
    """일정 표를 맞추는 리스너와, 시공일 · 실측일이 바뀐 것을 받아 알리는 리스너를 함께 건다.

    모든 저장이 지나는 자리가 여기뿐이라 시공일 변경 이벤트(``CONSTRUCTION_DATE_CHANGED``)도 여기서만
    남긴다. 알리는 쪽을 다른 데서 걸면 이벤트는 나는데 알림만 안 갈 수 있다. 두 번 불러도 한 번만 걸린다.
    """
    for name, listener in (
        ("before_flush", _sync_dates_before_flush),
        ("after_soft_rollback", _forget_construction_events),
        ("after_commit", _clear_dashboards_after_commit),
    ):
        if not event.contains(Session, name, listener):
            event.listens_for(Session, name)(listener)

    register_shipment_change_alert_listener()
    register_measure_same_day_listener()
    register_partner_construction_date_listener(pending_construction_date_changes)
