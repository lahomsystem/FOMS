"""협력사 주소를 옛 코드와 새 코드로 한 번씩 부르는 시험이 같이 쓰는 도구. 밖으로 나가는 것은 모두 가짜다."""

from __future__ import annotations

import io
from typing import Any

from werkzeug.datastructures import FileStorage, MultiDict
from werkzeug.test import encode_multipart

from db import db_session
from tests.areas.channel_push.outside import Outside, open_outside
from tests.security.partner_fixtures import _create, _send_first_drawing, _to_confirm


def outside_for(app: Any) -> Outside:
    """가짜 채널톡 · 보관함 · 실시간 알림을 단 견주기."""
    outside = open_outside(app)
    outside.twin.watch("foms.services.notifications.realtime_notifications:emit_erp_notification_to_users")
    return outside


def json_request(payload: Any = None, method: str = "POST") -> dict:
    return {"method": method, "path": "/x", "json": payload}


def form_request(fields: list[tuple[str, str]], files: list[tuple[str, str, bytes]]) -> dict:
    """``files`` 는 (칸 이름, 파일 이름, 속). 두 번 부르므로 몸을 미리 만들어 둔다."""
    values = MultiDict(fields)
    for field, name, body in files:
        values.add(field, FileStorage(stream=io.BytesIO(body), filename=name))
    boundary, body = encode_multipart(values)
    return {"method": "POST", "path": "/x", "data": body,
            "content_type": f"multipart/form-data; boundary={boundary}"}


def order_of(app: Any, world: dict, state: str = "new") -> int:
    """협력사 주문 하나. ``state`` 는 new(접수 확인 중) · sent(도면 보냄) · confirm · transferred."""
    order_id = _create(app, world["partner_a"]).get_json()["data"]["order_id"]
    if state == "sent":
        _send_first_drawing(order_id)
    if state == "confirm":
        _to_confirm(order_id)
    if state == "transferred":
        _to_confirm(order_id, drawing_status="TRANSFERRED")
    db_session.expire_all()
    return order_id


def status_of(seen: Any) -> int:
    """새 주소가 돌려준 HTTP 상태."""
    return seen.result.status_code


def boom(error: Exception) -> Any:
    """부르면 ``error`` 를 내는 가짜."""

    def raising(*_args: Any, **_kwargs: Any) -> Any:
        raise error

    return raising
