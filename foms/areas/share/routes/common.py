"""직원 쪽 공유 주소가 함께 쓰는 답 모양과 가리는 규칙."""

from __future__ import annotations

from typing import Any, Optional

from flask import g, jsonify

from foms.core.db import db_session
from foms.services.auth.freelancer_lists import is_list_freelancer
from foms.services.orders.order_mutation_policy import user_can_read_order
from models import Order

#: 알림톡 수동 발송 선례와 동일 권한(스펙 §3.3). VIEWER 는 제외.
_SHARE_ROLES = ['ADMIN', 'MANAGER', 'STAFF']


def _envelope(data: Any, error: Optional[str], status: int = 200):
    """프로젝트 표준 응답 ``{success, data, error}`` 를 만든다.

    Args:
        data: 성공 payload.
        error: 오류 코드(성공이면 ``None``).
        status: HTTP 상태코드.

    Returns:
        (jsonify 응답, 상태코드) 튜플.
    """
    return jsonify({'success': error is None, 'data': data, 'error': error}), status


def _share_hidden_from_user(row: Any) -> bool:
    """줄 번호(``share_id`` · ``snapshot_id``)로 여는 공유 API 에서 이 줄이 지금 사용자에게 없는 것인가.

    주소에 주문 번호가 없어 문지기(겹 2)가 주문을 못 본다 — 그래서 핸들러가 본다. 켜진 프리랜서(FCOMM-01 D27)는
    자기 주문의 공유 줄만 보내고 · 회수하고 · 열람 이력을 본다 — 그 줄(``row.order_id``)의 주문을
    :func:`user_can_read_order` 로 보고, 남의 주문이면 없는 줄과 똑같이 답한다(존재 여부를 알리지 않는다).
    다른 직원은 판정하지 않는다(언제나 False — 이전과 같다).
    """
    user = getattr(g, 'current_user', None)
    if not is_list_freelancer(user):
        return False
    return not user_can_read_order(user, db_session.get(Order, row.order_id))
