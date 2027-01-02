"""공정 판정 묶음 — 옛 공정 읽기 GET(``GET /api/orders/<id>/production/steps``, 2026-11-27 지움)이 싣던 판정 값을 같은 서버 함수로 바로 센다.

지운 것은 라우트(포장)뿐이다. 값을 내는 함수(:func:`complete_ready` · :func:`step_api_extras` · :func:`factory_step_fields` ·
:func:`confirm_extras` · :func:`steps_lock` · :func:`steps_factory_note`)는 작업 시트 · 공정 POST 응답 · PC 도면 창이 그대로 쓴다.
그 GET 으로 이 함수들의 답을 지키던 시험이 같은 함수를 바로 부르게 한다(단언은 그대로). ``locked`` · ``locked_note`` 는 작업 시트
(:mod:`foms.services.production_sheet_view`)와 같은 조합이다.
"""
from __future__ import annotations

import json
import re
from typing import Any, Callable

from db import db_session
from foms.services.orders.drawing_fix import confirm_extras
from foms.services.production.factory_home import factory_step_fields
from foms.services.production.factory_scope import steps_factory_note
from foms.services.production.part_access import steps_lock
from foms.services.production.part_marks_query import order_marks
from foms.services.production.part_progress import complete_ready, step_api_extras
from models import (
    Notification,
    Order,
    OrderEvent,
    OrderMutationReceipt,
    ProductionPartMark,
    ProductionRun,
    SecurityLog,
    User,
)

_WRITTEN = (Order, OrderEvent, ProductionRun, ProductionPartMark, Notification, SecurityLog, OrderMutationReceipt)
_NEW_EACH_TIME = re.compile(r"\d{4}-\d\d-\d\d[T ]\d\d:[\d:.]+(\+\d\d:\d\d)?|\b\d{1,2}/\d{1,2} \d\d:\d\d\b"
                            r"|[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}")


def steps_read(client: Any, order_id: int) -> dict[str, Any]:
    """그 시험 손님(``client`` 세션의 사용자)이 보는 공정 판정 — ``complete_ready`` · ``locked`` · ``locked_note`` · ``sheets`` ·
    ``parts`` · ``per_sheet`` · ``factories``(섞인 주문만) · ``fix``(막힌 도면이 있을 때만)."""
    with client.session_transaction() as sess:
        user_id = sess.get("user_id")
    db_session.expire_all()
    user = db_session.get(User, user_id) if user_id else None
    order = db_session.get(Order, order_id)
    sd = order.structured_data if isinstance(order.structured_data, dict) else {}
    marks = order_marks(db_session, order_id)
    lock = steps_lock(user)
    note = lock.message if lock else steps_factory_note(user, sd)
    return {
        "complete_ready": complete_ready(sd, marks),
        "locked": note is not None,
        "locked_note": note,
        **step_api_extras(sd, marks),
        **factory_step_fields(sd, marks),
        **confirm_extras(sd),
    }


def _written_rows() -> str:
    """주문과 함께 남는 표의 줄을 모두 글로 적는다. 때와 그때그때 새로 짓는 번호는 가린다."""
    db_session.expire_all()
    rows = [[table.__tablename__, {column.name: getattr(row, column.name) for column in table.__table__.columns}]
            for table in _WRITTEN for row in db_session.query(table).order_by(table.id)]
    return json.dumps(rows, ensure_ascii=False, sort_keys=True, default=str)


def answer_and_rows(monkeypatch: Any, call: Callable[[], Any]) -> tuple[Any, list, bool]:
    """``call`` 의 답(오류면 그 이름과 글) · 남은 줄 · 줄이 바뀌었는지. 끝나면 모두 되돌려, 같은 주문으로 다시 부를 수 있다."""
    before = _written_rows()
    with monkeypatch.context() as patch:
        patch.setattr(db_session, "commit", db_session.flush)
        try:
            answer = call()
        except Exception as error:  # noqa: BLE001 — 옛 코드와 새 코드가 같은 오류를 내는지도 견준다.
            answer = [type(error).__name__, str(error)]
        db_session.flush()
        after = _written_rows()
        db_session.rollback()
    assert _written_rows() == before, "되돌리지 못해 두 번째 부르기가 다른 주문에서 시작한다"
    answer_text = json.dumps(answer, ensure_ascii=False, default=str)
    return (*(json.loads(_NEW_EACH_TIME.sub("가림", text)) for text in (answer_text, after)), after != before)
