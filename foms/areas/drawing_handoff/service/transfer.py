"""도면을 보낸다. 검사 → 문서 고치기 → 저장(commit) → 알리기를 정한 차례로 한다."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from foms.areas.drawing_base.service.final_drawing_gate import FINAL_UPLOAD_FLAG
from foms.areas.drawing_base.service.transfer import is_drawing_hotfix_stage
from foms.areas.drawing_fix.service.hotfix_factory import apply_hotfix_factory
from foms.areas.drawing_fix.service.transfer import apply_fix_writes
from foms.areas.drawing_handoff.queries.transfer import add_hotfix_event, add_transfer_log
from foms.areas.drawing_handoff.service.transfer_after import done_answer, tell_transfer
from foms.areas.drawing_handoff.service.transfer_check import refuse_transfer
from foms.areas.drawing_handoff.service.transfer_hotfix import DRAWING_HOTFIX_AUTO_CONFIRM, apply_hotfix_confirm
from foms.areas.drawing_handoff.service.transfer_job import TransferAsk, TransferJob, picked_targets, read_document
from foms.areas.drawing_handoff.service.transfer_marks import register_transfer_drawing_files
from foms.areas.drawing_handoff.service.transfer_notice import add_notices
from foms.areas.drawing_handoff.service.transfer_plan import FilePlan, changed_numbers
from foms.areas.drawing_pen.service.final_pen_save import keep_picked_identity
from foms.services.datetime_kst import now_utc_naive
from foms.services.orders.drawing_item_keep import keep_items, manual_pairs, sure_pairs
from foms.services.orders.revision import execute_single_order_write
from foms.services.production.drawing_item_link import write_item_links
from foms.services.production.part_steps_sync import TRIGGER_TRANSFER, sync_steps_in_drawing_write
from models import Order, User

#: 주문 저장 기록에 남는 정책 이름. 전달 주소와 작업실에서 한꺼번에 보내는 주소가 함께 쓴다.
DRAWING_TRANSFER_POLICY_ID = 'DRAWING_TRANSFER'


def perform_drawing_transfer(
    db: Session, order: Order, order_id: int, current_user: User | None, user_id: int, *,
    note: str = '', mode: str = '', files: list[Any] | None = None, is_retransfer: bool = False,
    replace_target_key: str = '', replace_target_keys: list[str] | None = None,
    emergency_override: bool = False, override_reason: str = '',
    prepare_structured: Callable[[dict[str, Any]], None] | None = None,
    ack_worked: Any = None, ack_order_made: bool = False, sheet_factories: Any = None,
    keep_current: bool = False, item_links: Any = None,
) -> tuple[dict[str, Any], int]:
    """도면을 보내고 저장(commit)까지 한다. 전달 주소 · 작업실에서 한꺼번에 보내기 · 확정 도면 펜이 함께 쓴다.

    Args:
        order: ``lock_order_row`` 로 잠가 읽은 주문. 잠그지 않으면 그 사이 저장된 것을 덮어쓴다.
        files: 이미 올린 파일 ``[{key, filename}]``. 비면 도면 목록은 그대로 둔다. 항목의 ``replace_of`` 는 바꿀 도면이다.
        emergency_override: 매니저가 급해서 건너뜀. ``override_reason`` 이 있어야 통한다.
        prepare_structured: 검사를 모두 지난 뒤 저장할 문서를 받아 함께 저장할 것을 더하는 함수.
        ack_worked: 이미 일한 도면이라고 알려 준 도면 열쇠들. 여기 없는 도면이면 되묻는다.
        ack_order_made: 시공 대기 주문이라고 알려 줬는지.
        sheet_factories: 함께 고른 공장. keep_current: 새 파일 없이 지금 도면을 그대로 최종으로 올림.
        item_links: 어느 제품 도면인지 ``{도면 key: [제품 참조]}``.

    Returns:
        ``(답, 상태 번호)``. 예외는 그대로 올리니 되감기는 부른 쪽이 한다.
    """
    ask = TransferAsk(
        note=note or '', mode=(mode or '').upper(), files=files or [], is_retransfer=bool(is_retransfer),
        replace_target_keys=picked_targets((mode or '').upper(), replace_target_key, replace_target_keys),
        override=bool(emergency_override and (override_reason or '').strip()), change_document=prepare_structured,
        ack_worked=ack_worked, ack_order_made=bool(ack_order_made), sheet_factories=sheet_factories,
        keep_current=keep_current, item_links=item_links)
    job = TransferJob(db, order, order_id, current_user, user_id, ask, read_document(order), is_drawing_hotfix_stage(order))
    refused = refuse_transfer(job)
    if refused is not None:
        return refused
    _change_document(job)
    _save_document(job)
    notices = add_notices(job)
    add_transfer_log(
        db, order, order_id, user_id, note=job.ask.note, target=notices.target, hotfix=job.hotfix,
        final_upload=job.final_upload, changed=job.changed)
    db.commit()
    tell_transfer(job, notices)
    return done_answer(job, notices.target)


def shown_mode(plan: FilePlan, old_count: int, *, picked: bool = False) -> str:
    """이력에 적을 보낸 방식. 실제로 도면을 바꿨으면 ``REPLACE`` 다. 자리를 골랐으면(``picked``) 바뀐 도면이 있는지만 본다."""
    if picked and plan.mode != 'REPLACE_ALL':
        return 'REPLACE' if plan.replaced_numbers else 'APPEND'
    swapped_one = (plan.is_retransfer and not plan.other_sheet_only and not plan.replace_target_keys and old_count <= 1)
    if plan.mode in ('', 'APPEND') and (swapped_one or plan.sheet_replaced_numbers):
        return 'REPLACE'
    return plan.mode or ('REPLACE' if plan.replace_target_keys else 'APPEND')


def _history_line(job: TransferJob) -> dict[str, Any]:
    """전달 이력에 남길 한 줄. ``previous_current_files`` 는 전달을 취소할 때 되돌릴 도면이다."""
    keys, numbers = job.plan.replace_target_keys, job.plan.replaced_numbers
    line = {
        'action': 'TRANSFER',
        'transferred_at': job.now_str,
        'by_user_id': job.user_id,
        'by_user_name': job.user_name,
        'note': job.ask.note,
        'files_count': len(job.new_files),
        'files': job.new_files,
        'previous_current_files': job.old_files,
        'mode': shown_mode(job.plan, len(job.old_files), picked=bool(job.picks)),
        'replace_target_keys': keys or None,
        'replace_target_numbers': numbers or None,
        'replace_target_key': keys[0] if len(keys) == 1 else None,
        'replace_target_number': numbers[0] if len(numbers) == 1 else None,
    }
    if job.hotfix:
        line |= {'hotfix': True, 'changed': job.changed}
    if job.final_upload:
        line[FINAL_UPLOAD_FLAG] = True
        if job.ask.keep_current:
            line['keep_current'] = True
    return line


def _change_document(job: TransferJob) -> None:
    """주문 문서의 사본에 새 도면 · 전달 이력 · 도면 상태를 적는다.

    차례를 바꾸면 안 된다. 최종 도면으로 확정한 뒤에 신원과 공장을 이어받고, 그 뒤에 제품과 공정 칸을 맞춘다.
    """
    db, order, doc, user = job.db, job.order, job.doc, job.user
    register_transfer_drawing_files(
        db, doc, job.order_id, job.actor_uid, new_files=job.new_files, old_files=job.old_files,
        updated_files=job.plan.updated_files, now_str=job.now_str)
    if job.hotfix:
        job.changed = changed_numbers(job.old_files, job.plan.updated_files, job.plan.pairs)
    line = _history_line(job)
    doc['drawing_transfer_history'] = [*(doc.get('drawing_transfer_history') or []), line]
    if not job.final_upload:   # 최종 도면을 올려도 영업이 확정한 것은 그대로다
        doc['drawing_status'] = 'TRANSFERRED'
    doc['drawing_transferred'] = True
    doc['last_drawing_transfer'] = line
    if job.hotfix:
        apply_hotfix_confirm(doc, now_str=job.now_str, user_id=job.user_id, user_name=job.user_name)
    if job.ask.change_document is not None:
        job.ask.change_document(doc)
    pairs = sure_pairs(job.plan, job.old_files, job.new_files, job.picks)
    if job.final_upload:
        keep_picked_identity(manual_pairs(pairs, job.new_files), job.old_files)(doc)
    if job.hotfix:
        job.fix_result = apply_fix_writes(
            db, order, doc, plan=job.plan, old_files=job.old_files, picks=job.picks, marks=job.marks, user=user,
            by_name=job.user_name, at_iso=now_utc_naive().isoformat() + '+00:00')
        apply_hotfix_factory(db, order, doc, user, job.factory_items)
    keep_items(doc, pairs=pairs, old_files=job.old_files, new_files=job.new_files)   # 사람이 고른 제품이 이기도록 먼저 적는다
    write_item_links(doc, job.item_links)
    sync_steps_in_drawing_write(db, order, doc, trigger=TRIGGER_TRANSFER, actor_user_id=job.writer_id)


def _save_document(job: TransferJob) -> None:
    """고친 문서를 잠근 주문에 넣고 판 번호를 올린다. 바로 반영이면 확정했다는 기록도 더한다."""
    def write(locked: Order) -> None:
        """고친 사본을 주문에 넣는다."""
        locked.structured_data = job.doc
        flag_modified(locked, 'structured_data')

    execute_single_order_write(
        job.db, order_id=int(job.order_id), actor_user_id=job.writer_id, policy_id=DRAWING_TRANSFER_POLICY_ID,
        payload={'note': job.ask.note, 'mode': job.plan.mode, 'files': job.new_files,
                 'replace_target_keys': job.plan.replace_target_keys},
        write=write)
    if job.hotfix:
        add_hotfix_event(job.db, job.order_id, job.user_id, before=job.status, mark=DRAWING_HOTFIX_AUTO_CONFIRM,
                         changed=job.changed, fix=job.fix_result)
