"""목록 줄에서 칸 하나를 바로 고치는 주소."""

from typing import Any, Callable

from flask import jsonify, request, session

from foms.areas.order_field.service.field_update import update_order_field_from_payload
from foms.areas.order_rules.service.display_names import clean_dict_like_name
from foms.core.auth import login_required


@login_required
def update_order_field():
    """주문의 칸 하나를 고친다(수도권 · 지방 대시보드가 부른다)."""

    return update_order_field_response(clean_dict_like_name=clean_dict_like_name)


def update_order_field_response(
    *,
    clean_dict_like_name: Callable[[Any], str],
):
    """요청 본문과 로그인한 사람을 읽어 :func:`update_order_field_from_payload` 에 넘기고, 답을 JSON 으로 만든다."""
    body, status = update_order_field_from_payload(
        request.get_json() or {}, session.get("user_id"), session.get("username"),
        clean_dict_like_name=clean_dict_like_name, read_key_header=_read_key_header,
    )
    return jsonify(body), status


def _read_key_header() -> str | None:
    """같은 요청을 두 번 처리하지 않게 하는 열쇠 머리글."""
    return request.headers.get("Idempotency-Key")
