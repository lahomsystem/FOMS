"""주문 등록 화면의 주소."""

import uuid
from typing import Any

from flask import flash, redirect, render_template, request, session, url_for

from foms.areas.order_new.queries.page_staff import active_staff
from foms.areas.order_new.service.page_form import save_order_form, staff_choices
from foms.core.auth import login_required, role_required
from foms.core.db import get_db
from foms.services.datetime_kst import get_today_kst, now_kst
from foms.services.error_logging import log_handled_exception
from foms.services.feature_flags import should_render_new_order_wizard
from foms.services.orders.order_create import OrderCreateError
from foms.services.request_utils import redirect_if_legacy_open_erp_beta


@login_required
@role_required(['ADMIN', 'MANAGER', 'STAFF'])
def add_order() -> Any:
    """주문 추가 페이지."""
    if request.method == 'POST':
        return _save_posted_form()
    if request.method == 'GET':
        moved = redirect_if_legacy_open_erp_beta('order_pages.add_order')
        if moved is not None:
            return moved
    now = _now_for_page()
    user_id = session.get('user_id')
    # 휴대폰으로 연 사람에게만 단계별 등록 화면을 보이고, PC 에는 한 장짜리 화면을 보인다
    if should_render_new_order_wizard(int(user_id) if user_id is not None else None, request):
        return _wizard_page(now)
    return render_template('order_new/add_order.html', **now)


def _now_for_page() -> dict[str, str]:
    return {'today': get_today_kst().strftime('%Y-%m-%d'), 'current_time': now_kst().strftime('%H:%M')}


def _save_posted_form() -> Any:
    db = None
    try:
        db = get_db()
        result = save_order_form(db, request.form, session.get('user_id'))
        flash(result.message, 'success' if result.saved else 'error')
        if result.show_form:
            return render_template('order_new/add_order.html', **_now_for_page())
        return redirect(url_for('order_pages.index' if result.saved else 'order_pages.add_order'))
    except OrderCreateError as e:  # 담당자 지정 거절은 고장이 아니라 기록하지 않는다
        return _undo_and_show(db, f'오류가 발생했습니다: {str(e)}')
    except Exception:  # noqa: BLE001 — 무엇이 나든 되감고 직원 말로 알린다. 컴퓨터 글은 기록에만 남긴다
        log_handled_exception("주문 등록 화면에서 저장하다가 실패했다")
        return _undo_and_show(db, '주문을 등록하지 못했습니다. 잠시 뒤 다시 해 주세요.')


def _undo_and_show(db: Any, message: str) -> Any:
    """저장을 되감고 ``message`` 를 등록 화면에 띄운다."""
    if db is not None:
        db.rollback()
    flash(message, 'error')
    return redirect(url_for('order_pages.add_order'))


def _wizard_page(now: dict[str, str]) -> str:
    """단계별 등록 화면을 그린다."""
    draft_key = (request.args.get('key') or '').strip() or f"new.{uuid.uuid4().hex[:16]}"
    try:
        initial_step = max(1, min(4, int(request.args.get('step') or 1)))
    except (TypeError, ValueError):
        initial_step = 1
    sales_staff, construction_staff = _staff_for_wizard()
    return render_template(
        'order_new/wizard/wizard_shell.html',
        **now,
        draft_key=draft_key,
        initial_step=initial_step,
        wizard_sales_staff=sales_staff,
        wizard_construction_staff=construction_staff,
    )


def _staff_for_wizard() -> tuple[list[str], list[str]]:
    try:
        return staff_choices(active_staff(get_db()))
    except Exception:  # noqa: BLE001 — 담당자 목록을 못 읽어도 빈 목록으로 등록 화면은 연다
        log_handled_exception("등록 화면의 담당자 목록을 읽다가 실패했다")
        return [], []
