"""주문 문서를 저장하고 커밋한 뒤에 하는 일. 여기서 실패해도 저장은 되돌리지 않는다."""

from __future__ import annotations

import time
from typing import Any

from foms.areas.order_save.schemas.put import PutCaller, PutForm, SaveNotes
from foms.areas.order_save.schemas.save import logger
from foms.areas.order_save.service.preserve import (
    should_auto_advance_to_measure,
    should_auto_regress_to_received,
)
from foms.areas.order_stage.service.status import apply_canonical_main_stage
from foms.areas.order_stage.service.status_common import idempotency_key_of
from foms.core.alimtalk import maybe_send_measure_alimtalk
from foms.core.cache import invalidate_dashboard_families_for_order_save, order_dashboard_cache_axes
from foms.core.jobs import enqueue_geocode_order_address
from foms.services.notifications.drawing_order_change import finalize_drawing_order_change_alert
from foms.services.notifications.installer_notices import added_names, notify_installer_assigned
from foms.services.notifications.production_change import finalize_production_change_alert
from foms.services.order_hold.gate import keeping_hold


def finish_save(
    db: Any, order: Any, order_id: int, form: PutForm, caller: PutCaller, notes: SaveNotes,
    outcome: Any, start_time: float,
) -> Any:
    """단계 옮김 · 캐시 · 알림 · 좌표를 차례로 하고, 화면에 돌려줄 판 번호를 준다."""
    auto_stage_error = _move_stage_for_measurement_date(db, order, order_id, form, caller)
    # 이 주문의 바뀐 값이 담길 수 있는 캐시만 비운다. 저장 전 자리가 없으면 넓게 비운다.
    invalidate_dashboard_families_for_order_save(notes.cache_axes_before, order_dashboard_cache_axes(order))
    finalize_drawing_order_change_alert(db, notes.drawing_notif, created_new=notes.drawing_notif_created)
    try:
        finalize_production_change_alert(db, notes.prod_notif, created_new=notes.prod_notif_created)
    except Exception as e:  # noqa: BLE001 — 알림이 실패해도 끝난 저장의 답은 그대로 준다
        logger.warning("[ERP_ORDER] production change finalize failed: %s", e, exc_info=True)
    commit_time = (time.perf_counter() - start_time) * 1000
    logger.info(f"save latency - main_commit: {commit_time:.1f}ms")

    if notes.address_changed:
        enqueue_geocode_order_address(order_id)
    # 시공자 칸에 새로 넣은 기사님에게 배정을 알린다.
    if notes.installer_names:
        notify_installer_assigned(db, order, added_names(*notes.installer_names), actor_user_id=caller.user_id)
    # 실측 예약 알림톡. 보낼지와 두 번 안 보내기는 부르는 함수가 맡고, 실패도 안에서 삼킨다.
    maybe_send_measure_alimtalk(order_id)

    total_time = (time.perf_counter() - start_time) * 1000
    logger.info(f"save latency - TOTAL: {total_time:.1f}ms")
    resources = outcome.body.get('resources') or [{}]
    # 단계가 저절로 옮겨졌으면 판 번호가 한 번 더 오른다. 마지막 번호를 주지 않으면 다음 저장이 409 로 막힌다.
    final_version = resources[0].get('resulting_version')
    if auto_stage_error is None and getattr(order, 'mutation_version', None) is not None:
        final_version = order.mutation_version
    return final_version


def _move_stage_for_measurement_date(db: Any, order: Any, order_id: int, form: PutForm, caller: PutCaller) -> Any:
    """실측일이 생겼으면 실측 단계로, 지워졌으면 접수 단계로 옮긴다. 못 옮기면 그 답을, 아니면 None 을 준다.

    저장과 다른 트랜잭션으로 옮겨야 단계 이벤트와 바깥 일이 다른 단계 옮김과 같은 길로 남는다.
    """
    if should_auto_advance_to_measure(order, form.requested_stage):
        auto_target = 'MEASURE'
        auto_body = {'auto': 'MEASUREMENT_DATE_SET', 'order_id': order_id}
    elif should_auto_regress_to_received(order, form.had_measurement_date):
        auto_target = 'RECEIVED'
        auto_body = {'auto': 'MEASUREMENT_DATE_CLEARED', 'order_id': order_id}
    else:
        return None
    with keeping_hold():  # 저장은 이미 끝나 물어볼 수 없다. 보류는 그대로 둔다
        auto_stage_error = apply_canonical_main_stage(
            db,
            order,
            auto_target,
            actor_user_id=caller.user_id,
            body=auto_body,
            idempotency_key=idempotency_key_of(caller.idempotency_key, auto_body),
        )
    if auto_stage_error is None:
        db.commit()
    else:
        logger.warning(
            "[ERP_ORDER] 실측일 자동 단계 이동 실패: order=%s to=%s status=%s",
            order_id, auto_target, auto_stage_error[1],
        )
    return auto_stage_error
