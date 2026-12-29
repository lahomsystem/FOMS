"""보류하거나 푼 요청이 저장을 마친 뒤에 알림을 보낸다.

보류는 단계를 옮기는 주소 어디서나 풀릴 수 있다. 주소마다 고치지 않고 앱 전체에 고리를 하나 건다.
구역(``foms/areas``)은 모든 화면에 걸리는 고리를 달지 못하므로 여기에 둔다.
"""

from __future__ import annotations

from flask import Flask, Response

from db import get_db
from foms.services.order_hold.notify import take_noted
from foms.services.order_hold.tell import tell

__all__ = ["install_hold_notice"]


def install_hold_notice(app: Flask) -> None:
    """저장한 뒤 알리는 고리를 건다. 보류를 바꾸지 않은 요청이면 아무 일도 하지 않는다."""
    app.after_request(_tell)


def _tell(response: Response) -> Response:
    events = take_noted()
    if events:
        tell(get_db(), events)
    return response
