"""주문 목록에서 여러 건을 한꺼번에 처리하는 주소."""

from flask import current_app, flash, redirect, request, session, url_for

from foms.areas.order_list.service.copy import OrderCopyError, copy_orders_batch
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.audit_message_display import describe_field_change
from foms.services.datetime_kst import now_utc_naive
from foms.services.orders.audit_order_context import order_audit_context
from foms.services.orders.items_construction_gate import items_gate_blocks_locked
from foms.services.orders.logistics_overlay import close_logistics_before_main
from foms.services.orders.order_create import OrderCreateError
from foms.services.orders.state_axes import open_as_outranks_main_status_write
from foms.services.orders.status_constants import STATUS
from foms.services.request_utils import get_preserved_filter_args
from foms.web.auth import get_user_by_id, log_access, role_required
from foms.web.orders.listing import _form_owner_user_id
from models import Order


@login_required
@role_required(['ADMIN', 'MANAGER'])
def bulk_action():
    """선택된 주문에 대한 일괄 작업 (삭제/복사/상태 변경)."""
    action = request.form.get('action')
    selected_ids = request.form.getlist('selected_order')

    if not selected_ids:
        flash('작업할 주문을 선택해주세요.', 'warning')
        redirect_args = get_preserved_filter_args(request.args)
        return redirect(url_for('order_pages.index', **redirect_args))

    if not action:
        flash('수행할 작업을 선택해주세요.', 'warning')
        redirect_args = get_preserved_filter_args(request.args)
        return redirect(url_for('order_pages.index', **redirect_args))

    db = None
    current_user_id = session.get('user_id')
    processed_count = 0
    failed_count = 0

    try:
        db = get_db()
        if action == 'delete':
            order_ids = [int(order_id) for order_id in selected_ids]
            orders_by_id = {
                order.id: order
                for order in db.query(Order).filter(Order.id.in_(order_ids), Order.active_filter()).all()  # perf-ok
            }
            for order_id in selected_ids:
                order = orders_by_id.get(int(order_id))
                if order:
                    original_status = getattr(order, 'status', None)
                    # deleted_at 컬럼은 naive UTC 고정폭 규약(soft_delete._DELETED_AT_FORMAT)이다.
                    # 읽는 쪽(format_datetime_kst assume_utc_if_naive=True)이 다시 +9 하므로
                    # 여기에 KST 를 넣으면 화면이 9시간 미래를 말한다.
                    deleted_at = now_utc_naive().strftime('%Y-%m-%d %H:%M:%S')
                    setattr(order, 'status', 'DELETED')
                    setattr(order, 'original_status', original_status)
                    setattr(order, 'deleted_at', deleted_at)
                    log_access(f"주문 #{order_id} 삭제 (일괄 작업)", current_user_id, {"order_id": order_id})
                    processed_count += 1
                else:
                    failed_count += 1

        elif action == 'copy':
            # ORDER-COPY-01: raw Order() column clone 제거 → create_order 경유 fresh
            # identity(all-or-none). 하나라도 없거나 owner 정책 위반이면 전체 abort.
            actor = get_user_by_id(current_user_id)
            try:
                copied = copy_orders_batch(
                    db,
                    actor=actor,
                    order_ids=[int(order_id) for order_id in selected_ids],
                    requested_owner_user_id=_form_owner_user_id(request.form),
                )
            except (OrderCopyError, OrderCreateError) as copy_exc:
                db.rollback()
                flash(str(copy_exc), 'error')
                redirect_args = get_preserved_filter_args(request.args)
                return redirect(url_for('order_pages.index', **redirect_args))
            for original_id, new_order in copied:
                log_access(
                    f"주문 #{original_id}를 새 주문 #{new_order.id}로 복사 (일괄 작업)",
                    current_user_id,
                    {"original_order_id": original_id, "new_order_id": new_order.id},
                )
                processed_count += 1

        elif action.startswith('status_'):
            new_status = action.split('_', 1)[1]
            if new_status in STATUS:
                order_ids = [int(order_id) for order_id in selected_ids]
                orders_by_id = {
                    order.id: order
                    for order in db.query(Order).filter(Order.id.in_(order_ids), Order.active_filter()).all()  # perf-ok
                }
                as_kept_count = 0
                items_open_count = 0
                for order_id in selected_ids:
                    order = orders_by_id.get(int(order_id))
                    old_status_val = getattr(order, 'status', None) if order is not None else None
                    # 열린 AS 는 본 흐름 목표 쓰기를 이긴다(STATE-AS-01) — 이 길은 단계를 안 옮기므로 그 주문은 건너뛴다.
                    if order is not None and open_as_outranks_main_status_write(order, new_status):
                        as_kept_count += 1
                        continue
                    # 남은 제품 시공이 있으면 CS · 완료 상태 글로 바꾸지 않는다(제품마다 '시공 끝' 2단계 7절).
                    # 잠근 최신 값 · 지금 단계로 판정한다(이미 CS · 완료면 쉰다 — 검수 E2-1 · E2-5).
                    if order is not None and old_status_val != new_status and items_gate_blocks_locked(
                            db, order, new_status):
                        items_open_count += 1
                        continue
                    if order is not None and old_status_val != new_status:
                        # 본 단계로 바꿀 때는 물류 표시를 먼저 정식 전환으로 닫는다 — 남기면 '설치예정'이 되살아난다(2026-12-21).
                        close_logistics_before_main(db, order, new_status, actor_id=current_user_id)
                        setattr(order, 'status', new_status)
                        # AS 접수(AS_RECEIVED)로 바꿀 때도 scheduled_date(AS 방문일) 자동 입력하지 않음
                        bulk_context = order_audit_context(order)
                        log_access(
                            describe_field_change(
                                order_id=order_id, field="status", before=old_status_val,
                                after=new_status, has_before=True, **bulk_context,
                            ) + " (일괄 작업)",
                            current_user_id,
                            action="ORDER_STATUS_CHANGED", target_type="order", target_id=int(order_id),
                            detail={"field": "status", "before": old_status_val,
                                    "after": new_status, "bulk": True, **bulk_context},
                        )
                        processed_count += 1
                    elif not order:
                        failed_count += 1
                if as_kept_count:
                    flash(f"AS 접수 중인 주문 {as_kept_count}건은 상태를 바꾸지 않았습니다. AS 표시는 그대로 남습니다.", 'warning')
                if items_open_count:
                    flash(f"남은 제품 시공이 있는 주문 {items_open_count}건은 상태를 바꾸지 않았습니다.", 'warning')
            else:
                flash("'" + new_status + "'" + '는 유효하지 않은 상태입니다.', 'error')
                redirect_args = get_preserved_filter_args(request.args)
                return redirect(url_for('order_pages.index', **redirect_args))

        db.commit()

        # 삭제/복사/상태변경 모두 대시보드에 즉시 반영돼야 한다. read-slice 캐시
        # (TTL 최대 300초)를 비우지 않으면 삭제한 주문이 실측 날짜별 집계 등에 최대 5분
        # 잔존한다(2026-08-10 운영 사고). commit 성공 뒤에만 호출하며 실패는 로그만 남긴다.
        try:
            from foms.services.common.dashboard_cache import (
                invalidate_dashboard_caches_after_delete_transition,
            )

            invalidate_dashboard_caches_after_delete_transition(f"order_bulk_action:{action}")
        except Exception:
            current_app.logger.warning(
                "post bulk_action dashboard cache invalidate failed", exc_info=True
            )

        if action.startswith('status_'):
            status_code = action.split('_', 1)[1]
            status_name = STATUS.get(status_code, status_code)
            action_display_name = f"상태를 '{status_name}'(으)로 변경"
        elif action == 'copy':
            action_display_name = "'복사'"
        elif action == 'delete':
            action_display_name = "'삭제'"
        else:
            action_display_name = f"\'{action}\'"

        success_msg = f"{processed_count}개의 주문에 대해 {action_display_name} 작업을 완료했습니다."
        if failed_count > 0:
            warning_msg = f"{failed_count}개의 주문은 처리할 수 없었습니다 (이미 삭제되었거나 존재하지 않음)."
            flash(warning_msg, 'warning')
        if processed_count > 0:
            flash(success_msg, 'success')
        elif failed_count == len(selected_ids):
            flash('선택한 주문을 처리할 수 없습니다.', 'error')
        else:
            flash('변경된 사항이 없습니다.', 'info')

    except Exception as e:
        if db:
            db.rollback()
        flash(f'일괄 작업 중 오류 발생: {str(e)}', 'error')
        current_app.logger.error(f"일괄 작업 실패: {e}", exc_info=True)

    redirect_args = get_preserved_filter_args(request.args)
    return redirect(url_for('order_pages.index', **redirect_args))
