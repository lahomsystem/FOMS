"""도면 전달의 주소."""

import copy
import logging

from flask import jsonify, session
from sqlalchemy.orm.attributes import flag_modified

from foms.areas.drawing_base.service.final_drawing_gate import is_final_upload_entry
from foms.areas.drawing_base.service.gate_followups import invalidate_after_drawing_transfer
from foms.areas.drawing_base.service.key_safety import history_referenced_keys, split_deletable_keys
from foms.areas.drawing_base.service.notice_target import drawing_notice_target
from foms.areas.drawing_base.service.transfer import is_drawing_hotfix_stage
from foms.areas.drawing_confirm.service.remove_one import drop_removed, removed_keys_since_latest_transfer
from foms.core.auth import get_user_by_id, log_access, login_required
from foms.core.db import get_db
from foms.core.notify import invalidate_badge_cache_for_user_ids, resolve_notification_recipient_user_ids
from foms.services.audit_message_display import describe_order_action
from foms.services.auth.partner_scope import is_partner_sd
from foms.services.common.dashboard_cache import (
    DASHBOARD_FAMILY_DRAWING,
    DASHBOARD_FAMILY_ORDERS,
    invalidate_dashboard_families,
)
from foms.services.datetime_kst import now_utc_naive
from foms.services.erp_policy import can_modify_domain
from foms.services.error_logging import log_handled_exception
from foms.services.files.purge_policy import ATTACHMENT_PURGE_GRACE
from foms.services.notifications.push_sender import enqueue_push_for_notification
from foms.services.notifications.realtime_notifications import (
    emit_erp_notification_to_users,
    emit_production_drawing_changed,
)
from foms.services.notifications.recipients import fan_out_new_notification
from foms.services.orders.audit_order_context import order_audit_context
from foms.services.orders.manager_names import order_manager_label
from foms.services.orders.revision import lock_order_row
from foms.services.production.part_steps_sync import TRIGGER_TRANSFER_CANCEL, sync_steps_in_drawing_write
from foms.services.sidefx_outbox import enqueue_side_effect
from models import Notification, OrderAttachment, OrderEvent

logger = logging.getLogger(__name__)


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
                except Exception:  # noqa: BLE001 — 번호를 못 읽으면 취소할 수 없는 것으로 본다
                    logger.warning('마지막 전달 실행자 번호를 못 읽음', exc_info=True)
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
        # 그 전달 뒤에 [빼기]로 뺀 도면은 되살리지 않는다.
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
        # 되살린 목록으로 파트 공정 칸을 같은 사본에서 맞춘다(생산·시공 단계만).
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
        invalidate_dashboard_families(DASHBOARD_FAMILY_DRAWING, DASHBOARD_FAMILY_ORDERS)
        invalidate_after_drawing_transfer()  # 2a-2: 첨부 개수·생산/시공 패널도 같은 답

        # 커밋 후: push/badge/realtime(전달 알림 finalize 미러). 실패해도 취소 결과 불침해.
        if cancel_notif is not None:
            try:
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
    except Exception as e:  # noqa: BLE001 — 무엇이 나도 되감고 500 으로 답한다
        log_handled_exception("cancel-transfer")
        if db is not None:
            db.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500
