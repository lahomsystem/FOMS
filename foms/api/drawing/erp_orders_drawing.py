"""
ERP 주문 도면 전달/취소/창구 업로드 API. (Phase 4-5b, 4-5c)
erp.py에서 분리: transfer-drawing, cancel-transfer, drawing-gateway-upload.
"""
import copy
import json
import logging
from datetime import datetime

from flask import Blueprint, request, jsonify, session
from sqlalchemy.orm.attributes import flag_modified

logger = logging.getLogger(__name__)

from db import get_db
from models import Order, OrderAttachment, Notification, OrderEvent
from foms.web.auth import login_required, get_user_by_id, log_access
from foms.services.audit_message_display import describe_order_action
from foms.services.auth.partner_scope import is_partner_sd
from foms.services.partners.item_options import ItemOptionsError, prepare_review_options
from foms.services.partners.notify import notify_partner_drawing_ready
from foms.services.common.table_version_counter import mark_tables_dirty
from foms.services.error_logging import log_handled_exception
from foms.services.orders.audit_order_context import order_audit_context
from foms.services.datetime_kst import now_utc_naive
from foms.api.notifications import (
    resolve_notification_recipient_user_ids,
    invalidate_badge_cache_for_user_ids,
)
from foms.services.notifications.realtime_notifications import (
    emit_erp_notification_to_users,
    emit_production_drawing_changed,
)
from foms.services.notifications.drawing_notice_target import drawing_notice_target
from foms.services.notifications.facts import make_facts
from foms.services.notifications.recipients import fan_out_new_notification
from foms.services.erp_permissions import erp_edit_required
from foms.services.files.list_thumb_schedule import schedule_list_thumbs
from foms.services.files.part_thumb_schedule import part_thumb_worker_enabled, schedule_part_thumbs
from foms.services.production.part_board import is_part_thumb_image
from foms.services.files.purge_policy import ATTACHMENT_PURGE_GRACE
from foms.services.erp_policy import (
    can_modify_domain,
    can_transfer_drawing,
    get_assignee_ids,
    has_pending_unchecked_drawing_revision_requests,
)
from foms.services.orders.confirm_drawing_gate import effective_drawing_status
from foms.services.orders.drawing_gate_followups import invalidate_after_drawing_transfer
from foms.services.orders import regional_auto_share as regional_share_svc
from foms.services.orders.team_labels import team_label
from foms.services.drawing_confirm_cleanup import finalize_drawing_files_on_confirm
from foms.services.orders.as_drawing import is_as_drawing_stage
from foms.services.orders.drawing_blank_sheet import NO_SHEET_TO_SEND_MESSAGE, blank_sheet_ids
from foms.services.orders.drawing_transfer import (
    clean_sheet_id,
    is_drawing_hotfix_stage,
    materialize_pending_snapshot,
    materialize_transfer_attachments,
    order_by_wizard_sheets,
)
from foms.services.orders.drawing_fix_transfer import (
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
from foms.services.orders.drawing_transfer_plan import changed_detail, changed_numbers, keep_current_plan, plan_transfer_files
from foms.services.orders.final_drawing_gate import (
    FINAL_UPLOAD_FLAG,
    final_drawing_progress,
    is_final_upload,
    is_final_upload_entry,
    keep_current_files,
)
from foms.services.orders.drawing_hotfix_factory import apply_hotfix_factory, check_hotfix_factory
from foms.services.orders.final_pen_guard import pen_loss_refusal
from foms.services.orders.final_pen_save import keep_picked_identity
from foms.services.orders.drawing_key_safety import history_referenced_keys, split_deletable_keys
from foms.services.orders.drawing_item_keep import keep_items, manual_pairs, sure_pairs
from foms.services.orders.drawing_remove_one import drop_removed, removed_keys_since_latest_transfer
from foms.services.orders.drawing_revision_files import is_revision_reference_key
from foms.services.orders.revision import execute_single_order_write, lock_order_row
from foms.services.production import floor_alarm
from foms.services.production.drawing_item_link import check_item_links, write_item_links
from foms.services.production.part_steps_sync import (
    TRIGGER_TRANSFER,
    TRIGGER_TRANSFER_CANCEL,
    sync_steps_in_drawing_write,
)
from foms.services.orders.upload_ticket import _file_type as attachment_file_type  # 확장자→image/video/file (첨부 정본과 같은 규칙)
from foms.services.sidefx_outbox import enqueue_side_effect
from foms.services.storage import get_storage
from foms.api.files import build_file_view_url, build_file_download_url
from foms.services.orders.manager_names import order_manager_label
from foms.services.notifications import remake_notice
from foms.services.orders import remake_state

erp_orders_drawing_bp = Blueprint(
    'erp_orders_drawing',
    __name__,
    url_prefix='/api/orders',
)

#: REV-00 receipt scope 용 정책 id(전달·작업실 대기 전달 공용). 버전 올림은 엔진이 한다.
DRAWING_TRANSFER_POLICY_ID = 'DRAWING_TRANSFER'

#: 생산·시공 단계 바로 반영 때 고객컨펌 완료 이력에 남기는 표시·메모 — 영업이 누른 확정과 갈라 읽는다.
DRAWING_HOTFIX_AUTO_CONFIRM = 'DRAWING_HOTFIX'
DRAWING_HOTFIX_CONFIRM_NOTE = '생산·시공 단계 — 도면팀 바로 반영(영업 확인 생략)'


def _apply_hotfix_confirm(s_data, *, now_str, user_id, user_name):
    """생산·시공 단계 전달을 바로 최종 도면으로 만든다(영업 고객컨펌 완료 생략, 2026-10-27 결정).

    전달 이력 끝 ``TRANSFER``(hotfix) 뒤에 ``CONFIRM_RECEIPT``(auto_confirm)를 붙이고 도면 상태를
    ``CONFIRMED`` 로 둔다 — 고객컨펌 완료 라우트(``erp_orders_draftsman``)와 같은 흔적이라 생산
    도면 게이트·확정본 목록·옛 도면 빼기가 그대로 읽는다. 단계는 건드리지 않는다.
    ``TRANSFERRED`` 를 거치지 않으므로 [전달 취소] 대상이 아니다.
    """
    final_files, _deleted = finalize_drawing_files_on_confirm(None, 0, s_data)
    history = list(s_data.get('drawing_transfer_history') or [])
    history.append({
        'action': 'CONFIRM_RECEIPT',
        'at': now_str,
        'by_user_id': user_id,
        'by_user_name': user_name,
        'note': DRAWING_HOTFIX_CONFIRM_NOTE,
        'auto_confirm': DRAWING_HOTFIX_AUTO_CONFIRM,
        'files': final_files,
        'files_count': len(final_files),
    })
    s_data['drawing_transfer_history'] = history
    s_data['drawing_status'] = 'CONFIRMED'
    s_data['drawing_confirmed_at'] = datetime.now().isoformat()
    s_data['drawing_confirmed_by'] = user_name


def _hotfix_production_detail(current_user, user_name, *, answered_revision, changed=None, note=''):
    """생산 변경 알림 본문 — 도면팀이 스스로 고친 것과 영업 수정 요청에 답한 것을 가른다.

    뒤에 바뀐 도면 번호 · 메모를 붙인다(설계서 2026-11-25 §6 — "도면 2 바뀜 · 메모: …", 없으면 지금 글 그대로).
    """
    team = (getattr(current_user, 'team', None) or '').strip().upper()
    who = f"{'도면팀 ' if team == 'DRAWING' else ''}{user_name} 님이"
    how = f"영업 수정 요청을 {who} 반영해" if answered_revision else f"{who} 고쳐"
    detail = changed_detail(changed, note)
    return f"{how} 바로 최종 도면이 됐습니다. 새 도면으로 만들어 주세요" + (f". {detail}" if detail else "")


def _transfer_target_info(target_team, target_manager_name, target_role) -> str:
    """도면 전달 완료 안내 글의 "[…]에 알림이 전송되었습니다" 칸 — 알림 줄의 받는 쪽과 같게 적는다.

    CS 팀이면 팀 이름, 이름만 있으면 "영업팀 - 이름", 영업팀 전체에 이름을 더한 알림(직접 등록 프리랜서 — 2026-12-02 사장님 답 186)이면
    "영업팀 전체 · 이름", 이름이 없으면 "관리자" · "영업팀". 관리자를 더한 알림('양산' 주문)은 뒤에 " · 관리자".

    Args:
        target_team: 알림 줄 ``target_team``.
        target_manager_name: 알림 줄 ``target_manager_name``.
        target_role: 알림 줄 ``target_role``.

    Returns:
        괄호 안에 넣을 글.
    """
    if target_team == 'CS':
        info = team_label(target_team)
    elif target_manager_name:
        info = f"영업팀 전체 · {target_manager_name}" if target_team == 'SALES' else f"영업팀 - {target_manager_name}"
    else:
        info = "관리자" if target_role else "영업팀"
    if target_role and target_manager_name:
        info += " · 관리자"
    return info


#: 발주 PUSH 이력(``channeltalk_push_drawing``)에 남기는 "그 뒤 도면이 바뀜" 시각 필드.
#: 다음 발주 PUSH 가 이력 dict 를 새로 만들므로 다시 보내면 저절로 사라진다.
ORDER_PUSH_STALE_FIELD = 'stale_drawing_at'


def _mark_order_push_stale(s_data, old_files, updated_files, now_str):
    """발주 PUSH 뒤에 현재 도면 목록이 바뀌었으면 PUSH 이력에 바뀐 시각을 남긴다.

    발주 PUSH 는 그때의 도면 첨부를 공장 방에 보낸다. 그 뒤 재전달로 목록이 바뀌어도
    아무 표시가 없어 공장이 옛 도면으로 일했다(2026-10-02 주문 5407). 주문 화면의 발주 PUSH
    흔적 칩이 이 필드를 읽어 "도면 바뀜 — 다시 보내기"를 띄운다.
    """
    push = s_data.get('channeltalk_push_drawing')
    if not isinstance(push, dict) or not push.get('pushed'):
        return
    old_keys = [((f or {}).get('key') or '').strip() for f in old_files]
    new_keys = [((f or {}).get('key') or '').strip() for f in updated_files]
    if old_keys == new_keys:
        return
    marked = dict(push)
    marked[ORDER_PUSH_STALE_FIELD] = now_str
    s_data['channeltalk_push_drawing'] = marked


def _register_transfer_drawing_files(db, s_data, order_id, actor_uid, *, new_files, old_files, updated_files, now_str):
    """새 도면 파일을 도면 목록 · 주문 첨부 행에 등록한다(``s_data`` 를 제자리에서 고친다)."""
    if new_files:
        s_data['drawing_current_files'] = updated_files
        _mark_order_push_stale(s_data, old_files, updated_files, now_str)
        new_keys = [((f or {}).get('key') or '').strip() for f in new_files]
        new_keys = [k for k in new_keys if k]
        if new_keys:
            # HB-S1: query-level update() 는 ORM 세션 훅이 못 본다 — 커밋 시점
            # 테이블 버전 카운터 증가 대상으로 직접 등재한다.
            mark_tables_dirty(db, 'order_attachments')
            db.query(OrderAttachment).filter(
                OrderAttachment.order_id == order_id,
                OrderAttachment.storage_key.in_(new_keys)
            ).update(
                {OrderAttachment.category: 'drawing'},
                synchronize_session=False
            )

            # 위 UPDATE 는 **이미 있는 행**의 category 만 바꾼다. 도면 마법사 산출물
            # (``orders/<id>/drawing_wizard/exports/``)은 첨부 행 자체가 없어(저장/전달 분리
            # dc81a5658) 대상 0건으로 조용히 지나갔고, 주문 '도면' 탭(정본 =
            # OrderAttachment category='drawing', foms/api/files/order_routes.py)은 전달·수령확정
            # 뒤에도 영구 공백이었다. 전달은 도면이 그 정본에 등록되는 유일한 시점이므로
            # 여기서 행 없는 key 를 만든다(고객컨펌 완료는 파일을 지우지 않고 이 전달이 계산한
            # drawing_current_files 를 그대로 확정한다 — 2026-09-29).
            existing_keys = {
                row[0] for row in db.query(OrderAttachment.storage_key).filter(
                    OrderAttachment.order_id == order_id,
                    OrderAttachment.storage_key.in_(new_keys),
                ).all()
            }
            for nf in new_files:
                nf_key = ((nf or {}).get('key') or '').strip()
                if not nf_key or nf_key in existing_keys:
                    continue
                nf_name = (((nf or {}).get('filename') or '').strip()
                           or nf_key.rsplit('/', 1)[-1])
                db.add(OrderAttachment(
                    order_id=order_id,
                    filename=nf_name[:255],
                    file_type=attachment_file_type(nf_name),
                    category='drawing',
                    storage_key=nf_key,
                    file_size=0,
                    user_id=actor_uid,
                ))
                existing_keys.add(nf_key)



def _history_mode(mode, *, one_file_retransfer: bool, targets: list, sheet_numbers: list, picked_numbers=None) -> str:
    """전달 이력에 적는 방식 — '추가'로 보냈어도 옛 도면이 바뀌었으면 '교체'로 적는다. 파일마다 자리를 골랐으면(``picked_numbers`` 가
    None 이 아님) 실제로 바뀐 도면이 있는지만 본다."""
    if picked_numbers is not None and mode != 'REPLACE_ALL':
        return 'REPLACE' if picked_numbers else 'APPEND'
    if (mode or 'APPEND').upper() == 'APPEND' and (sheet_numbers or (one_file_retransfer and not targets)):
        return 'REPLACE'
    return mode if mode else ('REPLACE' if targets or sheet_numbers else 'APPEND')


def _notify_remake_to_factory(db, order, actor_user_id):
    """고친 장 전달로 재시공이 공장으로 넘어가면 반장 ERP 알림 한 번(설계서 2026-12-16-remake-one-item §4).

    커밋 뒤에 부른다 — 알림이 실패해도 전달 쓰기는 그대로다(notify 가 예외를 삼키고, 여기서도 한 번 더 막는다).
    """
    try:
        cycle = remake_state.current_cycle(order.structured_data) or {}
        names = [str(i.get('name') or '') for i in (cycle.get('items') or []) if isinstance(i, dict)]
        remake_notice.notify(db, order, remake_notice.TYPE_TO_FACTORY, no=int(cycle.get('no') or 0),
                             items=names, actor_user_id=actor_user_id)
    except Exception:  # noqa: BLE001 - 알림 실패는 도면 전달과 무관
        log_handled_exception("remake to-factory notice after drawing transfer")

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
    ``final_upload``, 파일마다 바꿀 도면(``files[].replace_of``)은 모든 단계가 같은 교체 규칙. 바로 반영의 메모 · 공장 요청 검사 ·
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
    picks = {} if keep_current else manual_picks(new_files, collect_picks(files or []), old_files)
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
        picks=picks,
    )
    if plan.error:
        if plan.error_code:   # 파일마다 고른 도면이 겹침(같은 도면 두 번 · 이번 시트 새 판이 이미 바꾸는 도면) — 400 PICK_TARGET
            return refusal(400, plan.error_code, plan.error)
        return {'success': False, 'message': plan.error}, 400
    mode, is_retransfer, other_sheet_only = plan.mode, plan.is_retransfer, plan.other_sheet_only
    replace_target_keys = plan.replace_target_keys   # 파일마다 고른 전달은 실제로 바뀐 옛 도면(이력 화면이 이름과 그림을 보인다)
    updated_files = plan.updated_files
    replaced_target_numbers = plan.replaced_numbers
    sheet_replaced_numbers = plan.sheet_replaced_numbers
    # 제품마다 시공일이 다른 주문 — 올린 도면마다 어느 제품 도면인지(12-24). 적기는 신원 이어받기 뒤 같은 사본에.
    refused, item_links = check_item_links(order, s_data, item_links, new_files=new_files, updated_files=updated_files)
    if refused is not None:
        return refused
    # 펜으로 적어 저장한 최종 도면이 이번 전달로 빠지면 한 번 되묻는다(2026-12-28 주문 6669 — final_pen_guard).
    if (hotfix or final_upload) and (refused := pen_loss_refusal(old_files, updated_files, new_files, ack_worked)):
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
        'mode': _history_mode(mode, one_file_retransfer=is_retransfer and not other_sheet_only and len(old_files) <= 1,
                              targets=replace_target_keys, sheet_numbers=sheet_replaced_numbers,
                              picked_numbers=replaced_target_numbers if picks else None),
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
    pairs = sure_pairs(plan, old_files, new_files, picks)
    if final_upload and not hotfix:   # 손 파일로 최종 도면을 바꿔도 그 장의 신원 · 공장 지정을 이어받는다(펜 저장과 같은 길)
        keep_picked_identity(manual_pairs(pairs, new_files), old_files)(s_data)
    fix_result = None
    if hotfix:
        # 같은 사본에서 — 고치는 중 풀림 · 파일 이어받기 · 손 처리 풀기(생산) · 패킹 줄 체크 풀기(설계서 2026-11-25 §3-4 ~ §3-7).
        fix_result = apply_fix_writes(
            db, order, s_data, plan=plan, old_files=old_files, picks=picks, marks=marks, user=current_user,
            by_name=user_name, at_iso=now_utc_naive().isoformat() + '+00:00',
        )
        apply_hotfix_factory(db, order, s_data, current_user, factory_items)
    keep_items(s_data, pairs=pairs, old_files=old_files, new_files=new_files)   # 바뀌는 도면의 제품을 이어받는다 — 고른 제품이 이긴다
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
    from foms.services.common.dashboard_cache import DASHBOARD_FAMILY_DRAWING, DASHBOARD_FAMILY_ORDERS, invalidate_dashboard_families

    invalidate_dashboard_families(DASHBOARD_FAMILY_DRAWING, DASHBOARD_FAMILY_ORDERS)
    if hotfix:
        # 바로 반영은 도면 상태가 확정으로 바뀐다 — 생산 도면 게이트·시공 화면도 새 답을 본다.
        from foms.services.common.dashboard_cache import DASHBOARD_FAMILY_CONSTRUCTION, DASHBOARD_FAMILY_PRODUCTION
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
    from foms.services.notifications.push_sender import enqueue_push_for_notification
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


@erp_orders_drawing_bp.route('/<int:order_id>/transfer-drawing', methods=['POST'])
@login_required
def api_order_transfer_drawing(order_id):
    """도면 전달 처리 (단계 변경 없이 전달 정보만 기록)"""
    db = None
    try:
        data = request.get_json() or {}
        db = get_db()
        # 첫 조회부터 행 잠금 — 판정·계산을 잠금 뒤 최신 값 위에서 한다(2a-1②).
        order = lock_order_row(db, order_id)
        if not order:
            return jsonify({'success': False, 'message': '주문을 찾을 수 없습니다.'}), 404

        current_user = get_user_by_id(session.get('user_id'))

        # 도면 마법사 [저장]본(pending) 병합 — 재업로드 없이 저장된 대기 도면을 함께 전달.
        # pending_sheet_ids 가 오면 해당 대기 시트의 {key, filename} 을 파일 목록에 병합하고,
        # 그 sheet_id 들만 스냅샷 저장 + pending 제거를 전달 쓰기에 싣는다(없으면 기존 동작 불변).
        from foms.api.drawing.wizard import delete_stale_version_files, stage_pending_snapshot, transfer_pending_as
        pending_sheet_ids = [str(x) for x in (data.get('pending_sheet_ids') or []) if str(x)]
        # 완료 주문 AS 도면(설계서 2026-11-11-as-drawing-after-completion §6.3): 마법사 [저장] 창
        # '도면 발송'은 AS 도면 보내기로 잇는다 — 원래 최종 도면은 바뀌지 않는다(transfer-pending 과 같은 길).
        if pending_sheet_ids and is_as_drawing_stage(order):
            return transfer_pending_as(db, order, current_user, data.get('note', ''))
        manual_files = list(data.get('files') or [])
        sheet_targets = data.get('sheet_targets') if isinstance(data.get('sheet_targets'), dict) else {}
        pending_files = []
        if pending_sheet_ids:
            wanted = set(pending_sheet_ids)
            pending_files = [
                {'key': p['key'], 'filename': p['filename'], 'sheet_id': p['sheet_id'], 'sig': p.get('sig') or '',
                 'replace_of': sheet_targets.get(p['sheet_id'])}
                for p in materialize_pending_snapshot(order)
                if p['sheet_id'] in wanted
            ]
            # 그림 없는 빈 시트는 서버가 한 번 더 뺀다(설계서 2026-12-16-blank-drawing-sheets). 시트를 못 찾으면 빼지 않는다.
            blank = blank_sheet_ids(order.structured_data, [p['sheet_id'] for p in pending_files])
            if blank:
                pending_files = [p for p in pending_files if p['sheet_id'] not in blank]
                pending_sheet_ids = [x for x in pending_sheet_ids if x not in blank]
                if not pending_files and not manual_files:
                    db.rollback()   # 처음 조회에서 잡은 행 잠금을 푼다
                    return jsonify({'success': False, 'message': NO_SHEET_TO_SEND_MESSAGE}), 400
        # 저장된 대기 도면(primary)을 앞에, 직접 올린 파일(supplementary)을 뒤에 둔다.
        files = pending_files + manual_files
        stale_keys = []
        # 협력사 주문: 도면팀이 전달 창에서 고친 옵션(설계서 2026-11-03-partner-statement §5.3) — 검사는 지금,
        # 쓰기는 전달 쓰기와 같은 트랜잭션(prepare_structured)에서.
        try:
            review = prepare_review_options(db, order, data.get('partner_options'))
        except ItemOptionsError as exc:
            db.rollback()
            return jsonify({'success': False, 'message': str(exc)}), 400
        prepare = None
        if pending_sheet_ids or review:
            def prepare(sd):
                if pending_sheet_ids:
                    stage_pending_snapshot(sd, order_id, current_user,
                                           sheet_ids=pending_sheet_ids, stale_keys=stale_keys)
                if review:
                    review(sd, session.get('user_id'))

        payload, status = perform_drawing_transfer(
            db, order, order_id, current_user, session.get('user_id'),
            note=data.get('note', ''),
            mode=data.get('mode') or '',
            files=files,
            is_retransfer=bool(data.get('is_retransfer')),
            replace_target_key=data.get('replace_target_key') or '',
            replace_target_keys=data.get('replace_target_keys') or [],
            emergency_override=bool(data.get('emergency_override')),
            override_reason=data.get('override_reason') or '',
            prepare_structured=prepare,
            ack_worked=data.get('ack_worked'),   # 보내기 전 확인 창에서 물어본 도면 열쇠 목록
            ack_order_made=bool(data.get('ack_order_made')),
            sheet_factories=data.get('sheet_factories'), keep_current=bool(data.get('keep_current')),
            item_links=data.get('item_links'),
        )
        if payload.get('success') and stale_keys:
            delete_stale_version_files(stale_keys)  # 커밋 뒤에만
        return jsonify(payload), status
    except Exception:
        log_handled_exception("transfer-drawing")
        if db is not None:
            try:
                db.rollback()
            except Exception as rb_err:
                logger.warning("transfer-drawing: rollback failed: %s", rb_err, exc_info=True)
        return jsonify({'success': False, 'message': '도면을 전달하지 못했습니다. 잠시 뒤 다시 해 주세요.'}), 500


@erp_orders_drawing_bp.route('/<int:order_id>/cancel-transfer', methods=['POST'])
@login_required
def api_order_cancel_transfer(order_id):
    """도면 전달 취소 (도면팀/관리자)
    수정 요청 후 재전달한 경우, 이번 전달에서 '새로 올린 파일'만 회수하고
    이전 상태(RETURNED 또는 PENDING)로 복원한다.

    행과 파일을 따로 판정한다(M7): 새로 들여온 key 의 첨부 **행**은 복원 현재본·남은 이력이
    가리키지 않으면 지우고(고객 링크·생산 화면에서 숨김), **파일**은 공통 판정
    (:func:`split_deletable_keys`, scope='drawing')이 지워도 된다고 한 것만 7일 유예로
    STORAGE_DELETE 예약한다. 실제 삭제 때 핸들러가 한 번 더 확인한다.
    """
    db = None
    try:
        db = get_db()
        # 첫 조회부터 행 잠금(FOR UPDATE) — 아래 직접 버전 올림이 이 잠금 아래에서 일어난다.
        order = lock_order_row(db, order_id)
        if not order:
            return jsonify({'success': False, 'message': '주문을 찾을 수 없습니다.'}), 404

        s_data = copy.deepcopy(order.structured_data or {})
        current_user = get_user_by_id(session.get('user_id'))
        if not current_user:
            return jsonify({'success': False, 'message': '사용자 정보를 찾을 수 없습니다.'}), 401

        can_cancel = False
        if current_user.role == 'ADMIN':
            can_cancel = True
        elif can_modify_domain(current_user, order, 'DRAWING_DOMAIN', False, None):
            can_cancel = True
        else:
            latest_transfer = None
            for h in reversed(list(s_data.get('drawing_transfer_history', []) or [])):
                if isinstance(h, dict) and h.get('action') == 'TRANSFER':
                    latest_transfer = h
                    break
            if latest_transfer:
                try:
                    can_cancel = int(latest_transfer.get('by_user_id')) == int(current_user.id)
                except Exception:
                    can_cancel = False

        if not can_cancel:
            return jsonify({'success': False, 'message': '권한이 없습니다. (관리자/지정 도면담당/마지막 전달 실행자만 가능)'}), 403

        history = list(s_data.get('drawing_transfer_history', []))
        # 최종 도면 올림(고객컨펌 단계 · 영업 확정 뒤)은 확정 상태 그대로 취소한다 — 도면 상태는 CONFIRMED 로 남는다.
        last_entry = next((h for h in reversed(history) if isinstance(h, dict)), None)
        final_cancel = (s_data.get('drawing_status') == 'CONFIRMED' and is_final_upload_entry(last_entry))
        if s_data.get('drawing_status') != 'TRANSFERRED' and not final_cancel:
            return jsonify({'success': False, 'message': "확정 대기('TRANSFERRED') 상태에서만 취소할 수 있습니다."}), 400

        current_files = list(s_data.get('drawing_current_files', []) or [])

        # ── 1. 취소할 최신 TRANSFER 이력 탐색 ──────────────────────────────────
        latest_transfer_idx = None
        latest_transfer_entry = None
        for idx in range(len(history) - 1, -1, -1):
            h = history[idx]
            if isinstance(h, dict) and h.get('action') == 'TRANSFER':
                latest_transfer_idx = idx
                latest_transfer_entry = h
                break

        # ── 2. 이번 전달에서 새로 올린 파일 키 목록 파악 ──────────────────────
        # transfer_info['files'] = 이번 전달에서 올린 신규 파일만 기록됨
        newly_uploaded_keys = set()
        transfer_mode = 'APPEND'
        if latest_transfer_entry:
            transfer_mode = (latest_transfer_entry.get('mode') or 'APPEND').upper()
            for tf in (latest_transfer_entry.get('files') or []):
                if isinstance(tf, dict):
                    k = (tf.get('key') or '').strip()
                    if k:
                        newly_uploaded_keys.add(k)

        # ── 3. drawing_current_files 복원 ──────────────────────────────────────
        # transfer_info에 저장된 previous_current_files로 정확히 복원.
        # (이전 버전 호환: 없으면 APPEND 모드에서는 새 파일만 제거하는 방식으로 폴백)
        if latest_transfer_entry and isinstance(latest_transfer_entry.get('previous_current_files'), list):
            restored_files = list(latest_transfer_entry['previous_current_files'])
        elif transfer_mode == 'APPEND':
            restored_files = [
                f for f in current_files
                if isinstance(f, dict) and (f.get('key') or '').strip() not in newly_uploaded_keys
            ]
        else:
            restored_files = []
        # 그 전달 뒤에 [빼기]로 뺀 도면은 되살리지 않는다(설계서 2026-12-08 컨펌 전 도면 한 장 빼기).
        restored_before_drop = bool(restored_files)
        restored_files = drop_removed(restored_files, removed_keys_since_latest_transfer(history))

        # ── 4. 히스토리에서 최신 TRANSFER 제거 ──────────────────────────────────
        removed_transfer = False
        if latest_transfer_idx is not None:
            history.pop(latest_transfer_idx)
            removed_transfer = True

        # ── 5. 이전 상태로 복원 ──────────────────────────────────────────────────
        # 취소한 TRANSFER 를 뺀 이력을 역순 스캔해 그 직전 상태로 되돌린다.
        # 남은 최신 액션이 TRANSFER 면 **이전 전달본이 그대로 살아있다**(복원된
        # drawing_current_files 에도 그 파일이 남는다) — 예전에 여기서 PENDING 을 넘겨
        # 영업의 고객컨펌 완료 버튼이 사라졌다(버튼 게이트가 TRANSFERRED 전용).
        # 수정요청 취소 경로의 _resolve_revision_restore_status 와 같은 규칙이다.
        restore_status = 'CONFIRMED' if final_cancel else 'PENDING'
        restored_transfer = None
        for h in reversed(history):
            if final_cancel:   # 확정은 그대로 — 남은 마지막 전달만 찾는다
                if isinstance(h, dict) and h.get('action') == 'TRANSFER':
                    restored_transfer = h
                    break
                continue
            if not isinstance(h, dict):
                continue
            prev_action = h.get('action')
            if prev_action == 'REQUEST_REVISION':
                restore_status = 'RETURNED'
                break
            elif prev_action == 'CONFIRM_RECEIPT':
                restore_status = 'CONFIRMED'
                break
            elif prev_action == 'TRANSFER':
                restore_status = 'TRANSFERRED'
                restored_transfer = h
                break

        # 빼기로 걸러 낸 뒤 도면이 0장인데 도면이 있는 상태(전달됨·돌려보냄·확정)로 돌아가면
        # 도면 없는 TRANSFERRED 가 남는다 — 아무것도 바꾸지 않고 거절한다(위에서 바꾼 것은 지역 사본뿐).
        if restored_before_drop and not restored_files and restore_status != 'PENDING':
            db.rollback()
            return jsonify({'success': False, 'message': '전달을 취소하면 남는 도면이 없어요. 전달 취소 대신 고친 도면을 다시 보내 주세요.'}), 409

        if not final_cancel:
            s_data['drawing_status'] = restore_status
            s_data['drawing_transferred'] = (restore_status == 'TRANSFERRED')
        s_data['drawing_current_files'] = restored_files
        s_data['last_drawing_transfer'] = restored_transfer
        s_data['drawing_transfer_history'] = history
        # 되살린 목록으로 파트 공정 칸을 같은 사본에서 맞춘다(생산·시공 단계만, 설계서 §15.5 ②).
        sync_steps_in_drawing_write(db, order, s_data, actor_user_id=current_user.id,
                                    trigger=TRIGGER_TRANSFER_CANCEL)

        # ── 6. 회수 대상: 행과 파일을 따로 판정(M7) ──────────────────────────────
        # 행: 새로 들여온 key 중 복원 현재본에도 남은 이력에도 없는 것의 첨부 행만 지운다
        #     (남은 이력만 가리키는 행은 superseded 규칙으로 이미 숨는다).
        # 파일: 취소 뒤(s_data)에도 아무도 안 쓰는 것만 — 마법사 pending·versions·다른 살아
        #     있는 첨부 행이 쓰면 보존. 이번에 지우는 행은 "쓰는 행"으로 치지 않는다.
        still_referenced = history_referenced_keys(s_data)
        row_delete_keys = {k for k in newly_uploaded_keys if k not in still_referenced}
        rows_to_delete = []
        if row_delete_keys:
            rows_to_delete = db.query(OrderAttachment).filter(
                OrderAttachment.order_id == order_id,
                OrderAttachment.storage_key.in_(sorted(row_delete_keys)),
            ).all()
        file_candidates = set(newly_uploaded_keys)
        for row in rows_to_delete:
            if row.thumbnail_key:
                file_candidates.add(row.thumbnail_key)
        storage_keys_for_outbox, _retained = split_deletable_keys(
            db, order_id, s_data, file_candidates, scope='drawing',
            exclude_attachment_ids=[row.id for row in rows_to_delete],
        )
        for row in rows_to_delete:
            db.delete(row)
        deleted_files_count = len(storage_keys_for_outbox & newly_uploaded_keys)

        order.structured_data = s_data
        flag_modified(order, 'structured_data')
        # 회수 파일이 없어도 버전을 올린다 — 그 전에 연 폼의 If-Match 가 409 를 받게(2a-1②).
        order.mutation_version = (order.mutation_version or 0) + 1
        cancel_context = order_audit_context(order)
        log_access(
            describe_order_action(
                order_id=order_id, action="DRAWING_DELIVERY_CANCELED",
                note=f"{restore_status} 복귀", **cancel_context,
            ),
            session.get('user_id'),
            auto_commit=False,
            action="DRAWING_DELIVERY_CANCELED", target_type="order", target_id=int(order_id),
            detail={"restore_status": restore_status,
                    "deleted_files": deleted_files_count,
                    "restored_files": len(restored_files),
                    "history_cleaned": bool(removed_transfer), **cancel_context},
        )

        # ── 7. 회수 파일 R2 blob 삭제를 STORAGE_DELETE outbox 로 예약 ────────────
        # 동기 R2 삭제 금지 — sidefx worker/handler 가 소비한다(이 핸들러는 enqueue 만).
        # ORDER_EVENT 를 source 로 두어 one-of FK 매트릭스를 만족하고, business tx 가
        # rollback 되면 event·outbox 도 함께 rollback 된다(원자성).
        if storage_keys_for_outbox:
            purge_now = now_utc_naive()
            cancel_event = OrderEvent(
                order_id=order_id,
                event_type='DRAWING_TRANSFER_CANCELLED',
                payload={
                    'action': 'CANCEL_TRANSFER',
                    'restore_status': restore_status,
                    'deleted_keys': sorted(storage_keys_for_outbox),
                },
                created_by_user_id=session.get('user_id'),
            )
            db.add(cancel_event)
            db.flush()
            for object_key in sorted(storage_keys_for_outbox):
                enqueue_side_effect(
                    db,
                    source_domain='ORDER_EVENT',
                    source_id=cancel_event.id,
                    effect_type='STORAGE_DELETE',
                    payload={'object_key': object_key, 'order_id': order_id},
                    dedupe_key=f'drawing_cancel:{order_id}:{object_key}',
                    # 첨부 삭제와 같은 7일 유예 — 그 안에 다시 쓰이면 핸들러가 건너뛴다.
                    available_at=purge_now + ATTACHMENT_PURGE_GRACE,
                    now=purge_now,
                )

        # 전달취소 알림 → 영업(전달 알림과 동일 매니저 라우팅). 실패해도 취소는 진행(로그만).
        cancel_notif = None
        cancel_target_team = None
        cancel_target_manager = None
        cancel_target_role = None
        # 최종 도면 올림은 영업에 전달 알림을 보내지 않았다 — 취소 알림도 없다.
        if not final_cancel:
            try:
                _mgr = order_manager_label(s_data)
                _cust = (((s_data.get('parties') or {}).get('customer') or {}).get('name') or '').strip()
                cancel_target_team, cancel_target_manager, cancel_target_role = drawing_notice_target(
                    db, _mgr, partner=is_partner_sd(s_data), order_id=order_id)
                _msg = f"주문 #{order_id}" + (f" ({_cust})" if _cust else "") + " 도면 전달이 취소되었습니다."
                cancel_notif = Notification(
                    order_id=order_id,
                    notification_type='DRAWING_TRANSFER_CANCELLED',
                    target_team=cancel_target_team,
                    target_manager_name=cancel_target_manager,
                    target_role=cancel_target_role,
                    title='도면 전달 취소',
                    message=_msg,
                    created_by_user_id=session.get('user_id'),
                    created_by_name=current_user.name,
                    is_read=False,
                )
                db.add(cancel_notif)
                db.flush()
                fan_out_new_notification(db, cancel_notif, actor_user_id=session.get('user_id'))
            except Exception as _notif_err:
                cancel_notif = None
                logger.warning("cancel-transfer notification build failed: %s", _notif_err, exc_info=True)

        db.commit()
        if is_drawing_hotfix_stage(order):  # 생산 · 시공 단계에서 전달을 취소하면 확정 도면이 옛것으로 돌아간다 — 열린 판도 바꿔 끼운다
            emit_production_drawing_changed(order_id)
        # 도메인-스코프: 도면 전달 취소도 stage 무변경(drawing_status 복원만)
        # → 도면·주문 목록만 무효화.
        from foms.services.common.dashboard_cache import (
            DASHBOARD_FAMILY_DRAWING,
            DASHBOARD_FAMILY_ORDERS,
            invalidate_dashboard_families,
        )

        invalidate_dashboard_families(DASHBOARD_FAMILY_DRAWING, DASHBOARD_FAMILY_ORDERS)
        invalidate_after_drawing_transfer()  # 2a-2: 첨부 개수·생산/시공 패널도 같은 답

        # 커밋 후: push/badge/realtime(전달 알림 finalize 미러). 실패해도 취소 결과 불침해.
        if cancel_notif is not None:
            try:
                from foms.services.notifications.push_sender import enqueue_push_for_notification
                enqueue_push_for_notification(cancel_notif.id, db=db)
                _rids = resolve_notification_recipient_user_ids(
                    db, target_team=cancel_target_team,
                    target_manager_name=cancel_target_manager, include_admin=True, order_id=order_id,
                )
                invalidate_badge_cache_for_user_ids(_rids)
                emit_erp_notification_to_users(_rids, {
                    'notification_id': cancel_notif.id, 'order_id': order_id,
                    'notification_type': 'DRAWING_TRANSFER_CANCELLED',
                    'title': cancel_notif.title, 'message': cancel_notif.message,
                })
            except Exception as _fin_err:
                logger.warning("cancel-transfer notification finalize failed: %s", _fin_err, exc_info=True)

        status_label = ('확정 상태' if final_cancel
                        else '수정 요청 상태' if restore_status == 'RETURNED' else '작업중 상태')
        return jsonify({
            'success': True,
            'message': (f'도면 전달이 취소되었습니다. ({status_label}로 복귀, '
                        f'신규 업로드 파일 {deleted_files_count}개 회수 — 7일 뒤 삭제)')
        })
    except Exception:
        log_handled_exception("cancel-transfer")
        if db is not None:
            db.rollback()
        return jsonify({'success': False, 'message': '도면 전달을 취소하지 못했습니다. 잠시 뒤 다시 해 주세요.'}), 500


def _audit_drawing_gateway_upload(order, filename: str, key: str) -> None:
    """도면 창구 파일 업로드 1건을 구조화 감사로 남긴다.

    이 경로는 업무 트랜잭션이 없으므로(파일만 R2 로 올리고 메타를 돌려준다) 감사 기록은
    자기 커밋으로 남긴다.

    :param order: 대상 :class:`~models.Order`.
    :param filename: 업로드된 원본 파일명.
    :param key: R2 storage key.
    """
    context = order_audit_context(order)
    log_access(
        describe_order_action(
            order_id=order.id, action="DRAWING_GATEWAY_FILE_UPLOADED",
            note=filename, **context,
        ),
        session.get('user_id'),
        action="DRAWING_GATEWAY_FILE_UPLOADED", target_type="order", target_id=int(order.id),
        detail={"filename": filename, "storage_key": key, **context},
    )


@erp_orders_drawing_bp.route('/<int:order_id>/drawing-gateway-upload', methods=['POST'])
@login_required
@erp_edit_required
def api_drawing_gateway_upload(order_id):
    """도면 창구(수정요청) 파일 업로드 - 히스토리 표시용 파일만 저장."""
    try:
        if 'file' not in request.files:
            return jsonify({'success': False, 'message': '파일이 없습니다.'}), 400
        file = request.files['file']
        if not file or not file.filename:
            return jsonify({'success': False, 'message': '파일명이 없습니다.'}), 400

        db = get_db()
        order = db.query(Order).filter(Order.id == order_id).first()
        if not order:
            return jsonify({'success': False, 'message': '주문을 찾을 수 없습니다.'}), 404

        storage = get_storage()
        folder = f"orders/{order_id}/drawing_gateway/revisions"
        result = storage.upload_file(file, file.filename, folder)
        if not result.get('success'):
            return jsonify({'success': False, 'message': '파일 업로드 실패'}), 500

        key = result.get('key')
        filename = file.filename
        file_type = storage.get_file_type(filename)
        if file_type not in ('image', 'video'):
            file_type = 'file'

        _audit_drawing_gateway_upload(order, filename, key)

        return jsonify({
            'success': True,
            'file': {
                'key': key,
                'filename': filename,
                'file_type': file_type,
                'view_url': f"/api/files/view/{key}",
                'download_url': f"/api/files/download/{key}",
            }
        })
    except Exception:
        log_handled_exception("drawing-gateway/upload")
        return jsonify({'success': False, 'message': '파일을 올리지 못했습니다. 잠시 뒤 다시 해 주세요.'}), 500


@erp_orders_drawing_bp.route('/<int:order_id>/drawing-gateway/complete', methods=['POST'])
@login_required
@erp_edit_required
def api_drawing_gateway_complete(order_id):
    """Phase D: Direct R2 업로드 완료 후 파일 메타 반환 (히스토리 표시용)."""
    try:
        data = request.get_json(silent=True) or {}
        key = data.get('key')
        filename = data.get('filename')
        if not key or not filename:
            return jsonify({'success': False, 'message': 'key, filename 필수가 필요합니다.'}), 400

        # 부분 문자열 검사(`expected in key`)는 `foo/orders/<id>/drawing_gateway/…` 로 우회됐다.
        # 수정요청 저장과 같은 판정 함수 하나로 답한다(M5).
        if not is_revision_reference_key(order_id, key):
            return jsonify({'success': False, 'message': '유효하지 않은 key 경로입니다.'}), 400

        storage = get_storage()
        if not storage.object_exists(key):
            return jsonify({'success': False, 'message': '업로드된 파일을 찾을 수 없습니다. 먼저 PUT으로 업로드하세요.'}), 404

        db = get_db()
        order = db.query(Order).filter(Order.id == order_id).first()
        if not order:
            return jsonify({'success': False, 'message': '주문을 찾을 수 없습니다.'}), 404

        file_type = storage.get_file_type(filename)
        if file_type not in ('image', 'video'):
            file_type = 'file'

        _audit_drawing_gateway_upload(order, filename, key)

        return jsonify({
            'success': True,
            'file': {
                'key': key,
                'filename': filename,
                'file_type': file_type,
                'view_url': build_file_view_url(key),
                'download_url': build_file_download_url(key),
            }
        })
    except Exception:
        log_handled_exception("drawing-gateway/complete")
        return jsonify({'success': False, 'message': '파일을 올리지 못했습니다. 잠시 뒤 다시 해 주세요.'}), 500
