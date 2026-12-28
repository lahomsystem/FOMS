"""고객에게 보내기의 옛 규칙과 새 규칙을 견주는 준비물.

문자와 알림톡은 보내지 않는다. 보낸 기록과 링크는 DB 에 줄을 직접 만들어 둔다.
"""

from __future__ import annotations

import copy
import datetime
import json
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from itertools import count
from typing import Any

from sqlalchemy import event as sa_event

from db import db_session
from models import OrderEvent, OrderShareToken

#: 첫 전달이 온 때(UTC). 한국 시각으로 9월 20일 낮 12시다.
START = datetime.datetime(2026, 9, 20, 3, 0, 0)
#: 시험이 오늘로 치는 날(한국 시각).
TODAY = datetime.date(2026, 9, 20)
PHONE = "010-1234-5678"

_token_no = count(1)


def at(minutes: float) -> str:
    """첫 전달에서 ``minutes`` 분 뒤를 이력에 적는 꼴로 바꾼다."""
    return (START + datetime.timedelta(minutes=minutes)).strftime("%Y-%m-%d %H:%M:%S")


def moved(minutes: float, **more: Any) -> dict[str, Any]:
    """도면 전달 한 줄."""
    return {"action": "TRANSFER", "transferred_at": at(minutes), **more}


def fix(minutes: float, **more: Any) -> dict[str, Any]:
    """수정 요청 한 줄."""
    return {"action": "REQUEST_REVISION", "at": at(minutes), "note": "상판을 줄여 주세요", **more}


def result(call: Callable[[], Any]) -> tuple[Any, str]:
    """돌려준 값(멈췄으면 까닭)과, 키 차례까지 담은 글."""
    try:
        value = call()
    except Exception as exc:  # noqa: BLE001 - 어떤 까닭으로 멈췄는지도 견준다
        value = (type(exc).__name__, str(exc))
    return value, json.dumps(value, ensure_ascii=False, default=repr)


def same(old: Callable[..., Any], new: Callable[..., Any], *args: Any, **named: Any) -> Any:
    """같은 값을 넣어 답과 키 차례가 같은지, 넣은 값을 고치지 않는지 보고 새 답을 돌려준다."""
    before = copy.deepcopy((args, named)) if not any(hasattr(a, "query") for a in args) else None
    was = result(lambda: old(*args, **named))
    now = result(lambda: new(*args, **named))
    assert now == was
    if before is not None:
        assert (args, named) == before
    return now[0]


def sent_row(order_id: int, minutes: float, *, way: str = "SHARE_ALIMTALK", **payload: Any) -> int:
    """발송 기록 한 줄을 만들고 번호를 돌려준다."""
    line = OrderEvent(order_id=order_id, event_type=way, payload={"kind": "drawing", "status": "sent", **payload},
                      created_at=START + datetime.timedelta(minutes=minutes))
    db_session.add(line)
    db_session.commit()
    return line.id


def link_row(order_id: int, minutes: float, *, by: int | None = None, kind: str = "drawing", views: int = 0,
             seen: float | None = None, revoked: bool = False) -> int:
    """공유 링크 한 줄을 만들고 번호를 돌려준다."""
    made = START + datetime.timedelta(minutes=minutes)
    line = OrderShareToken(
        order_id=order_id, kind=kind, token_hash=f"k2b-{next(_token_no)}", created_by_user_id=by, created_at=made,
        expires_at=made + datetime.timedelta(days=30), view_count=views, revoked_at=made if revoked else None,
        last_viewed_at=None if seen is None else START + datetime.timedelta(minutes=seen))
    db_session.add(line)
    db_session.commit()
    return line.id


@contextmanager
def queries() -> Iterator[list[str]]:
    """그 사이 DB 에 보낸 문장을 모은다."""
    seen: list[str] = []

    def note(_conn: Any, _cursor: Any, statement: str, *_rest: Any) -> None:
        seen.append(statement)

    engine = db_session.get_bind()
    sa_event.listen(engine, "before_cursor_execute", note)
    try:
        yield seen
    finally:
        sa_event.remove(engine, "before_cursor_execute", note)
