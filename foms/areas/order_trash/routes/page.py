"""지우기 · 휴지통 · 되살리기 화면의 주소."""

from __future__ import annotations

from typing import Any

from flask import flash, make_response, redirect, render_template, request, session, url_for
from flask.typing import ResponseReturnValue

from foms.areas.order_rules.service.draft_guard import (
    DRAFT_NOT_RESTORABLE_LABEL,
    DRAFT_NOT_RESTORABLE_MESSAGE,
    is_unrestorable_trashed_draft,
)
from foms.areas.order_trash.queries.orders import find_trashed_orders
from foms.areas.order_trash.service.trash_rows import (
    invalidate_dashboard_caches_after_delete,
    read_trash,
    restore_trashed_order,
)
from foms.areas.order_trash.service.web_delete import send_to_trash
from foms.core.auth import log_access, login_required, role_required
from foms.core.db import get_db
from foms.services.error_logging import log_handled_exception
from foms.services.gnav_contract import gnav_orders_layout_parent, wants_gnav_fragment
from foms.services.request_utils import get_preserved_filter_args


def _read_reason() -> tuple[str, str]:
    """화면에서 고른 지우는 이유와 적은 글."""
    return (request.form.get("reason_code") or "").strip(), (request.form.get("reason_note") or "").strip()


@login_required
@role_required(["ADMIN", "MANAGER"])
def delete_order(order_id: int) -> ResponseReturnValue:
    """주문을 휴지통으로 보내고 보던 목록으로 돌아간다."""
    db = get_db()
    try:
        if not send_to_trash(db, order_id, session.get("user_id"), _read_reason):
            flash("주문을 찾을 수 없거나 이미 삭제되었습니다.", "error")
            return redirect(url_for("order_pages.index"))
        flash("주문이 휴지통으로 이동되었습니다.", "success")
    except Exception as exc:  # noqa: BLE001 — 무엇이 나든 되감고 그 글을 화면에 알린다
        log_handled_exception("주문을 휴지통으로 보내다가 실패했다")
        db.rollback()
        flash(f"주문 삭제 중 오류가 발생했습니다: {str(exc)}", "error")

    redirect_args = get_preserved_filter_args(request.args)
    return redirect(url_for("order_pages.index", **redirect_args))


@login_required
@role_required(["ADMIN", "MANAGER"])
def trash() -> ResponseReturnValue:
    """휴지통 화면."""
    search_term = request.args.get("search", "")
    orders = read_trash(get_db(), search_term)
    parent = gnav_orders_layout_parent()
    html = render_template(
        "order_trash/trash.html",
        orders=orders,
        search_term=search_term,
        parent_template=parent,
        draft_not_restorable_label=DRAFT_NOT_RESTORABLE_LABEL,
    )
    resp = make_response(html)
    if wants_gnav_fragment():
        resp.headers["X-FOMS-GNAV-FRAGMENT"] = "1"
    return resp


def _flash_restore_result(restored_count: int, rejected_draft_ids: list[int]) -> None:
    """몇 개를 되살렸는지 알린다. 작성하다 만 주문을 뺐으면 번호와 까닭도 알린다."""
    if restored_count or not rejected_draft_ids:
        flash(f"{restored_count}개 주문이 성공적으로 복원되었습니다.", "success")
    if rejected_draft_ids:
        ids_text = ", ".join(f"#{oid}" for oid in rejected_draft_ids)
        flash(f"{ids_text}: {DRAFT_NOT_RESTORABLE_MESSAGE}", "warning")


@login_required
@role_required(["ADMIN", "MANAGER"])
def restore_orders() -> ResponseReturnValue:
    """고른 주문을 되살린다. 작성하다 만 주문은 되살리지 않고 휴지통에 그대로 둔다."""
    selected_ids = request.form.getlist("selected_order")
    if not selected_ids:
        flash("복원할 주문을 선택해주세요.", "warning")
        return redirect(url_for("order_trash.trash"))

    db = get_db()
    try:
        order_ids = [int(order_id) for order_id in selected_ids]
    except ValueError as exc:  # 번호가 아닌 값을 보낸 요청은 거절이라 고장으로 적지 않는다
        return _restore_failed(db, exc)
    try:
        orders = find_trashed_orders(db, order_ids)
        actor_user_id = session.get("user_id")
        rejected_draft_ids = sorted(int(o.id) for o in orders if is_unrestorable_trashed_draft(o))
        restored_ids: list[int] = []
        for order in orders:
            if int(order.id) in rejected_draft_ids:
                continue
            change = restore_trashed_order(db, order, actor_user_id)
            restored_ids.append(int(order.id))
            log_access(
                f"주문 #{order.id} 휴지통 복원", actor_user_id, auto_commit=False,
                action="ORDER_RESTORED", target_type="order", target_id=int(order.id),
                detail=change, db=db,
            )
        # 감사 기록에서 '주문 N개 복원'으로 찾는 사람이 있어 글은 그대로 두고 번호는 detail 에 싣는다.
        log_access(
            f"주문 {len(restored_ids)}개 복원", actor_user_id,
            {"count": len(restored_ids), "order_ids": sorted(restored_ids),
             "rejected_draft_ids": rejected_draft_ids},
            auto_commit=False, db=db,
        )
        db.commit()
        invalidate_dashboard_caches_after_delete("order_restore")
        _flash_restore_result(len(restored_ids), rejected_draft_ids)
    except Exception as exc:  # noqa: BLE001 — 무엇이 나든 되감고 그 글을 화면에 알린다
        log_handled_exception("휴지통의 주문을 되살리다가 실패했다")
        return _restore_failed(db, exc)
    return redirect(url_for("order_trash.trash"))


def _restore_failed(db: Any, error: Exception) -> ResponseReturnValue:
    """되살리기를 되감고 까닭을 휴지통 화면에 띄운다."""
    db.rollback()
    flash(f"주문 복원 중 오류가 발생했습니다: {str(error)}", "error")
    return redirect(url_for("order_trash.trash"))
