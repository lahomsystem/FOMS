"""보류한 주문을 넘기려다 멈춘 요청에, 어느 주소든 같은 물음으로 답한다.

단계를 옮기는 주소는 서른 곳이 넘고 오류를 답하는 모양도 저마다 다르다. 주소마다 고치지 않고 앱 전체에 고리를 하나 건다.
구역(``foms/areas``)은 모든 화면에 걸리는 고리를 달지 못하므로 여기에 둔다.
"""

from __future__ import annotations

from flask import Flask, Response, g, jsonify

from db import get_db
from foms.core.auth import current_user
from foms.services.order_hold.ask import answer_body
from foms.services.order_hold.gate import HoldStop

__all__ = ["install_hold_question"]


def install_hold_question(app: Flask) -> None:
    """물음을 답하는 고리를 건다. 보류 때문에 멈춘 요청이 아니면 아무 일도 하지 않는다."""
    app.register_error_handler(HoldStop, _stopped)
    app.after_request(_ask)


def _stopped(stop: HoldStop) -> tuple[str, int]:
    """받아 주는 곳이 없던 물음. 본문은 ``_ask`` 가 채운다."""
    return "", stop.status_code


def _ask(response: Response) -> Response:
    """멈춘 요청의 답을 물음으로 바꾼다. 하던 저장은 되돌린다."""
    stop = g.pop("order_hold_stop", None)
    if stop is None or response.status_code < 400:
        return response
    db, user = get_db(), current_user()
    db.rollback()
    answer = jsonify(answer_body(db, stop, user))
    answer.status_code = stop.status_code
    return answer
