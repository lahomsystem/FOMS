"""도면을 보냈다고 영업과 생산에 알릴 줄을 저장하기 전에 만든다. 폰 알림을 보내는 일은 저장한 뒤 ``transfer_after`` 가 한다."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from foms.areas.drawing_base.service.notice_target import drawing_notice_target
from foms.areas.drawing_handoff.queries.transfer import Target, add_transfer_notice
from foms.areas.drawing_handoff.service.transfer_hotfix import _hotfix_production_detail
from foms.areas.drawing_handoff.service.transfer_job import TransferJob
from foms.areas.drawing_handoff.service.transfer_plan import changed_detail
from foms.services.auth.partner_scope import is_partner_sd
from foms.services.notifications.facts import make_facts
from foms.services.notifications.production_change import apply_production_change_alert
from foms.services.orders.manager_names import order_manager_label
from foms.services.production import floor_alarm
from models import Notification

logger = logging.getLogger(__name__)


@dataclass
class TransferNotices:
    """저장하기 전에 만든 알림 줄. ``target`` 은 (팀, 담당자 이름, 역할)이고, 최종 도면을 올렸으면 ``sales`` 가 없다."""

    target: Target
    sales: Notification | None = None
    factory: list[Notification] | None = None
    factory_is_new: bool = False


def _changed_sheets(job: TransferJob) -> list[int]:
    """새 판이 들어왔거나 새로 더한 도면 번호."""
    changed = job.changed or {}
    return [*changed.get('replaced', []), *changed.get('added', [])]


def _message(job: TransferJob, customer: str) -> str:
    """영업이 받을 알림 글."""
    head = f"주문 #{job.order_id}" + (f" ({customer})" if customer else "")
    if job.hotfix:
        detail = changed_detail(job.changed, job.ask.note)
        return f"{head} 도면팀이 고친 도면을 바로 반영했습니다. 확인할 필요 없습니다." + (f" {detail}" if detail else "")
    # 협력사 주문은 협력사 직원이 확인하고 수정 요청한다. 우리 쪽에는 알아 두라고만 알린다.
    said = " 도면을 협력사에 보냈습니다(협력사가 확인합니다)." if is_partner_sd(job.doc) else " 도면이 준비되었습니다."
    return head + said + (f" 메모: {job.ask.note}" if job.ask.note else "")


def _facts(job: TransferJob) -> dict[str, Any] | None:
    """폰 알림 글을 만들 때 읽는 칸. 못 만들어도 알림은 그대로 보낸다."""
    source = 'PARTNER' if is_partner_sd(job.doc) else None
    try:
        if job.hotfix:
            sheets = sorted({int(n) for n in _changed_sheets(job) if int(n) > 0})[:20]
            return make_facts('drawing_hotfix', sheets=sheets or None, source_type=source)
        kind = 'drawing_transferred_revised' if job.status == 'RETURNED' else 'drawing_transferred'
        return make_facts(kind, source_type=source)
    except (ValueError, TypeError):
        logger.warning('drawing transfer facts failed order=%s', job.order_id, exc_info=True)
        return None


def _alert_factory(job: TransferJob) -> tuple[list[Notification] | None, bool]:
    """생산에 도면이 바뀌었다고 알릴 줄을 만든다. 넘어져도 전달은 이어 간다."""
    try:
        if job.hotfix:
            floor_alarm.note(job.db, "drawing_replaced", job.order_id, job.user, **floor_alarm.replaced_material(
                job.old_files, job.plan.updated_files, job.fix_result))
            detail = _hotfix_production_detail(
                job.user, job.user_name, answered_revision=job.status == 'RETURNED', changed=job.changed, note=job.ask.note)
            # 생산팀이 모두 알아야 해서 앞 알림과 합치지 않는다. 그래야 폰 알림이 늘 간다.
            return apply_production_change_alert(
                job.db, job.order, "drawing_hotfix", detail,
                actor_user_id=job.user_id, actor_name=job.user_name, merge=False, sheets=_changed_sheets(job))
        if not job.final_upload:
            return apply_production_change_alert(
                job.db, job.order, "drawing", "도면 재전달", actor_user_id=job.user_id, actor_name=job.user_name)
    except Exception as e:  # noqa: BLE001 — 생산 알림이 막혀도 도면은 보낸다
        logger.warning("production change alert (transfer) failed: %s", e, exc_info=True)
    return None, False


def add_notices(job: TransferJob) -> TransferNotices:
    """영업과 생산에 갈 알림 줄을 만든다. 최종 도면을 올릴 때는 영업에 알리지 않는다. 생산으로 넘길 때 따로 알린다."""
    doc = job.doc
    manager = order_manager_label(doc)
    customer = (((doc.get('parties') or {}).get('customer') or {}).get('name') or '').strip()
    target = drawing_notice_target(job.db, manager, partner=is_partner_sd(doc), order_id=job.order_id)
    message = _message(job, customer)
    sales = None
    if not job.final_upload:
        head = '도면 바로 반영' if job.hotfix else '도면 전달'
        sales = add_transfer_notice(
            job.db, job.order_id, target, title=f'{head} — {customer}' if customer else head, message=message,
            facts=_facts(job), user_id=job.user_id, user_name=job.user_name)
    factory, is_new = _alert_factory(job)
    return TransferNotices(target, sales, factory, is_new)
