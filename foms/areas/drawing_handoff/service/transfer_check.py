"""도면을 보내기 전에 하는 검사와 새 도면 목록 계산. 여기서 거절하면 저장하는 것이 없다."""

from __future__ import annotations

from typing import Any

from foms.areas.drawing_as.service.drawing import is_as_drawing_stage
from foms.areas.drawing_base.service.confirm_drawing_gate import effective_drawing_status
from foms.areas.drawing_base.service.final_drawing_gate import is_final_upload, keep_current_files
from foms.areas.drawing_base.service.transfer import (
    clean_sheet_id,
    materialize_transfer_attachments,
    order_by_wizard_sheets,
)
from foms.areas.drawing_fix.service.hotfix_factory import check_hotfix_factory
from foms.areas.drawing_fix.service.transfer import (
    ack_idents,
    can_fix_production_drawing,
    can_upload_final_drawing,
    collect_picks,
    manual_picks,
    precheck,
    refusal,
    worked_refusal,
)
from foms.areas.drawing_handoff.service.transfer_job import TransferJob
from foms.areas.drawing_handoff.service.transfer_plan import FilePlan, keep_current_plan, plan_transfer_files
from foms.areas.drawing_pen.service.final_pen_guard import PEN_FINAL_LOST, unasked_pen_loss
from foms.services.datetime_kst import now_utc_naive
from foms.services.erp_policy import (
    can_transfer_drawing,
    get_assignee_ids,
    has_pending_unchecked_drawing_revision_requests,
)
from foms.services.production.drawing_item_link import check_item_links

Answer = tuple[dict[str, Any], int]


def _no(message: str, status: int = 400, **more: Any) -> Answer:
    """거절하는 답."""
    return {'success': False, **more, 'message': message}, status


def _may_override(job: TransferJob) -> bool:
    """매니저가 급한 까닭을 적고 건너뛰는 전달인지."""
    return bool(job.user.role == 'MANAGER' and job.ask.override)


def check_sender(job: TransferJob) -> Answer | None:
    """보낼 수 있는 사람인지 본다. 괜찮으면 보낸 사람을 ``job`` 에 적는다.

    도면 단계는 지정된 담당과 관리자만 보낸다. 도면팀이라는 것만으로는 안 된다. 생산 · 시공 단계의 고친 도면과
    고객컨펌이 끝난 뒤의 최종 도면은 담당이 아니어도, 담당이 없어도 도면팀 누구나 보낸다.
    """
    user, order = job.user, job.order
    any_drawer = can_fix_production_drawing(user, order) or can_upload_final_drawing(user, order)
    if not get_assignee_ids(order, 'DRAWING_DOMAIN') and not any_drawer:
        return _no('도면 담당자가 지정되지 않아 전달할 수 없습니다. 먼저 담당자를 지정해주세요.')
    if not user:
        return _no('사용자 정보를 찾을 수 없습니다.', 401)
    if not (can_transfer_drawing(user, order) or any_drawer or _may_override(job)):
        hint = ' (긴급 시 사유와 함께 오버라이드를 사용하세요.)' if user.role == 'MANAGER' else ''
        return _no('도면 전달 권한이 없습니다. (지정된 도면 담당자 또는 관리자만 가능)' + hint, 403)
    try:
        job.actor_uid = int(user.id)
    except (TypeError, ValueError):
        job.actor_uid = None
    job.user_name = user.name
    return None


def check_as_order(job: TransferJob) -> Answer | None:
    """시공이 끝난 주문에는 마법사 그림을 보내지 못하게 한다. 보내면 원래 최종 도면이 AS 도면으로 바뀐다."""
    has_sheet = any(isinstance(f, dict) and clean_sheet_id(f.get('sheet_id')) for f in job.ask.files)
    if not has_sheet or not is_as_drawing_stage(job.order):
        return None
    return _no('시공이 끝난 주문이에요. 마법사 도면은 [AS 도면 보내기]로 보내 주세요. 원래 최종 도면은 바뀌지 않아요.',
               error='USE_AS_TRANSFER')


def read_files(job: TransferJob) -> Answer | None:
    """지금 도면과 이번에 보낼 도면을 읽는다. 도면 파일이 아닌 첨부는 걸러 내고, 마법사 시트 차례로 놓는다."""
    doc, ask = job.doc, job.ask
    job.status = effective_drawing_status(doc, default='PENDING')
    job.new_files = order_by_wizard_sheets(materialize_transfer_attachments(job.order_id, ask.files), doc)
    job.old_files = list(doc.get('drawing_current_files', []) or [])
    job.final_upload = is_final_upload(job.order, doc, drawing_status=job.status, hotfix=job.hotfix)
    if ask.keep_current:   # 새 파일 없이 지금 도면을 그대로 최종으로 올린다
        job.new_files, refused = keep_current_files(doc, final_upload=job.final_upload)
        return refusal(400, *refused) if refused else None
    if job.hotfix or job.final_upload:
        job.picks = collect_picks(ask.files)
    return None


def check_files(job: TransferJob) -> Answer | None:
    """고친 도면이면 메모 · 바꿀 도면 · 열린 공장 요청을 차례로 보고, 반영하지 않은 수정 요청이 남았는지 본다."""
    if job.hotfix:
        refused = precheck(job.doc, note=job.ask.note, new_files=job.new_files, picks=job.picks, old_files=job.old_files)
        if refused is not None:
            return refused
    waiting = job.status == 'RETURNED' and has_pending_unchecked_drawing_revision_requests(job.doc)
    if waiting and not _may_override(job):
        return _no('수정 요청이 모두 "반영 완료"로 처리된 뒤에 수정본을 전달할 수 있습니다.')
    return None


def _plan_of(job: TransferJob) -> FilePlan:
    """보낸 뒤의 도면 목록을 계산한다."""
    if job.ask.keep_current:
        return keep_current_plan(job.old_files)
    by_file = job.hotfix or job.final_upload   # 직접 올린 파일마다 바꿀 도면을 고르는 전달
    return plan_transfer_files(
        job.old_files, job.new_files, job.doc, drawing_status=job.status, hotfix=by_file, mode=job.ask.mode,
        replace_target_keys=job.ask.replace_target_keys, is_retransfer=job.ask.is_retransfer,
        picks=manual_picks(job.new_files, job.picks) if by_file else None,
    )


def place_files(job: TransferJob) -> Answer | None:
    """새 도면을 놓을 자리와, 제품마다 시공일이 다른 주문이면 어느 제품 도면인지를 정한다."""
    job.now_str = now_utc_naive().strftime('%Y-%m-%d %H:%M:%S')
    job.plan = plan = _plan_of(job)
    if plan.error_code and plan.error:   # 두 파일이 같은 도면을 고름
        return refusal(400, plan.error_code, plan.error)
    if plan.error:
        return _no(plan.error)
    refused, job.item_links = check_item_links(
        job.order, job.doc, job.ask.item_links, new_files=job.new_files, updated_files=plan.updated_files)
    return refused


def check_pen(job: TransferJob) -> Answer | None:
    """펜으로 적어 저장한 최종 도면이 이번 전달로 빠지면 되묻는다."""
    if not (job.hotfix or job.final_upload):
        return None
    lost = unasked_pen_loss(job.old_files, job.plan.updated_files, job.new_files, ack_idents(job.ask.ack_worked))
    return refusal(409, PEN_FINAL_LOST, ' '.join(w['text'] for w in lost), warnings=lost) if lost else None


def check_factory(job: TransferJob) -> Answer | None:
    """고친 도면이 이미 만들고 있는 것인지 되묻고, 함께 고른 공장이 맞는지 본다."""
    if not job.hotfix:
        return None
    refused, job.marks = worked_refusal(
        job.db, job.order, job.doc, job.plan, job.old_files,
        acked=ack_idents(job.ask.ack_worked), ack_order_made=job.ask.ack_order_made)
    if refused is not None:
        return refused
    refused, job.factory_items = check_hotfix_factory(
        job.db, job.order, job.doc, job.user, job.ask.sheet_factories,
        updated_files=job.plan.updated_files, old_files=job.old_files, pairs=job.plan.pairs)
    return refused


def refuse_transfer(job: TransferJob) -> Answer | None:
    """검사를 정한 차례로 하고 처음 걸린 거절을 준다. 모두 지나면 ``None``."""
    for step in (check_sender, check_as_order, read_files, check_files, place_files, check_pen, check_factory):
        refused = step(job)
        if refused is not None:
            return refused
    return None
