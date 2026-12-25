"""주문 문서의 몇 칸만 고치는 주소."""

from flask import jsonify, request, session

from foms.areas.order_save.service.patch_fields import PatchCaller, patch_order_fields
from foms.core.auth import login_required, role_required


@login_required
@role_required(['ADMIN', 'MANAGER', 'STAFF'])
def api_patch_order_structured_fields(order_id: int):
    """주문 문서에서 칸 하나만 고쳐 저장한다. 머리글 ``X-If-Match`` 로 화면이 본 저장 시각을 보낸다."""
    body, status = patch_order_fields(order_id, PatchCaller(
        user_id=session.get('user_id'),
        username=session.get('username'),
        if_match=request.headers.get('X-If-Match'),
        read_payload=lambda: request.get_json(silent=True),
    ))
    return jsonify(body), status
