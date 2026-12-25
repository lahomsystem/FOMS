"""도면 전달의 규칙."""

import copy
import json

from sqlalchemy.orm.attributes import flag_modified

from foms.api.drawing.erp_orders_drawing import logger
from foms.api.notifications import invalidate_badge_cache_for_user_ids, resolve_notification_recipient_user_ids
from foms.areas.drawing_as.service.drawing import is_as_drawing_stage
from foms.areas.drawing_base.service.confirm_drawing_gate import effective_drawing_status
from foms.areas.drawing_base.service.final_drawing_gate import (
    FINAL_UPLOAD_FLAG,
    final_drawing_progress,
    is_final_upload,
    keep_current_files,
)
from foms.areas.drawing_base.service.gate_followups import invalidate_after_drawing_transfer
from foms.areas.drawing_base.service.notice_target import drawing_notice_target
from foms.areas.drawing_base.service.transfer import (
    clean_sheet_id,
    is_drawing_hotfix_stage,
    materialize_transfer_attachments,
    order_by_wizard_sheets,
)
from foms.areas.drawing_fix.service.hotfix_factory import apply_hotfix_factory, check_hotfix_factory
from foms.areas.drawing_fix.service.transfer import (
    ack_idents,
    apply_fix_writes,
    can_fix_production_drawing,
    can_upload_final_drawing,
    collect_picks,
    manual_picks,
    precheck,
    refusal,
    worked_refusal,
)
from foms.areas.drawing_handoff.service.transfer_hotfix import (
    DRAWING_HOTFIX_AUTO_CONFIRM,
    _apply_hotfix_confirm,
    _hotfix_production_detail,
    _notify_remake_to_factory,
)
from foms.areas.drawing_handoff.service.transfer_marks import _register_transfer_drawing_files, _transfer_target_info
from foms.areas.drawing_handoff.service.transfer_plan import (
    changed_detail,
    changed_numbers,
    keep_current_plan,
    plan_transfer_files,
)
from foms.areas.drawing_pen.service.final_pen_save import keep_picked_identity
from foms.services.audit_message_display import describe_order_action
from foms.services.auth.partner_scope import is_partner_sd
from foms.services.common.dashboard_cache import (
    DASHBOARD_FAMILY_CONSTRUCTION,
    DASHBOARD_FAMILY_DRAWING,
    DASHBOARD_FAMILY_ORDERS,
    DASHBOARD_FAMILY_PRODUCTION,
    invalidate_dashboard_families,
)
from foms.services.datetime_kst import now_utc_naive
from foms.services.erp_policy import (
    can_transfer_drawing,
    get_assignee_ids,
    has_pending_unchecked_drawing_revision_requests,
)
from foms.services.error_logging import log_handled_exception
from foms.services.files.list_thumb_schedule import schedule_list_thumbs
from foms.services.files.part_thumb_schedule import part_thumb_worker_enabled, schedule_part_thumbs
from foms.services.notifications.facts import make_facts
from foms.services.notifications.push_sender import enqueue_push_for_notification
from foms.services.notifications.realtime_notifications import (
    emit_erp_notification_to_users,
    emit_production_drawing_changed,
)
from foms.services.notifications.recipients import fan_out_new_notification
from foms.services.orders import regional_auto_share as regional_share_svc
from foms.services.orders.audit_order_context import order_audit_context
from foms.services.orders.manager_names import order_manager_label
from foms.services.orders.revision import execute_single_order_write
from foms.services.partners.notify import notify_partner_drawing_ready
from foms.services.production import floor_alarm
from foms.services.production.drawing_item_link import check_item_links, write_item_links
from foms.services.production.part_board import is_part_thumb_image
from foms.services.production.part_steps_sync import TRIGGER_TRANSFER, sync_steps_in_drawing_write
from foms.web.auth import log_access
from models import Notification, OrderEvent

#: REV-00 receipt scope 용 정책 id(전달·작업실 대기 전달 공용). 버전 올림은 엔진이 한다.
DRAWING_TRANSFER_POLICY_ID = 'DRAWING_TRANSFER'


def perform_drawing_transfer(
    db, order, order_id, current_user, user_id, *,
    note='', mode='', files=None, is_retransfer=False,
    replace_target_key='', replace_target_keys=None,
    emergency_override=False, override_reason='', prepare_structured=None,
    ack_worked=None, ack_order_made=False, sheet_factories=None, keep_current=False, item_links=None,
):
    """도면 전달 핵심 처리 — ``transfer-drawing`` 및 작업실 ``transfer-pending`` 공용.

    생산 · 시공 단계(바로 반영)는 두 길이 같은 차례로 수정본 규칙을 거친다(설계서 2026-11-25 D2 §5 —
    ``drawing_fix_transfer``): 권한(도면팀 누구나 · 담당 없음 통과) → 메모 → 파일 바꿀 도면(``files[].replace_of``) → 열린 공장
    요청 → 지금 검사들 → 작업이 닿은 도면 409(그 도면 열쇠가 모두 ``ack_worked`` 목록에 있으면 지나감) · 시공 단계 409
    (``ack_order_made`` 면 지나감) → 같은 사본에 풀림 · 요청 닫기 · 이어받기 · 손 처리 풀기 · 패킹 풀기. 이력 ``TRANSFER`` 줄에
    ``changed``. 그 밖 단계는 지금 그대로다.

    고객컨펌 단계에서 영업이 확정(CONFIRMED)한 뒤 보내는 전달은 최종 도면 올림이다(2026-12-15 주문 6385 —
    :func:`~foms.services.orders.final_drawing_gate.is_final_upload`): 도면 상태는 CONFIRMED 그대로, 이력 ``TRANSFER`` 줄에
    ``final_upload``, 파일마다 바꿀 도면(``files[].replace_of``)은 바로 반영과 같은 교체 규칙. 바로 반영의 메모 · 공장 요청 검사 ·
    생산팀 알림과 영업 전달 알림은 없다.

    drawing_current_files 갱신·drawing_status='TRANSFERRED'·전달 히스토리 append·담당자
    알림(fan_out+push+realtime)·SecurityLog·대시보드 캐시 무효화를 한 트랜잭션으로 수행하고
    커밋한다. 호출측이 ``order``/``current_user``/``user_id`` 를 이미 로드해 전달한다 —
    ``order`` 는 :func:`lock_order_row` 로 잠가 읽은 행이어야 한다(판정·계산이 최신 값 위에서
    돌도록). 구조화 쓰기는 REV-00 엔진 콜백 안에서 하고 ``mutation_version`` 이 1 오른다.

    :param files: [{key, filename}] (이미 R2에 업로드된 참조). None/[] 이면 파일 미갱신.
    :param item_links: 전달 창에서 고른 "어느 제품 도면인가요?" ``{도면 key: [제품 참조]}`` — 제품마다 시공일이 다른 주문만 쓴다.
    :param prepare_structured: 검증을 모두 통과한 뒤, 구조화 쓰기 **직전에** 전달이 만든
        ``s_data``(잠근 최신 행의 deepcopy)를 받아 같은 쓰기에 실을 변경을 더하는 콜러블.
        작업실 대기 시트 스냅샷(``wizard.stage_pending_snapshot``)이 쓴다 — 전달 커밋 뒤에 따로
        잠금 없이 되쓰면 그 사이 커밋된 남의 쓰기를 지운다(리뷰 P2). 행 잠금을 쥔 채 불린다.
    :returns: ``(payload_dict, http_status)``. 성공 시 ``payload['success']=True`` (200),
        검증 실패 시 해당 오류 payload 와 상태코드. 예외는 발생시키지 않고 호출측
        ``try/except`` 가 롤백한다.
    """
    note = note or ''
    mode = (mode or '').upper()
    is_retransfer = bool(is_retransfer)
    replace_target_key = (replace_target_key or '').strip()
    replace_target_keys = list(replace_target_keys or [])
    emergency_override = bool(emergency_override)
    override_reason = (override_reason or '').strip()

    if mode != 'REPLACE_ALL' and replace_target_key and replace_target_key not in replace_target_keys:
        replace_target_keys = [replace_target_key]

    s_data = {}
    if order.structured_data:
        if isinstance(order.structured_data, dict):
            s_data = copy.deepcopy(order.structured_data)
        elif isinstance(order.structured_data, str):
            try:
                s_data = json.loads(order.structured_data)
            except Exception:
                s_data = {}

    # 생산·시공 단계 = 도면팀이 보내면 영업 확인 없이 바로 최종(바로 반영, 2026-10-27 결정).
    hotfix = is_drawing_hotfix_stage(order)
    # 그 단계에서는 도면팀 누구나 · 관리자가 보낸다 — 담당 없음이어도(설계서 2026-11-25 §4-1, 사장님 답 4).
    can_fix = can_fix_production_drawing(current_user, order)
    # 고객컨펌 단계 최종 도면 올리기도 도면팀 누구나 · 관리자 — 담당이 아니어도 · 없어도(사장님 12-20).
    can_fix = can_fix or can_upload_final_drawing(current_user, order)
    draw_assignee_ids = get_assignee_ids(order, 'DRAWING_DOMAIN')
    if not draw_assignee_ids and not can_fix:
        return {'success': False, 'message': '도면 담당자가 지정되지 않아 전달할 수 없습니다. 먼저 담당자를 지정해주세요.'}, 400

    if not current_user:
        return {'success': False, 'message': '사용자 정보를 찾을 수 없습니다.'}, 401
    try:
        actor_uid = int(current_user.id)
    except (TypeError, ValueError):
        actor_uid = None
    # explicit assignment 만 쓰기 허용 — 도면팀 소속(team-only write)만으로는 전달 불가.
    # 술어(관리자 · 지정 담당자)는 작업실·태블릿 시트 전달 버튼과 같은 함수다(M14-a 화면 == 서버).
    # 사유 있는 매니저 긴급 오버라이드는 서버에만 있다.
    can_do_transfer = can_transfer_drawing(current_user, order) or can_fix or (
        current_user.role == 'MANAGER' and emergency_override and override_reason
    )
    if not can_do_transfer:
        msg = '도면 전달 권한이 없습니다. (지정된 도면 담당자 또는 관리자만 가능)'
        if current_user.role == 'MANAGER':
            msg += ' (긴급 시 사유와 함께 오버라이드를 사용하세요.)'
        return {'success': False, 'message': msg}, 403

    # 완료 주문 AS 도면(설계서 2026-11-11-as-drawing-after-completion §6.3): 시공이 끝난 주문에서
    # 마법사 시트 그림은 원래 최종 도면으로 보내지 않는다 — 원래 도면이 AS 도면으로 바뀐다.
    # AS 시트는 AS 도면 전달(/drawing/as/transfer)로, 원래 시트는 잠겨 있다.
    if is_as_drawing_stage(order) and any(
        isinstance(f, dict) and clean_sheet_id(f.get('sheet_id')) for f in (files or [])
    ):
        return {
            'success': False,
            'error': 'USE_AS_TRANSFER',
            'message': '시공이 끝난 주문이에요. 마법사 도면은 [AS 도면 보내기]로 보내 주세요. 원래 최종 도면은 바뀌지 않아요.',
        }, 400

    drawing_status = effective_drawing_status(s_data, default='PENDING')  # 판정 정본(2a-2)
    # WIZ-TRANSFER helper 로 전달 소스 조립(인라인 재구현 금지). 도면 key 경로만 통과시켜
    # 실측/일반 첨부 유출을 차단한다(drawing_current_files leak 함정 SSOT).
    new_files = materialize_transfer_attachments(order_id, files or [])
    # 도면 장 번호(마법사 시트 순서)와 ERP 번호를 맞춘다(2026-10-12 주문 5600).
    new_files = order_by_wizard_sheets(new_files, s_data)
    old_files = list(s_data.get('drawing_current_files', []) or [])
    # 고객컨펌 단계 · 영업 확정 뒤 = 최종 도면 올림(도면 상태 그대로 · 바꿀 도면 고르기는 바로 반영과 같은 규칙).
    final_upload = is_final_upload(order, s_data, drawing_status=drawing_status, hotfix=hotfix)
    if keep_current:   # 최종 도면 올리기 '기존 유지'(사장님 12-22) — 새 파일 없이 지금 도면을 그대로 최종으로(도면 목록은 그대로)
        new_files, refused = keep_current_files(s_data, final_upload=final_upload)
        if refused:
            return refusal(400, *refused)
    # 생산·시공 단계 수정본 앞 검사(설계서 2026-11-25 §5 순서 — 메모 → 파일 바꿀 도면 → 열린 공장 요청).
    picks = collect_picks(files or []) if (hotfix or final_upload) and not keep_current else {}
    if hotfix:
        refused = precheck(s_data, note=note, new_files=new_files, picks=picks, old_files=old_files)
        if refused is not None:
            return refused
    if (
        drawing_status == 'RETURNED'
        and has_pending_unchecked_drawing_revision_requests(s_data)
        and not (current_user.role == 'MANAGER' and emergency_override and override_reason)
    ):
        return {
            'success': False,
            'message': '수정 요청이 모두 "반영 완료"로 처리된 뒤에 수정본을 전달할 수 있습니다.',
        }, 400

    now_str = now_utc_naive().strftime('%Y-%m-%d %H:%M:%S')
    user_name = current_user.name if current_user else 'Unknown'

    # 새 도면 목록 계산(지금 규칙 그대로 — 방식 기본값 · 같은 시트 자리 교체 · 교체 대상 · 한 장이면 교체 · 다른 시트면 더하기,
    # 미리 보기 R1 과 같은 함수). 생산·시공 단계는 직접 올린 파일을 고른 도면 자리에(설계서 2026-11-25 §3-5).
    plan = keep_current_plan(old_files) if keep_current else plan_transfer_files(
        old_files, new_files, s_data, drawing_status=drawing_status, hotfix=hotfix or final_upload, mode=mode,
        replace_target_keys=replace_target_keys, is_retransfer=is_retransfer,
        picks=manual_picks(new_files, picks) if hotfix or final_upload else None,
    )
    if plan.error:
        if plan.error_code:   # 파일마다 고른 도면이 겹침(같은 도면 두 번 · 이번 시트 새 판이 이미 바꾸는 도면) — 400 PICK_TARGET
            return refusal(400, plan.error_code, plan.error)
        return {'success': False, 'message': plan.error}, 400
    mode, is_retransfer, other_sheet_only = plan.mode, plan.is_retransfer, plan.other_sheet_only
    replace_target_keys = plan.replace_target_keys   # 파일마다 고르는 전달은 교체 대상을 쓰지 않는다(이력도 그대로 적음)
    updated_files = plan.updated_files
    replaced_target_numbers = plan.replaced_numbers
    sheet_replaced_numbers = plan.sheet_replaced_numbers
    # 제품마다 시공일이 다른 주문 — 올린 도면마다 어느 제품 도면인지(12-24). 적기는 신원 이어받기 뒤 같은 사본에.
    refused, item_links = check_item_links(order, s_data, item_links, new_files=new_files, updated_files=updated_files)
    if refused is not None:
        return refused
    # 보내기 전 확인(§2-3) — 시공 단계 409 ORDER_MADE · 작업이 닿은 도면 409 WORKED_DRAWING(ack_worked 면 지나감).
    marks = None
    if hotfix:
        refused, marks = worked_refusal(db, order, s_data, plan, old_files, acked=ack_idents(ack_worked),
                                        ack_order_made=bool(ack_order_made))
        # 바로 반영 창에서 함께 고른 공장(사장님 12-22) — 확인은 첫 DB 쓰기 앞, 적기는 바로 반영 쓰기 뒤 같은 사본에.
        refused, factory_items = (refused, []) if refused is not None else check_hotfix_factory(
            db, order, s_data, current_user, sheet_factories, updated_files=updated_files, old_files=old_files, pairs=plan.pairs)
        if refused is not None:
            return refused

    _register_transfer_drawing_files(
        db, s_data, order_id, actor_uid, new_files=new_files, old_files=old_files,
        updated_files=updated_files, now_str=now_str)

    transfer_info = {
        'action': 'TRANSFER',
        'transferred_at': now_str,
        'by_user_id': user_id,
        'by_user_name': user_name,
        'note': note,
        'files_count': len(new_files),
        'files': new_files,
        'previous_current_files': old_files,  # 취소 시 복원용
        'mode': (
            'REPLACE'
            if (is_retransfer and not other_sheet_only and not replace_target_keys
                and (mode or 'APPEND').upper() == 'APPEND' and len(old_files) <= 1)
            or (sheet_replaced_numbers and (mode or 'APPEND').upper() == 'APPEND')
            else (mode if mode else ('REPLACE' if replace_target_keys or sheet_replaced_numbers else 'APPEND'))
        ),
        'replace_target_keys': replace_target_keys if replace_target_keys else None,
        'replace_target_numbers': replaced_target_numbers if replaced_target_numbers else None,
        'replace_target_key': replace_target_keys[0] if len(replace_target_keys) == 1 else None,
        'replace_target_number': replaced_target_numbers[0] if len(replaced_target_numbers) == 1 else None,
    }
    changed = None
    if hotfix:
        transfer_info['hotfix'] = True
        # 바뀐 도면 번호(설계서 2026-11-25 §3-4) — 공장 '바뀐 것' 글 · 알림 글이 읽는다.
        changed = changed_numbers(old_files, updated_files, plan.pairs)
        transfer_info['changed'] = changed
    if final_upload:
        transfer_info.update({FINAL_UPLOAD_FLAG: True, **({'keep_current': True} if keep_current else {})})

    s_data['drawing_transfer_history'] = [*(s_data.get('drawing_transfer_history') or []), transfer_info]
    if not final_upload:   # 최종 도면 올림은 영업 확정(CONFIRMED)을 풀지 않는다 — 다시 확정할 일 없음
        s_data['drawing_status'] = 'TRANSFERRED'
    s_data['drawing_transferred'] = True
    s_data['last_drawing_transfer'] = transfer_info
    if hotfix:
        _apply_hotfix_confirm(s_data, now_str=now_str, user_id=user_id, user_name=user_name)
    if prepare_structured is not None:
        prepare_structured(s_data)
    if final_upload and not hotfix:   # 손 파일로 최종 도면을 바꿔도 그 장의 신원 · 공장 지정을 이어받는다(펜 저장과 같은 길)
        keep_picked_identity(picks, old_files)(s_data)
    fix_result = None
    if hotfix:
        # 같은 사본에서 — 고치는 중 풀림 · 파일 이어받기 · 손 처리 풀기(생산) · 패킹 줄 체크 풀기(설계서 2026-11-25 §3-4 ~ §3-7).
        fix_result = apply_fix_writes(
            db, order, s_data, plan=plan, old_files=old_files, picks=picks, marks=marks, user=current_user,
            by_name=user_name, at_iso=now_utc_naive().isoformat() + '+00:00',
        )
        apply_hotfix_factory(db, order, s_data, current_user, factory_items)
    write_item_links(s_data, item_links)
    # 생산·시공 단계: 새 key 는 파트 표시가 없어 '안 봄'이다 — 카드로 일한 파트의 공정 칸을 같은 사본에서 맞춘다
    # (설계서 §15.5 ②, 바로 반영 확정이 목록을 다시 쓴 뒤라 쓰기 직전에 본다).
    sync_steps_in_drawing_write(db, order, s_data, trigger=TRIGGER_TRANSFER,
                                actor_user_id=actor_uid if actor_uid is not None else user_id)

    def _write_transfer(locked):
        locked.structured_data = s_data
        flag_modified(locked, 'structured_data')

    execute_single_order_write(
        db, order_id=int(order_id),
        actor_user_id=actor_uid if actor_uid is not None else user_id,
        policy_id=DRAWING_TRANSFER_POLICY_ID,
        payload={'note': note, 'mode': mode, 'files': new_files,
                 'replace_target_keys': replace_target_keys},
        write=_write_transfer,
    )

    if hotfix:
        # 고객컨펌 완료 라우트와 같은 감사 흔적(누가 언제 확정 상태로 바꿨나).
        db.add(OrderEvent(
            order_id=order_id,
            event_type='DRAWING_STATUS_CHANGED',
            payload={
                'domain': 'DRAWING_DOMAIN',
                'action': 'DRAWING_STATUS_CHANGED',
                'target': 'drawing_status',
                'before': drawing_status,
                'after': 'CONFIRMED',
                'change_method': 'API',
                'source_screen': 'drawing_transfer',
                'reason': '도면팀 바로 반영(생산·시공 단계)',
                'auto_confirm': DRAWING_HOTFIX_AUTO_CONFIRM,
                'is_override': False,
                'override_reason': None,
                'changed': changed,
                **({'fix': fix_result} if fix_result and any(fix_result.values()) else {}),
            },
            created_by_user_id=user_id,
        ))

    manager_name = order_manager_label(s_data)
    customer_name = (((s_data.get('parties') or {}).get('customer') or {}).get('name') or '').strip()
    target_team, target_manager_name, target_role = drawing_notice_target(
        db, manager_name, partner=is_partner_sd(s_data), order_id=order_id)
    notification_message = f"주문 #{order_id}"
    if customer_name:
        notification_message += f" ({customer_name})"
    notification_message += (
        " 도면팀이 고친 도면을 바로 반영했습니다. 확인할 필요 없습니다." if hotfix
        # 협력사 주문은 협력사 직원이 FOMS 영업처럼 확인 · 수정 요청한다(사용자 2026-10-28) — CS 는 확인용.
        else " 도면을 협력사에 보냈습니다(협력사가 확인합니다)." if is_partner_sd(s_data)
        else " 도면이 준비되었습니다."
    )
    if hotfix:
        # 바뀐 도면 번호 · 메모(설계서 2026-11-25 §6) — 번호가 없으면 지금 글(" 메모: …") 그대로.
        hotfix_detail = changed_detail(changed, note)
        if hotfix_detail:
            notification_message += f" {hotfix_detail}"
    elif note:
        notification_message += f" 메모: {note}"

    new_notification = None
    if not final_upload:   # 최종 도면 올림은 영업 · 고객에게 전달 알림을 보내지 않는다(넘길 때 영업 담당에게 따로 알림)
        # 알림 사실 칸(설계서 2026-12-17 §3-4) — 폰 글이 번호 · 협력사 여부를 여기서 읽는다. 못 적어도 알림은 만든다.
        transfer_facts = None
        try:
            if hotfix:
                transfer_facts = make_facts(
                    'drawing_hotfix',
                    sheets=sorted({int(n) for n in [*(changed or {}).get('replaced', []), *(changed or {}).get('added', [])]
                                   if int(n) > 0})[:20] or None,
                    source_type='PARTNER' if is_partner_sd(s_data) else None)
            else:
                transfer_facts = make_facts(
                    'drawing_transferred_revised' if drawing_status == 'RETURNED' else 'drawing_transferred',
                    source_type='PARTNER' if is_partner_sd(s_data) else None)
        except (ValueError, TypeError):
            logger.warning('drawing transfer facts failed order=%s', order_id, exc_info=True)
        # 종 목록 제목은 '무슨 일 — 고객 이름' 꼴(설계서 §4-1). 폰 글은 이 제목이 아니라 사실 칸으로 만든다.
        title_head = '도면 바로 반영' if hotfix else '도면 전달'
        new_notification = Notification(
            order_id=order_id,
            notification_type='DRAWING_TRANSFERRED',
            target_team=target_team,
            target_manager_name=target_manager_name,
            target_role=target_role,
            title=f'{title_head} — {customer_name}' if customer_name else title_head,
            facts=transfer_facts,
            message=notification_message,
            created_by_user_id=user_id,
            created_by_name=user_name,
            is_read=False
        )
        db.add(new_notification)
        db.flush()
        # 같은 트랜잭션에서 수신자 state + 'created' 이벤트 생성(상태 없는 고아 알림 방지).
        fan_out_new_notification(db, new_notification, actor_user_id=user_id)
    prod_notif = None
    prod_notif_created = False
    try:
        from foms.services.notifications.production_change import apply_production_change_alert
        if hotfix:
            # 생산 현장 알람(작업 중인 사람만) — 바뀐 옛 key 는 이 자리만 안다. 보내기는 아래 finalize 가 한다(커밋 뒤).
            floor_alarm.note(db, "drawing_replaced", order_id, current_user, **floor_alarm.replaced_material(old_files, updated_files, fix_result))
            # 생산팀 전원이 알아야 한다(2026-10-27 결정) — 앞 알림과 합치지 않아 폰 알림이 늘 나간다.
            prod_notif, prod_notif_created = apply_production_change_alert(
                db, order, "drawing_hotfix",
                _hotfix_production_detail(current_user, user_name,
                                          answered_revision=drawing_status == 'RETURNED',
                                          changed=changed, note=note),
                actor_user_id=user_id, actor_name=user_name, merge=False,
                sheets=[*(changed or {}).get('replaced', []), *(changed or {}).get('added', [])],
            )
        elif not final_upload:
            prod_notif, prod_notif_created = apply_production_change_alert(
                db, order, "drawing", "도면 재전달",
                actor_user_id=user_id, actor_name=user_name,
            )
    except Exception as e:
        logger.warning("production change alert (transfer) failed: %s", e, exc_info=True)
    context = order_audit_context(order)
    log_access(
        describe_order_action(order_id=order_id, action="DRAWING_DELIVERED", note=note or None, **context),
        user_id,
        auto_commit=False,
        action="DRAWING_DELIVERED", target_type="order", target_id=int(order_id),
        detail={"note": note or None, "target_team": target_team,
                "target_manager_name": target_manager_name,
                "target_role": target_role, "hotfix": hotfix, "final_upload": final_upload,
                **({"changed": changed} if changed is not None else {}), **context},
        db=db,  # 호출자 소유 세션 — get_db() 를 부르면 teardown 이 호출자 인스턴스를 detach 한다.
    )
    db.commit()
    if hotfix:
        # 생산 · 시공 단계 주문의 도면이 바로 바뀌었다 — 열려 있는 태블릿 판이 1~2초 안에 새 도면 카드로 바꿔 끼우게 신호만 쏜다
        # (주문 번호만 · 실패해도 전달은 끝난 일 — emit_production_drawing_changed 는 예외를 올리지 않는다).
        emit_production_drawing_changed(order_id)
    if fix_result and fix_result.get('remake_to_factory'):
        _notify_remake_to_factory(db, order, actor_uid if actor_uid is not None else user_id)
    # 도메인-스코프: 도면 전달 완료는 workflow.stage를 바꾸지 않고 drawing_status만
    # 변경 → 도면 대시보드/워크벤치와 주문 목록만 무효화(생산 read-model은 도면
    # 상태를 읽지 않음).

    invalidate_dashboard_families(DASHBOARD_FAMILY_DRAWING, DASHBOARD_FAMILY_ORDERS)
    if hotfix:
        # 바로 반영은 도면 상태가 확정으로 바뀐다 — 생산 도면 게이트·시공 화면도 새 답을 본다.
        invalidate_dashboard_families(DASHBOARD_FAMILY_PRODUCTION, DASHBOARD_FAMILY_CONSTRUCTION)
    invalidate_after_drawing_transfer()  # 2a-2: 첨부 개수·생산/시공 패널도 같은 답
    notify_partner_drawing_ready(db, order)  # 협력사 주문이면 협력사 직원에게 "도면이 올라왔습니다"(웹 푸시)
    regional_share_svc.after_drawing_transfer(db, order)  # 지방 주문: 처음 도면은 고객에게 자동 발송 예약, 아니면 관리자에게 물음(예외는 삼킴)
    # 목록 작은 그림(320px)을 워커에 미리 예약 — 커밋 뒤라 실패해도 전달은 그대로다(큐 함수는 예외를 올리지 않고
    # 큐가 없으면 조용히 건너뛴다. 못 만들면 목록이 처음 본 순간 다시 예약한다). SPEC 2026-11-19 §3-2.
    try:
        schedule_list_thumbs([((nf or {}).get('key') or '').strip() for nf in new_files])
    except Exception:
        log_handled_exception("list thumb schedule after drawing transfer")
    # 생산 카드 720 작은 그림도 미리 예약(스위치가 켜져 있을 때만 — 꺼져 있으면 옛 길 그대로). 같은 규칙: 실패해도 전달은 그대로.
    try:
        if part_thumb_worker_enabled():
            schedule_part_thumbs([((nf or {}).get('key') or '').strip() for nf in new_files
                                  if is_part_thumb_image(nf or {})])
    except Exception:
        log_handled_exception("part thumb schedule after drawing transfer")

    # 커밋 후 Web Push enqueue(P1 유형: DRAWING_TRANSFERRED).
    if new_notification is not None:
        enqueue_push_for_notification(new_notification.id, db=db)

        recipient_user_ids = resolve_notification_recipient_user_ids(
            db,
            target_team=target_team,
            target_manager_name=target_manager_name,
            include_admin=True,
            order_id=order_id,  # 담당 이름 경로의 프리랜서는 이 주문 연결 줄이 있어야 받는다(state 와 같은 규칙)
        )
        invalidate_badge_cache_for_user_ids(recipient_user_ids)
        emit_erp_notification_to_users(
            recipient_user_ids,
            {
                'notification_id': new_notification.id,
                'order_id': order_id,
                'notification_type': 'DRAWING_TRANSFERRED',
                'title': new_notification.title,
                'message': new_notification.message,
            },
        )

    try:
        from foms.services.notifications.production_change import finalize_production_change_alert
        finalize_production_change_alert(db, prod_notif, created_new=prod_notif_created)
    except Exception as e:
        logger.warning("production change finalize (transfer) failed: %s", e, exc_info=True)

    if final_upload:
        progress = final_drawing_progress(s_data)
        return {
            'success': True,
            'final_upload': True,
            'final_progress': progress,
            'message': ('최종 도면을 모두 올렸어요. 이제 [생산으로 넘기기]를 누르면 돼요.' if progress['ready']
                        else f"최종 도면을 올렸어요. 남은 {progress['missing']}장을 마저 올리면 생산으로 넘길 수 있어요."),
        }, 200
    target_info = _transfer_target_info(target_team, target_manager_name, target_role)
    if hotfix:
        return {
            'success': True,
            'hotfix': True,
            'message': '도면이 바로 반영되었습니다. 생산·시공 단계라 영업 확인 없이 최종 도면이 됩니다. '
                       f'[{target_info}]·생산팀에 알림이 전송되었습니다.',
            'info': '잘못 보냈으면 전달 취소 대신 고친 도면을 다시 보내 교체하세요.',
            'changed': changed,
        }, 200
    return {
        'success': True,
        'message': f'도면이 전달되었습니다. [{target_info}]에 알림이 전송되었습니다. (확정 대기 상태)',
        'info': '담당자가 수령 확인을 하면 다음 단계로 진행됩니다.'
    }, 200
