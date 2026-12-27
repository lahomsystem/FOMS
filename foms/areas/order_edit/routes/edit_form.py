"""고치기 화면이 보낸 폼을 받아 service 에 넘기고, 저장한 뒤 답을 만든다."""

from typing import Any
from urllib.parse import urlparse

from flask import flash, g, jsonify, redirect, request, session, url_for
from sqlalchemy.orm import Session

from foms.areas.order_edit.service.edit_form import collect_form_changes, read_form_values
from foms.areas.order_rules.service.flag_permissions import can_toggle_order_flags
from foms.core.auth import get_user_by_id, log_access
from models import Order


def read_edit_form_values(order: Order, db: Session) -> tuple[Any, ...]:
    """이번 요청의 폼에서 칸 값을 읽는다. 돌려주는 차례는 `read_form_values` 와 같다."""
    return read_form_values(order, db, request.form, flash)


def collect_edit_changes(
    order: Order, *, options_data_json_to_save: str | None, **values: Any,
) -> tuple[dict[str, dict[str, Any]], bool, bool, str | None, int]:
    """이번 요청의 폼과 주문을 견주어 바뀐 칸을 모은다(주문을 고치기 전에 부른다).

    Args:
        order: 주문 ORM 인스턴스.
        options_data_json_to_save: 저장할 옵션 글.
        values: `read_edit_form_values` 가 돌려준 나머지 칸 값.

    Returns:
        (바뀐 칸, 지방 주문인지, 자가 실측인지, 시공 구분, 결제금액) 묶음.
    """
    can_set_flags = can_toggle_order_flags(getattr(g, 'current_user', None))
    return collect_form_changes(
        order, {**values, 'options': options_data_json_to_save}, request.form, can_set_flags, flash,
    )


def log_and_respond_order_edit(
    order_id, customer_name, change_descriptions, change_set_id, ledger_changes, regional_missing_return,
):
    """주문 수정 저장 뒤 접근 로그를 남기고 요청에 맞는 응답을 돌려준다.

    Args:
        order_id: 주문 번호.
        customer_name: 고객명.
        change_descriptions: 변경 설명 글 목록.
        change_set_id: 함께 저장한 바뀐 칸들을 묶는 번호.
        ledger_changes: 기록에 남긴 바뀐 칸 목록.
        regional_missing_return: 지방 누락 목록으로 돌아갈 주소(없으면 None).

    Returns:
        JSON 또는 리다이렉트 응답.
    """
    u = get_user_by_id(session['user_id'])
    uname = u.name if u else "Unknown user"
    prefix = f"주문 #{order_id} ({customer_name}) 수정 - 담당자: {uname} (ID: {session.get('user_id')})"
    log_message = f"{prefix} | 변경내용: {'; '.join(change_descriptions)}" if change_descriptions else f"{prefix} | 변경내용 없음"
    # 앞의 긴 글은 사람이 읽는 것이고, 뒤의 칸은 SQL 로 찾는 것이다.
    # 관리자 감사 화면은 detail 의 change_set 으로 이 줄과 바뀐 칸 기록을 잇는다.
    log_access(
        log_message, session.get('user_id'),
        action='ORDER_FIELD_UPDATED', target_type='order', target_id=int(order_id),
        detail={
            'change_set': change_set_id,
            'change_count': len(ledger_changes),
            'source': 'order_edit_form',
        },
    )
    flash('주문이 성공적으로 수정되었습니다.', 'success')
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return jsonify({'status': 'success'})
    if regional_missing_return:
        return redirect(regional_missing_return)
    referrer = request.form.get('referrer')
    if referrer:
        if urlparse(referrer).netloc == request.host:
            return redirect(referrer)
    return redirect(url_for('order_pages.index'))
