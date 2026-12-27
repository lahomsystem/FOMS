"""주문 문서를 통째로 저장하는 주소."""

from flask import g, jsonify, request, session

from foms.areas.order_save.routes.if_match import if_match_enforced
from foms.areas.order_save.schemas.put import PutCaller
from foms.areas.order_save.service.put_save import save_order_document
from foms.core.auth import login_required, role_required


@login_required
@role_required(['ADMIN', 'MANAGER', 'STAFF'])
def api_put_order_structured(order_id):
    """주문 문서를 통째로 저장한다.

    머리글 ``If-Match`` 로 판 번호를 보내면 그 사이에 남이 고쳤는지 보고, ``Idempotency-Key`` 를
    보내면 같은 요청이 다시 와도 한 번만 저장한다. 금액과 서버가 지키는 값은 화면이 보낸 것을 믿지 않는다.
    """
    caller = PutCaller(
        user=getattr(g, 'current_user', None),
        user_id=session.get('user_id'),
        username=session.get('username'),
        ip=request.remote_addr,
        endpoint=request.endpoint,
        if_match=request.headers.get('If-Match'),
        user_agent=request.headers.get('User-Agent'),
        idempotency_key=request.headers.get('Idempotency-Key'),
        read_payload=lambda: request.get_json(silent=True),
        if_match_enforced=if_match_enforced,
    )
    body, status, headers = save_order_document(order_id, caller)
    resp = jsonify(body)
    for header, value in headers.items():
        resp.headers[header] = value
    return resp, status
