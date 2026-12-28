"""직원 쪽 공유 주소가 함께 쓰는 답 모양과 가리는 규칙."""

from __future__ import annotations

from typing import Any, Optional

from flask import g, jsonify, render_template

from foms.core.db import db_session
from foms.services.auth.freelancer_lists import is_list_freelancer
from foms.services.orders.order_mutation_policy import user_can_read_order
from models import Order

#: 공유 링크를 만들고 보내는 역할. 보기만 하는 직원(VIEWER)은 빠진다.
SHARE_ROLES = ['ADMIN', 'MANAGER', 'STAFF']


def envelope(data: Any, error: Optional[str], status: int = 200):
    """프로젝트 표준 응답 ``{success, data, error}`` 를 만든다.

    Args:
        data: 성공 payload.
        error: 오류 코드(성공이면 ``None``).
        status: HTTP 상태코드.

    Returns:
        (jsonify 응답, 상태코드) 튜플.
    """
    return jsonify({'success': error is None, 'data': data, 'error': error}), status


def share_hidden_from_user(row: Any) -> bool:
    """주소에 주문 번호가 없는 공유 줄이 지금 사용자에게 보이면 안 되는지 가린다.

    자기 주문만 보는 프리랜서에게 남의 주문의 줄은 없는 줄과 똑같이 답한다. 다른 직원은 늘 ``False`` 다.
    """
    user = getattr(g, 'current_user', None)
    if not is_list_freelancer(user):
        return False
    return not user_can_read_order(user, db_session.get(Order, row.order_id))


def error_page(message: str, status: int) -> tuple[str, int]:
    """고객에게 보이는 안내 화면. 안 되는 까닭은 적지 않는다.

    Args:
        message: 고객에게 보여줄 글.
        status: 답 번호(404 · 410 · 503).

    Returns:
        (화면, 답 번호).
    """
    return render_template('channel/wam_error.html', message=message), status
