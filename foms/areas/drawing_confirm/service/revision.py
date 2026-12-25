"""도면 수정 요청의 규칙."""


def _order_customer_name(s_data) -> str:
    """structured_data 의 고객 이름(없으면 빈 문자열)."""
    return (((s_data.get('parties') or {}).get('customer') or {}).get('name') or '').strip()


def _order_label(order_id, customer_name) -> str:
    """알림 문구의 주문 표기 — 번호만으로는 어느 집인지 몰라 고객 이름을 붙인다."""
    return f"주문 #{order_id}" + (f" ({customer_name})" if customer_name else "")


def _resolve_revision_restore_status(history: list) -> str:
    """수정요청 취소 후 복원할 drawing_status 결정.

    REQUEST_REVISION 제거 후 남은 이력을 역순 스캔해 최신 TRANSFER면
    'TRANSFERRED', 최신 CONFIRM_RECEIPT면 'CONFIRMED'로 복원한다. 수정요청은
    TRANSFERRED/CONFIRMED 상태에서만 생성되므로 이론상 항상 매칭되며, 방어적
    기본값은 'TRANSFERRED'.

    Args:
        history: REQUEST_REVISION 제거 후의 drawing_transfer_history 리스트.
    Returns:
        복원 대상 drawing_status 문자열.
    """
    for h in reversed(history):
        if not isinstance(h, dict):
            continue
        action = h.get('action')
        if action == 'TRANSFER':
            return 'TRANSFERRED'
        if action == 'CONFIRM_RECEIPT':
            return 'CONFIRMED'
    return 'TRANSFERRED'
