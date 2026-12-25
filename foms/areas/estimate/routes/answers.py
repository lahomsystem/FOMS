"""찾지 못했다는 답."""

from flask import jsonify


def _not_found(message):
    """404 JSON — 켜진 프리랜서의 남의 · 없는 견적/주문(같은 답), 주문에 안 이은 견적 맞추기."""
    return jsonify({'success': False, 'data': None, 'error': message, 'message': message}), 404
