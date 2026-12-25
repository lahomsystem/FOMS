"""저장한 뒤 바뀐 내역을 적고 다른 팀에 알린다."""

import datetime
import json
import uuid
from typing import Any, Optional, Tuple

from sqlalchemy.orm import Session, object_session

from foms.areas.order_save.queries.save_events import _actor_name
from foms.areas.order_save.schemas.save import (
    ERP_DRAFT_EVENT_VIA,
    ORDER_CREATED_EVENT,
    ORDER_DRAFT_CREATED_EVENT,
    _CUSTOMER_PLACEHOLDERS,
    _PRODUCT_PLACEHOLDERS,
    logger,
)
from foms.areas.order_save.service.draft_cookie import forget_draft, known_draft_ids
from foms.core.auth import event_actor_and_source
from foms.services.audit_message_display import summarize_changes
from foms.services.erp_order_flags import is_erp_draft_structured_data, is_erp_order_draft
from foms.services.erp_sync_columns import is_placeholder_phone, sync_identity_phone_column
from foms.services.notifications.date_change import date_change_fields
from foms.services.notifications.drawing_order_change import apply_drawing_order_change_alert
from foms.services.notifications.production_change import apply_production_change_alert
from foms.services.orders.erp_automation import apply_auto_tasks
from foms.services.orders.open_order_lookup import created_event_payload
from foms.services.orders.status_constants import STATUS
from foms.services.orders.structured_diff import DiffResult, MAX_CHANGES
from foms.services.shipment_change_alerts import _dates_to_md
from models import Order, OrderEvent

#: 화면용 변경 목록이 쓸 수 있는 직렬화 예산(자). ``SECURITY_DETAIL_LIMIT``(4,000)에서
#: 맥락 키(mode·customer_name·order_type·change_set·카운터)와 JSON 구두점 몫을 빼고 잡았다.
#: 이 예산을 넘기면 detail 전체가 표식으로 대체돼 맥락까지 사라진다.
_DETAIL_CHANGES_BUDGET = 3200


def _new_change_set_id() -> str:
    """저장 한 번을 묶는 번호를 만든다.

    감사 기록(``security_logs.detail['change_set']``)과 변경 내역(``order_field_changes.change_set_id``)에
    같은 번호를 적어 둘을 잇는다.
    """
    return str(uuid.uuid4())


def _save_note(base: str, diff: DiffResult) -> str:
    """저장 로그 문장의 꼬리말을 만든다.

    변경이 있으면 저장 종류 뒤에 요약을 붙인다 — ``전체 저장 · 실측일 8/12 → 8/14 외 3건``.
    변경이 없으면 기존 문장 그대로 둔다(없는 변경을 지어내지 않는다).

    :param base: 저장 종류(``전체 저장``·``인라인 수정``).
    :param diff: 변경 비교 결과.
    :return: ``describe_order_action(note=...)`` 에 넘길 문자열.
    """
    summary = summarize_changes(diff.changes, total=diff.total)
    return f"{base} · {summary}" if summary else base


def _diff_detail(diff: DiffResult, change_set_id: str, reason_required: bool = False) -> dict:
    """변경 비교 결과를 ``security_logs.detail`` 조각으로 만든다.

    화면에 보일 몫만 담는다. 바뀐 칸 수를 :data:`~foms.services.orders.structured_diff.MAX_CHANGES` 로 자르고,
    글자 수도 센다. 4,000자를 넘기면 기록 전체가 '넘쳤다'는 표식으로 바뀌어 손님 이름 같은 맥락까지 사라진다.
    담지 못한 것은 개수만 적는다. 바뀐 칸 전부와 품목 번호(``uid``)는 변경 내역(``order_field_changes``)에 있다.

    :param diff: 개수를 자르지 않고 견준 결과.
    :param change_set_id: 저장 한 번을 묶는 번호. 변경 내역과 이 기록을 잇는다.
    :param reason_required: 바꾼 까닭을 물어야 하는 저장인지. 참일 때만 칸을 넣고, 그 글자 수를 먼저 뺀다.
    :return: ``{'change_set','change_count','truncated','changes'[,'reason_required']}``.
    """
    shown: list[dict] = []
    budget = _DETAIL_CHANGES_BUDGET
    if reason_required:
        budget -= len('"reason_required": true, ')
    for change in diff.changes[:MAX_CHANGES]:
        display = {key: value for key, value in change.items() if key != 'uid'}
        cost = len(json.dumps(display, ensure_ascii=False, default=str))
        if budget - cost < 0:
            break
        budget -= cost
        shown.append(display)

    detail = {
        'change_set': change_set_id,
        'change_count': diff.total,
        'truncated': max(0, diff.total - len(shown)),
        'changes': shown,
    }
    if reason_required:
        # 사유가 실제로 붙었는지는 order_change_reasons 가 답한다. 여기 표식은 "물어야 했던
        # 저장"을 감사 화면에서 바로 구분하기 위한 것이다(미입력 저장 추적).
        detail['reason_required'] = True
    return detail


def _record_structured_events(
    db: Session,
    order: Order,
    old_sd: dict,
    structured_data: dict,
    actor_user_id: Any,
) -> None:
    """긴급/실측일/실측시간/오너팀 변경 이벤트 기록.

    시공일(``CONSTRUCTION_DATE_CHANGED``)은 제외 — ``order_date_sync`` before_flush 훅이
    SSOT 다. 여기서도 적으면 같은 변경이 2건으로 남는다.

    Args:
        db: 저장 중인 세션.
        order: 저장 중인 주문.
        old_sd: 저장 전 structured_data.
        structured_data: 저장되는 structured_data.
        actor_user_id: 로그인한 사람 번호(세션 값 그대로).
    """
    _record_urgent_change(db, order, old_sd, structured_data, actor_user_id)
    _record_measurement_changes(db, order, old_sd, structured_data, actor_user_id)
    _record_owner_team_change(db, order, old_sd, structured_data, actor_user_id)


def _record_urgent_change(db: Session, order: Order, old_sd: dict, structured_data: dict, actor_user_id: Any) -> None:
    """긴급 표시가 바뀌었으면 ``URGENT_CHANGED`` 를 남긴다. 실패해도 저장은 계속."""
    try:
        new_urgent = bool((structured_data.get('flags') or {}).get('urgent'))
        old_urgent = bool((old_sd.get('flags') or {}).get('urgent'))
        if new_urgent != old_urgent:
            db.add(OrderEvent(
                order_id=order.id,
                event_type='URGENT_CHANGED',
                payload={'from': old_urgent, 'to': new_urgent, 'reason': (structured_data.get('flags') or {}).get('urgent_reason')},
                created_by_user_id=actor_user_id
            ))
    except Exception as e:  # noqa: BLE001 — 이력 한 줄이 실패해도 주문 저장은 끝낸다
        logger.warning("URGENT_CHANGED event record failed: %s", e, exc_info=True)


def _record_measurement_changes(
    db: Session, order: Order, old_sd: dict, structured_data: dict, actor_user_id: Any,
) -> None:
    """실측일 · 실측시간이 바뀌었으면 각각 이벤트를 남긴다. 실패해도 저장은 계속."""
    try:
        new_meas = (structured_data.get('schedule') or {}).get('measurement') or {}
        old_meas = (old_sd.get('schedule') or {}).get('measurement') or {}
        # 알림톡 실측 안내는 날짜와 시간을 같이 싣는다 — 시간만 바뀌어도 타임라인에 남아야
        # 재발송 근거를 추적할 수 있다.
        for key, event_type in (
            ('date', 'MEASUREMENT_DATE_CHANGED'),
            ('time', 'MEASUREMENT_TIME_CHANGED'),
        ):
            if new_meas.get(key) != old_meas.get(key):
                db.add(OrderEvent(
                    order_id=order.id,
                    event_type=event_type,
                    payload={'from': old_meas.get(key), 'to': new_meas.get(key)},
                    created_by_user_id=actor_user_id
                ))
    except Exception as e:  # noqa: BLE001 — 이력 한 줄이 실패해도 주문 저장은 끝낸다
        logger.warning("MEASUREMENT_DATE/TIME_CHANGED event record failed: %s", e, exc_info=True)


def _record_owner_team_change(
    db: Session, order: Order, old_sd: dict, structured_data: dict, actor_user_id: Any,
) -> None:
    """담당 팀이 바뀌었으면 ``OWNER_TEAM_CHANGED`` 를 남긴다. 실패해도 저장은 계속."""
    try:
        new_team = (structured_data.get('assignments') or {}).get('owner_team')
        old_team = (old_sd.get('assignments') or {}).get('owner_team')
        if new_team != old_team:
            db.add(OrderEvent(
                order_id=order.id,
                event_type='OWNER_TEAM_CHANGED',
                payload={'from': old_team, 'to': new_team},
                created_by_user_id=actor_user_id
            ))
    except Exception as e:  # noqa: BLE001 — 이력 한 줄이 실패해도 주문 저장은 끝낸다
        logger.warning("OWNER_TEAM_CHANGED event record failed: %s", e, exc_info=True)


def _apply_structured_side_effects(db: Session, order_id: int, structured_data: dict) -> None:
    """auto-task 적용."""
    try:
        apply_auto_tasks(db, order_id, structured_data)
    except Exception as e:  # noqa: BLE001 — 자동 할 일이 실패해도 주문 저장은 끝낸다
        logger.warning("[ERP_ORDER] auto-task apply: %s", e, exc_info=True)


def _emit_drawing_order_change_if_needed(
    db: Session,
    order: Order,
    old_sd: dict,
    new_sd: dict,
    *,
    old_notes: Any,
    new_notes: Any,
    old_is_regional: Any,
    new_is_regional: Any,
    old_construction_type: Any,
    new_construction_type: Any,
    session_user_id: Any,
    session_username: Optional[str],
) -> Tuple[Any, bool]:
    """도면팀 ERP_ORDER_CHANGED 알림·history 반영. 실패해도 저장은 계속."""
    try:
        actor_id, actor_name = _actor_name(db, session_user_id, session_username)
        return apply_drawing_order_change_alert(
            db,
            order,
            old_sd,
            new_sd,
            actor_user_id=actor_id,
            actor_name=actor_name,
            old_notes=old_notes,
            new_notes=new_notes,
            old_is_regional=old_is_regional,
            new_is_regional=new_is_regional,
            old_construction_type=old_construction_type,
            new_construction_type=new_construction_type,
        )
    except Exception as e:  # noqa: BLE001 — 알림이 실패해도 주문 저장은 끝낸다
        logger.warning("[ERP_ORDER] drawing order-change alert failed: %s", e, exc_info=True)
        return None, False


def _emit_production_change_if_needed(
    db: Session,
    order: Order,
    old_sd: dict,
    new_sd: dict,
    *,
    session_user_id: Any,
    session_username: Optional[str],
) -> Tuple[Any, bool]:
    """시공일 변경 시 생산팀 알림 반영(생산 파이프라인 게이트는 서비스가 판정).

    실패해도 저장은 계속한다(로그만).
    """
    try:
        old_c = (old_sd or {}).get("schedule") or {}
        new_c = (new_sd or {}).get("schedule") or {}
        old_date = ((old_c.get("construction") or {}) if isinstance(old_c, dict) else {}).get("date")
        new_date = ((new_c.get("construction") or {}) if isinstance(new_c, dict) else {}).get("date")
        if old_date == new_date:
            return None, False

        actor_id, actor_name = _actor_name(db, session_user_id, session_username)
        return apply_production_change_alert(
            db,
            order,
            "construction_date",
            f"{_dates_to_md(old_date)} → {_dates_to_md(new_date)}",  # 이틀 시공도 날짜를 다 적는다
            actor_user_id=actor_id,
            actor_name=actor_name,
            **date_change_fields(old_date, new_date),  # 옮김 · 늘림 · 줄임을 가려 적는다
        )
    except Exception as e:  # noqa: BLE001 — 알림이 실패해도 주문 저장은 끝낸다
        logger.warning("[ERP_ORDER] production change alert failed: %s", e, exc_info=True)
        return None, False


def _event_actor_user_id() -> Optional[int]:
    """생성 이벤트의 actor(로그인한 사람 번호).

    요청 밖(백필 스크립트·워커)에서 호출돼도 예외를 던지지 않고 ``None`` 을 돌려준다 —
    감사 기록의 부재가 주문 저장을 죽여선 안 된다.

    Returns:
        세션 사용자 id(요청 밖이거나 미로그인이면 ``None``).
    """
    return event_actor_and_source()[0]


def _emit_draft_created_event(db: Session, order_id: int, created_via: str) -> None:
    """초안을 새로 만들었을 때 ``ORDER_DRAFT_CREATED`` 이벤트를 하나 남긴다.

    이미 있는 초안을 다시 저장할 때는 부르지 않는다. 언제 누가 이 초안을 열었는지만 남기면 된다.
    커밋은 부르는 쪽이 하므로, 초안 만들기가 되감기면 이벤트도 함께 사라진다.

    :param order_id: 방금 만든 초안의 번호.
    :param created_via: 어느 길로 만들었는지(``ADD_ORDER`` · ``ADD_ORDER_AUTOSAVE``).
    """
    db.add(OrderEvent(
        order_id=order_id,
        event_type=ORDER_DRAFT_CREATED_EVENT,
        payload={'via': ERP_DRAFT_EVENT_VIA, 'created_via': created_via},
        created_by_user_id=_event_actor_user_id(),
    ))


def _emit_order_created_event(order: Order) -> None:
    """초안이 진짜 주문이 되면 ``ORDER_CREATED`` 이벤트를 하나 남긴다.

    초안에서 시작한 주문은 ``create_order()`` 를 거치지 않으므로 누가 만들었는지를 여기서 남긴다.
    종류는 같고 ``via`` 칸으로 길을 가른다. 주문마다 하나만 있어야 하니, 이미 있으면 더하지 않는다.

    :param order: 진짜 주문이 된 주문. DB 세션에 붙어 있어야 한다.
    """
    db = object_session(order)
    if db is None or getattr(order, 'id', None) is None:
        logger.warning("ORDER_CREATED emit skipped: order not attached to a session")
        return
    with db.no_autoflush:
        already = (
            db.query(OrderEvent.id)
            .filter(
                OrderEvent.order_id == order.id,
                OrderEvent.event_type == ORDER_CREATED_EVENT,
            )
            .first()
        )
    if already is not None:
        return
    db.add(OrderEvent(
        order_id=order.id,
        event_type=ORDER_CREATED_EVENT,
        payload=created_event_payload(db, order, {'via': ERP_DRAFT_EVENT_VIA, 'status': order.status}),
        created_by_user_id=_event_actor_user_id(),
    ))


# 자리표시자 판정·전화 동기 규칙의 정본은 서비스 계층(flat 백필과 공유).
_is_placeholder_phone = is_placeholder_phone


def _sync_identity_flat_columns(order: Order, structured_data: dict) -> None:
    """고객 신원 flat 컬럼(``customer_name``·``phone``)을 structured_data 에 맞춘다.

    **왜 저장 경로마다 부르는가.** ``structured_data`` 가 정본이고 flat 컬럼은 SQL 이
    물을 수 있게 편 사본이다. 승격 시점에만 맞추면, 승격 뒤 고객이 전화를 바꿨을 때
    :func:`sync_erp_flat_columns` 는 ``erp_phone_digits`` 만 새 값으로 갱신하고 ``phone``
    컬럼은 옛 값 그대로 남는다. 표시 경로가
    :func:`~foms.services.erp_display.apply_erp_display_fields` 로 덮어 그려서 화면은 늘
    옳고 **SQL 만 틀린** 상태가 신호 없이 쌓인다. 네이버 수집 자동 매칭처럼 전화로 사람을
    찾는 곳은 이때 같은 고객의 주문을 놓친다. ``customer_name`` 도 같다 — 자동 매칭의
    이름 축은 이 컬럼을 **정확일치**로 본다.

    **주소·제품은 여기서 다루지 않는다.** 주소는 저장 경로가 이미
    :func:`~foms.services.order_geocode.reset_order_geocode_on_address_change` 로 동기하고,
    제품은 매칭 축이 아니다 — 축이 아닌 컬럼까지 끌어들이면 이 함수의 계약이 흐려진다.

    Args:
        order: 저장 중인 주문.
        structured_data: 저장되는 structured payload.

    Returns:
        None.
    """
    customer = ((structured_data.get('parties') or {}).get('customer') or {})
    cust_name = (customer.get('name') or '').strip()
    # draft 가 심어둔 플레이스홀더는 실제 값을 덮지 않는다.
    if cust_name and cust_name not in _CUSTOMER_PLACEHOLDERS:
        order.customer_name = cust_name
    sync_identity_phone_column(order, structured_data)


def _sync_promoted_flat_columns(order: Order, structured_data: dict) -> None:
    """승격 시 structured_data 의 실제 고객/제품 정보를 flat 컬럼에 반영한다.

    draft 가 심어둔 플레이스홀더(고객명·전화·주소·제품)는 덮어쓰지 않는다 — 실제 값이
    들어왔을 때만 승격한다.

    Args:
        order: 승격 중인 주문.
        structured_data: 승격에 쓰이는 structured payload.

    Returns:
        None.
    """
    site = (structured_data.get('site') or {})
    addr = (site.get('address_full') or site.get('address_main') or '').strip()
    items = structured_data.get('items') or []
    first_product = ''
    if items and isinstance(items, list) and len(items) > 0:
        first_product = (items[0].get('product_name') or '').strip()

    _sync_identity_flat_columns(order, structured_data)
    if addr and addr != '-':
        order.address = addr
    if first_product and first_product not in _PRODUCT_PLACEHOLDERS:
        order.product = first_product


def _finalize_draft_state(
    order: Order,
    structured_data: Optional[dict],
    now: datetime.datetime,
    old_structured_data: Optional[dict] = None,
) -> bool:
    """draft 메타 정리, 플레이스홀더 → 실제 데이터로 flat 컬럼 동기화, session 정리. draft_cleared 여부 반환.

    승격이 실제로 일어난 경우(``meta.draft`` truthy → falsy)에만 ``ORDER_CREATED`` 를
    남긴다. session 정리만으로 ``draft_cleared`` 가 True 가 되는 경로에서는 남기지 않는다.
    """
    draft_cleared = False
    promoted = False
    old_sd = old_structured_data if isinstance(old_structured_data, dict) else {}
    existing_draft = is_erp_order_draft(order) or is_erp_draft_structured_data(old_sd)
    if structured_data:
        try:
            meta = structured_data.get('meta') or {}
            if existing_draft or meta.get('draft') is True:
                meta['draft'] = False
                meta['finalized_at'] = now.isoformat()
                structured_data['meta'] = meta
                draft_cleared = True
                stage = (structured_data.get('workflow') or {}).get('stage') or (old_sd.get('workflow') or {}).get('stage')
                order.status = stage if stage in STATUS else 'RECEIVED'
                _sync_promoted_flat_columns(order, structured_data)
                promoted = True
        except Exception as e:  # noqa: BLE001 — 초안 표시를 못 지워도 주문 저장은 끝낸다
            logger.warning("draft meta clear failed: %s", e, exc_info=True)
    if promoted:
        _emit_order_created_event(order)
    try:
        if order.id in known_draft_ids():
            forget_draft(order.id)
            draft_cleared = True
    except Exception as e:  # noqa: BLE001 — 쿠키 정리가 실패해도 주문 저장은 끝낸다
        logger.warning("session erp_draft_order_id clear failed: %s", e, exc_info=True)
    return draft_cleared
