"""도면을 보내고 저장한 뒤에 할 일. 열린 화면을 바꾸고, 목록을 새로 읽게 하고, 폰으로 알리고, 답을 만든다."""

from __future__ import annotations

import logging
from typing import Any

from foms.areas.drawing_base.service.final_drawing_gate import final_drawing_progress
from foms.areas.drawing_base.service.gate_followups import invalidate_after_drawing_transfer
from foms.areas.drawing_handoff.queries.transfer import Target
from foms.areas.drawing_handoff.service.transfer_hotfix import _notify_remake_to_factory
from foms.areas.drawing_handoff.service.transfer_job import TransferJob
from foms.areas.drawing_handoff.service.transfer_marks import _transfer_target_info
from foms.areas.drawing_handoff.service.transfer_notice import TransferNotices
from foms.core.notify import invalidate_badge_cache_for_user_ids, resolve_notification_recipient_user_ids
from foms.services.common.dashboard_cache import (
    DASHBOARD_FAMILY_CONSTRUCTION,
    DASHBOARD_FAMILY_DRAWING,
    DASHBOARD_FAMILY_ORDERS,
    DASHBOARD_FAMILY_PRODUCTION,
    invalidate_dashboard_families,
)
from foms.services.error_logging import log_handled_exception
from foms.services.files.list_thumb_schedule import schedule_list_thumbs
from foms.services.files.part_thumb_schedule import part_thumb_worker_enabled, schedule_part_thumbs
from foms.services.notifications.production_change import finalize_production_change_alert
from foms.services.notifications.push_sender import enqueue_push_for_notification
from foms.services.notifications.realtime_notifications import (
    emit_erp_notification_to_users,
    emit_production_drawing_changed,
)
from foms.services.orders import regional_auto_share as regional_share_svc
from foms.services.partners.notify import notify_partner_drawing_ready
from foms.services.production.part_board import is_part_thumb_image
from models import Notification

logger = logging.getLogger(__name__)


def _refresh_screens(job: TransferJob) -> None:
    """도면이 바뀐 화면이 새로 읽게 한다. 바로 반영은 도면 상태가 확정으로 바뀌어 생산 · 시공 화면도 새로 읽는다."""
    invalidate_dashboard_families(DASHBOARD_FAMILY_DRAWING, DASHBOARD_FAMILY_ORDERS)
    if job.hotfix:
        invalidate_dashboard_families(DASHBOARD_FAMILY_PRODUCTION, DASHBOARD_FAMILY_CONSTRUCTION)
    invalidate_after_drawing_transfer()


def _order_thumbs(files: list[dict[str, Any]]) -> None:
    """목록과 생산 카드에 쓸 작은 그림을 미리 만들게 맡긴다. 못 맡겨도 화면이 처음 볼 때 다시 맡긴다."""
    try:
        schedule_list_thumbs([f['key'].strip() for f in files])
    except Exception:  # noqa: BLE001 — 작은 그림을 못 맡겨도 도면은 이미 보냈다
        log_handled_exception("list thumb schedule after drawing transfer")
    try:
        if part_thumb_worker_enabled():
            schedule_part_thumbs([f['key'].strip() for f in files if is_part_thumb_image(f)])
    except Exception:  # noqa: BLE001 — 작은 그림을 못 맡겨도 도면은 이미 보냈다
        log_handled_exception("part thumb schedule after drawing transfer")


def _send_notice(job: TransferJob, row: Notification, target: Target) -> None:
    """영업에 폰 알림 · 배지 · 실시간 알림을 보낸다."""
    enqueue_push_for_notification(row.id, db=job.db)
    people = resolve_notification_recipient_user_ids(
        job.db, target_team=target[0], target_manager_name=target[1], include_admin=True,
        order_id=job.order_id)  # 프리랜서는 이 주문을 맡았을 때만 받는다
    invalidate_badge_cache_for_user_ids(people)
    emit_erp_notification_to_users(people, {
        'notification_id': row.id,
        'order_id': job.order_id,
        'notification_type': 'DRAWING_TRANSFERRED',
        'title': row.title,
        'message': row.message,
    })


def tell_transfer(job: TransferJob, notices: TransferNotices) -> None:
    """저장한 뒤에 부른다. 저장하기 전에 부르면 되감긴 전달을 알리게 된다."""
    if job.hotfix:
        emit_production_drawing_changed(job.order_id)   # 열려 있는 생산 태블릿이 새 도면으로 바꾼다
    if job.fix_result.get('remake_to_factory'):
        _notify_remake_to_factory(job.db, job.order, job.writer_id)
    _refresh_screens(job)
    notify_partner_drawing_ready(job.db, job.order)
    regional_share_svc.after_drawing_transfer(job.db, job.order)
    _order_thumbs(job.new_files)
    if notices.sales is not None:
        _send_notice(job, notices.sales, notices.target)
    try:
        finalize_production_change_alert(job.db, notices.factory, created_new=notices.factory_is_new)
    except Exception as e:  # noqa: BLE001 — 생산 알림을 못 보내도 도면은 이미 보냈다
        logger.warning("production change finalize (transfer) failed: %s", e, exc_info=True)


def done_answer(job: TransferJob, target: Target) -> tuple[dict[str, Any], int]:
    """보내고 나서 화면에 줄 답."""
    if job.final_upload:
        progress = final_drawing_progress(job.doc)
        return {
            'success': True,
            'final_upload': True,
            'final_progress': progress,
            'message': ('최종 도면을 모두 올렸어요. 이제 [생산으로 넘기기]를 누르면 돼요.' if progress['ready']
                        else f"최종 도면을 올렸어요. 남은 {progress['missing']}장을 마저 올리면 생산으로 넘길 수 있어요."),
        }, 200
    told = _transfer_target_info(*target)
    if job.hotfix:
        return {
            'success': True,
            'hotfix': True,
            'message': '도면이 바로 반영되었습니다. 생산·시공 단계라 영업 확인 없이 최종 도면이 됩니다. '
                       f'[{told}]·생산팀에 알림이 전송되었습니다.',
            'info': '잘못 보냈으면 전달 취소 대신 고친 도면을 다시 보내 교체하세요.',
            'changed': job.changed,
        }, 200
    return {
        'success': True,
        'message': f'도면이 전달되었습니다. [{told}]에 알림이 전송되었습니다. (확정 대기 상태)',
        'info': '담당자가 수령 확인을 하면 다음 단계로 진행됩니다.',
    }, 200
