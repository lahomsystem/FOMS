"""지우기 · 휴지통 · 되살리기 화면의 주소."""

import uuid

from flask import flash, make_response, redirect, render_template, request, session, url_for
from sqlalchemy import String

from foms.areas.order_trash.service.soft_delete import soft_delete_order
from foms.areas.order_trash.service.trash_rows import (
    _TRASH_COLUMNS,
    _build_trash_display_orders,
    _flash_restore_result,
    _invalidate_dashboard_caches_after_delete,
    _restore_trashed_order,
    logger,
)
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.gnav_contract import gnav_orders_layout_parent, wants_gnav_fragment
from foms.services.orders.change_reason import reason_label, record_action_reason
from foms.services.orders.draft_guard import DRAFT_NOT_RESTORABLE_LABEL, is_unrestorable_trashed_draft
from foms.services.request_utils import get_preserved_filter_args
from foms.web.auth import get_user_by_id, log_access, role_required
from models import Order


@login_required
@role_required(["ADMIN", "MANAGER"])
def delete_order(order_id):
    """주문을 휴지통으로 이동 (canonical soft delete).

    POST 전용(GET 405)·공용 CSRF/Origin write guard 소비. 삭제는 canonical
    :func:`soft_delete_order` 로 delete 축 projection(``deleted_at``)만 set 하고 main/
    overlay(logistics/hold/AS/construction) 축은 보존한다 — ``order.status`` 를 직접
    'DELETED' 로 덮어쓰지 않는다.
    """
    db = get_db()
    try:
        order = db.query(Order).filter(Order.id == order_id, Order.active_filter()).first()
        if not order:
            flash("주문을 찾을 수 없거나 이미 삭제되었습니다.", "error")
            return redirect(url_for("order_pages.index"))

        customer_name_for_log = order.customer_name
        user_for_log = get_user_by_id(session.get("user_id"))
        user_name_for_log = user_for_log.name if user_for_log else "Unknown user"

        prod_notif = None
        prod_notif_created = False
        try:
            from foms.services.notifications.production_change import apply_production_change_alert
            prod_notif, prod_notif_created = apply_production_change_alert(
                db, order, "cancelled", "",
                actor_user_id=session.get("user_id"), actor_name=user_name_for_log,
            )
        except Exception as exc_notif:
            logger.warning("production change alert (delete) failed: %s", exc_notif, exc_info=True)

        # canonical soft delete: deleted_at projection + version bump + ORDER_SOFT_DELETED
        # event(hard delete 없음·status/overlay 축 보존). commit 은 이 route 가 소유한다.
        soft_delete_order(db, order_id=order_id, actor_user_id=session.get("user_id"))

        # ORDER-REASON-00: 주문 취소(=휴지통 이동) 사유. 폼이 고른 코드를 같은 트랜잭션에
        # 싣는다. 사유가 비었거나 형식이 틀려도 삭제는 진행된다(unspecified 로 남는다) —
        # 사유 때문에 취소가 막히면 현장이 멈춘다.
        delete_change_set = str(uuid.uuid4())
        delete_reason_code, delete_reason_note = record_action_reason(
            db,
            order_id=order_id,
            change_set_id=delete_change_set,
            code=(request.form.get("reason_code") or "").strip(),
            note=(request.form.get("reason_note") or "").strip(),
            actor_user_id=session.get("user_id"),
        )
        db.commit()

        # 삭제 즉시 반영: 대시보드 read-slice 캐시(TTL 최대 300초)를 무효화하지 않으면
        # 삭제한 주문이 실측 날짜별 집계 등에 최대 5분 잔존한다(2026-08-10 운영 사고).
        _invalidate_dashboard_caches_after_delete("order_delete")

        try:
            from foms.services.notifications.production_change import finalize_production_change_alert
            finalize_production_change_alert(db, prod_notif, created_new=prod_notif_created)
        except Exception as exc_notif:
            logger.warning("production change finalize (delete) failed: %s", exc_notif, exc_info=True)
        log_access(
            f"주문 #{order_id} ({customer_name_for_log}) 삭제 - 담당자: {user_name_for_log}"
            f" · 사유: {reason_label(delete_reason_code)}",
            session.get("user_id"),
            action="ORDER_SOFT_DELETED", target_type="order", target_id=int(order_id),
            detail={
                "change_set": delete_change_set,
                "reason_code": delete_reason_code,
                "reason_note": delete_reason_note,
            },
        )
        flash("주문이 휴지통으로 이동되었습니다.", "success")
    except Exception as exc:
        db.rollback()
        flash(f"주문 삭제 중 오류가 발생했습니다: {str(exc)}", "error")

    redirect_args = get_preserved_filter_args(request.args)
    return redirect(url_for("order_pages.index", **redirect_args))


@login_required
@role_required(["ADMIN", "MANAGER"])
def trash():
    """휴지통 페이지."""
    search_term = request.args.get("search", "")
    db = get_db()
    # canonical delete 술어: deleted_at IS NOT NULL (DELETE-CORE projection). legacy
    # status=='DELETED' 미러(DELETE-BULK 전이기)에 의존하지 않는다.
    # ORM 인스턴스가 아니라 컬럼 행으로 읽는다(표시 행으로 옮겨 담을 뿐이라 식별자 지도가
    # 필요 없다). 술어·정렬·전량 표시는 그대로다 — 휴지통 화면에는 페이지가 없다.
    query = db.query(*_TRASH_COLUMNS).filter(Order.deleted_at.isnot(None))
    if search_term:
        search_pattern = f"%{search_term}%"
        query = query.filter(
            (Order.customer_name.like(search_pattern))
            | (Order.phone.like(search_pattern))
            | (Order.address.like(search_pattern))
            | (Order.product.like(search_pattern))
            | (Order.options.like(search_pattern))
            | (Order.notes.like(search_pattern))
            | (Order.structured_data.cast(String).like(search_pattern))
        )
    orders = _build_trash_display_orders(query.order_by(Order.deleted_at.desc()).all())
    parent = gnav_orders_layout_parent()
    html = render_template(
        "orders/trash.html",
        orders=orders,
        search_term=search_term,
        parent_template=parent,
        draft_not_restorable_label=DRAFT_NOT_RESTORABLE_LABEL,
    )
    resp = make_response(html)
    if wants_gnav_fragment():
        resp.headers["X-FOMS-GNAV-FRAGMENT"] = "1"
    return resp


@login_required
@role_required(["ADMIN", "MANAGER"])
def restore_orders():
    """선택한 주문 복원. 작성 중 초안은 서버에서 거절하고 그 행은 그대로 둔다."""
    selected_ids = request.form.getlist("selected_order")
    if not selected_ids:
        flash("복원할 주문을 선택해주세요.", "warning")
        return redirect(url_for("order_trash.trash"))

    db = get_db()
    try:
        order_ids = [int(order_id) for order_id in selected_ids]
        # canonical delete 술어(deleted_at)로 실제 휴지통 항목만 선별한다.
        orders = (
            db.query(Order)
            .filter(Order.id.in_(order_ids), Order.deleted_at.isnot(None))
            .all()  # perf-ok
        )
        actor_user_id = session.get("user_id")
        rejected_draft_ids = sorted(int(o.id) for o in orders if is_unrestorable_trashed_draft(o))
        restored_ids: list[int] = []
        for order in orders:
            if int(order.id) in rejected_draft_ids:
                continue
            change = _restore_trashed_order(db, order, actor_user_id)
            restored_ids.append(int(order.id))
            # 주문마다 번호가 남는 감사행(예전 요약 한 줄에는 번호가 없었다 — 2026-10-05 조사).
            log_access(
                f"주문 #{order.id} 휴지통 복원", actor_user_id, auto_commit=False,
                action="ORDER_RESTORED", target_type="order", target_id=int(order.id),
                detail=change, db=db,
            )
        # 요약 문구는 옛 조회("주문 N개 복원")와 호환되게 그대로 두고 번호를 detail 에 싣는다.
        log_access(
            f"주문 {len(restored_ids)}개 복원", actor_user_id,
            {"count": len(restored_ids), "order_ids": sorted(restored_ids),
             "rejected_draft_ids": rejected_draft_ids},
            auto_commit=False, db=db,
        )
        db.commit()
        # 복원도 주문이 모든 탭에 다시 나타나는 전이 → 삭제와 동일하게 즉시 무효화.
        _invalidate_dashboard_caches_after_delete("order_restore")
        _flash_restore_result(len(restored_ids), rejected_draft_ids)
    except Exception as exc:
        db.rollback()
        flash(f"주문 복원 중 오류가 발생했습니다: {str(exc)}", "error")
    return redirect(url_for("order_trash.trash"))
