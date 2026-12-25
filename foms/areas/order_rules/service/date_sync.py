"""주문이 저장될 때 일정 표를 맞추고 시공일이 바뀐 것을 적는다."""

from __future__ import annotations

import logging
from typing import Any

from sqlalchemy import event, inspect as sa_inspect
from sqlalchemy.orm import Session

from foms.areas.order_rules.service.construction_time_mirror import mirror_construction_time
from foms.areas.order_rules.service.date_specs import (
    _CONSTRUCTION_EVENT_GUARD,
    _CONSTRUCTION_EVENT_STATE,
    _DASHCACHE_ALL,
    _DASHCACHE_DATES_KEY,
    _DASHCACHE_MEMBERSHIP_KEY,
    _committed_is_draft,
    _construction_dates_from_rows,
    _dates_from_rows,
    _order_membership_changed,
    _schedule_date_signature,
    logger,
    sync_order_dates,
)
from foms.areas.order_rules.service.order_flags import is_erp_order_draft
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
    """커밋 뒤 비울 대시보드 범위를 이 주문 몫만큼 ``session.info`` 에 모은다(P1-2).

    예전에는 일정 행이 하나라도 바뀌거나 새 주문이 생기면 7 family 를 전부 비웠다. 지금은
    바뀐 일정 **종류**가 읽히는 family 만 모은다(``dashboard_families_for_schedule_change``).
    전부 비우는 경우는 그대로 둔다 — 새 비초안 주문(모든 탭에 새로 나타날 수 있다), 같은
    트랜잭션의 소속 축 변화(:func:`_order_membership_changed`), 모르는 일정 종류.
    초안은 어느 대시보드에도 없으므로(모든 family 기준 쿼리가 ``active_filter`` 로 뺀다)
    새 초안·초안끼리의 날짜 변경은 아무것도 모으지 않는다.

    Args:
        session: 현재 flush 중인 세션.
        order: 대상 주문.
        is_new: 이번 flush 에서 처음 영속되는 주문인가.
        schedule_changed: 이번 flush 에서 일정 행이 재빌드됐는가.
        before_signature: 재빌드 전 일정 행 서명(:func:`_schedule_date_signature`).
    """
    if is_new:
        if not is_erp_order_draft(order):
            session.info.setdefault(_DASHCACHE_DATES_KEY, set()).add(_DASHCACHE_ALL)
        return
    if _order_membership_changed(order):
        session.info[_DASHCACHE_MEMBERSHIP_KEY] = True
    if not schedule_changed:
        return
    if is_erp_order_draft(order) and _committed_is_draft(order):
        return
    # 출처(source)만 바뀐 행(평면 컬럼 동기화로 legacy_column ↔ beta_schedule)은 날짜가 같아
    # 어느 캐시 DTO 도 바꾸지 않는다 — (종류, 날짜, 품목 위치)로만 비교한다.
    def _dated(signature):
        return {(kind, date, item_index) for kind, date, _source, item_index in signature}

    changed_rows = _dated(before_signature) ^ _dated(
        _schedule_date_signature(getattr(order, "schedule_dates", []))
    )
    if not changed_rows:
        return
    kinds = {row[0] for row in changed_rows}
    item_level = any(row[2] is not None for row in changed_rows)
    families = dashboard_families_for_schedule_change(kinds, item_level=item_level)
    session.info.setdefault(_DASHCACHE_DATES_KEY, set()).update(families)


def _join_construction_dates(dates: set[str]) -> str:
    """시공일 집합을 안정 정렬 콤마 문자열로 만든다.

    정렬을 고정해 **순서만 다른 저장이 허위 변경으로 보이지 않게** 한다.

    Args:
        dates: 정규화된 시공일 집합.

    Returns:
        ``"2026-07-20,2026-07-28"`` 형태 문자열(빈 집합이면 빈 문자열).
    """
    return ",".join(sorted(dates))


def _resolve_event_actor_and_source(
    log_prefix: str = "[DateSync]", log: logging.Logger | None = None
) -> tuple[int | None, str]:
    """이벤트 기록자(actor)와 쓰기 경로 힌트를 구한다.

    요청 컨텍스트가 있으면 세션 사용자 id 와 Flask endpoint 를, 없으면(부팅 백필·스크립트·
    워커) ``(None, "system")`` 을 돌려준다. 요청 밖 flush 에서 절대 예외를 던지지 않는다.

    Args:
        log_prefix: 요청 밖 실패를 기록할 때 붙일 머리말(결제 맞추기는 ``[PaymentSync]``).
        log: 기록할 로거(없으면 이 모듈 로거).

    Returns:
        ``(actor_user_id, source)`` — actor 는 미확인 시 ``None``.
    """
    try:
        from flask import has_request_context, request
        from flask import session as flask_session

        if not has_request_context():
            return None, "system"
        raw_user_id = flask_session.get("user_id")
        actor = int(raw_user_id) if str(raw_user_id or "").strip().isdigit() else None
        source = str(request.endpoint or request.path or "request")[:80]
        return actor, source
    except (RuntimeError, ImportError, ValueError, TypeError) as exc:
        (log or logger).debug("%s actor resolve skipped outside request: %s", log_prefix, exc)
        return None, "system"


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
    state = session.info.get(_CONSTRUCTION_EVENT_STATE)
    if not isinstance(state, dict):
        state = {}
        session.info[_CONSTRUCTION_EVENT_STATE] = state
    return state


def pending_construction_date_changes(session: Any) -> dict[int, dict[str, str]]:
    """이번 트랜잭션에서 **아직 커밋되지 않은** 주문별 시공일 변경을 읽기 전용으로 노출한다.

    :data:`_CONSTRUCTION_EVENT_STATE` 의 뷰다. 소비자(출고 벨 알림 등)가 내부 상태 구조나
    아직 flush 중일 수 있는 ``OrderEvent`` 객체에 직접 손대지 않게 하려고 값만 복사해 준다.
    ``__all__`` 에는 넣지 않는다 — 공개 계약은 네임스페이스 표면 테스트가 3개로 고정한다.

    Args:
        session: 현재 세션.

    Returns:
        ``{order_id: {"from": "...", "to": "..."}}``. 변경이 없으면 빈 dict.
    """
    changes: dict[int, dict[str, str]] = {}
    for order_id, entry in (session.info.get(_CONSTRUCTION_EVENT_STATE) or {}).items():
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
    actor_id, source = _resolve_event_actor_and_source()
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
        _construction_dates_from_rows(getattr(order, "schedule_dates", []))
        if allow_event
        else set()
    )
    changed = bool(sync_order_dates(order, session))
    if changed and allow_event:
        after = _construction_dates_from_rows(getattr(order, "schedule_dates", []))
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

    after = _dates_from_rows(getattr(order, "schedule_dates", []), "measurement")
    detect_same_day_additions(
        session,
        order,
        before_dates=before,
        after_dates=after,
        was_draft=was_draft,
        is_draft=is_erp_order_draft(order),
    )


def _run_date_sync_flush(session: Any, order_cls: Any) -> None:
    """flush 대상 주문의 일정 row 재빌드 + 시공일 이벤트 emit 을 수행한다.

    Args:
        session: 현재 flush 중인 SQLAlchemy 세션.
        order_cls: ``Order`` 모델 클래스(모듈 최상위 import 순환 회피용 주입).

    Returns:
        None. 커밋 뒤 비울 대시보드 범위를 ``session.info`` 에 모은다(:func:`_collect_dashcache_scope`).
    """
    changed_orders = [
        obj for obj in session.new.union(session.dirty) if isinstance(obj, order_cls)
    ]
    # 재진입 가드: 이 훅 안에서 다시 flush 가 돌더라도 같은 변경을 두 번 기록하지 않는다.
    reentrant = bool(session.info.get(_CONSTRUCTION_EVENT_GUARD))
    session.info[_CONSTRUCTION_EVENT_GUARD] = True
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
                _dates_from_rows(getattr(order, "schedule_dates", []), "measurement")
                if allow_measure and not is_new
                else set()
            )
            was_draft = _committed_is_draft(order) if allow_measure and not is_new else False
            before_signature = (
                () if is_new else _schedule_date_signature(getattr(order, "schedule_dates", []))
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
        session.info[_CONSTRUCTION_EVENT_GUARD] = reentrant


def register_date_sync_listener() -> None:
    """Register the SQLAlchemy ``before_flush`` listener used for date sync.

    이 훅은 **모든 쓰기가 통과하는 유일 지점**이라, 시공일 변경 이벤트
    (``CONSTRUCTION_DATE_CHANGED``)의 SSOT 도 여기다. 라우트/서비스별 emit 은 두지 않는다
    (경로가 늘어날 때마다 구멍이 생기고 중복 기록이 난다).

    같은 이유로 그 이벤트의 소비자인 **출고 벨 알림 리스너도 여기서 함께 등록**한다
    (:func:`foms.services.notifications.shipment_change.register_shipment_change_alert_listener`).
    등록 지점이 갈리면 "이벤트는 나는데 알림만 안 오는" 반쪽 배선이 생긴다.
    """

    @event.listens_for(Session, "before_flush")
    def before_flush(session, flush_context, instances):
        _run_date_sync_flush(session, Order)

    @event.listens_for(Session, "after_soft_rollback")
    def _reset_construction_event_state(session, previous_transaction):
        # 롤백된 트랜잭션의 이벤트 참조는 무효다 — 다음 트랜잭션으로 새어가면 안 된다.
        session.info.pop(_CONSTRUCTION_EVENT_STATE, None)

    @event.listens_for(Session, "after_commit")
    def _dashcache_after_commit_schedule_sync(session):
        session.info.pop(_CONSTRUCTION_EVENT_STATE, None)
        scope = session.info.pop(_DASHCACHE_DATES_KEY, None)
        membership_changed = session.info.pop(_DASHCACHE_MEMBERSHIP_KEY, None)
        if not scope:
            return
        try:
            # 날짜는 실측/출고만의 축이 아니다(2026-08-10 조사): 시공일은 시공 D-3·생산 D-2
            # 숫자판, 실측일은 orders·생산 D-4 숫자판도 흔든다 — 종류별 범위가 그걸 담는다
            # (dashboard_cache._SCHEDULE_KIND_FAMILIES). 도면 큐(접수순 id)·이력(검색·접수일)
            # 캐시는 일정 날짜를 담지 않는다. 단계 이동·삭제·초안 승격 같은 소속 변화가 같은
            # 트랜잭션에 섞이면 어느 탭이 바뀔지 모르므로 예전처럼 전부 비운다.
            families = tuple(f for f in ALL_DASHBOARD_FAMILIES if f in scope)
            if _DASHCACHE_ALL in scope or membership_changed or families == ALL_DASHBOARD_FAMILIES:
                invalidate_all_dashboard_slice_caches()
            else:
                invalidate_dashboard_families(*families)
        except Exception as exc:
            logger.warning(
                "[DashCache] after_commit invalidate failed (non-fatal): %s",
                exc,
                exc_info=True,
            )

    # 소비자 배선: 시공일 변경 이벤트를 벨/푸시로 내보내는 before_commit·after_commit 리스너.
    # (자체 중복 등록 가드가 있어 이 함수가 여러 번 불려도 알림이 2배로 나지 않는다.)

    register_shipment_change_alert_listener()

    # 소비자 배선: 실측일에 오늘(KST)이 새로 들어온 주문을 커밋 뒤 영업에게 알린다.
    # 판정 입력은 위 before_flush 가 모은다(자체 중복 등록 가드가 있다).

    register_measure_same_day_listener()

    # 소비자 배선: 협력사 주문의 시공일이 정해지거나 바뀌면 그 협력사 직원에게 웹 푸시(PARTNER-FOMS 6-2).
    register_partner_construction_date_listener(pending_construction_date_changes)
