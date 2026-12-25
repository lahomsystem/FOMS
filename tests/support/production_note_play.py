"""도면 펜 기록의 옛 코드와 새 코드가 같은 차례로 일하고 같은 것을 남기는지 견줄 때 쓰는 도우미."""
from __future__ import annotations

import json
import re
from collections.abc import Callable
from contextlib import contextmanager
from typing import Any

from sqlalchemy import event

from db import db_session
from foms.api.production import drawing_notes as old_routes
from foms.areas.production_marks.routes import drawing_notes as new_routes
from foms.areas.production_marks.service import drawing_note_write as new_writer
from foms.services.attachment_visibility import include_deleted
from foms.services.production import drawing_note_write as old_writer
from models import DomainSideEffectOutbox, Order, OrderAttachment, OrderEvent, ProductionDrawingNote, SecurityLog
from tests.support.production_part_marks_play import masked

WRITERS = (old_writer, new_writer)
_TABLE = re.compile(r"^(INSERT INTO|UPDATE|DELETE FROM|SELECT .*? \nFROM) (\w+)", re.S)


def logged(name: str, call: Callable, log: list) -> Callable:
    """``call`` 을 그대로 부르면서, 불린 때를 ``log`` 에 적는다."""
    def run(*args: Any, **kwargs: Any) -> Any:
        log.append(name)
        return call(*args, **kwargs)
    return run


def watch_both(patch: Any, storage: Any, log: list) -> None:
    """옛 코드와 새 코드가 가짜 저장소를 쓰게 하고, 저장소 · 주문 잠금 · 합치기 · 캐시 비우기를 부른 차례를 적는다."""
    for name in ("read_file_bytes", "upload_file", "delete_file"):
        patch.setattr(storage, name, logged(name, getattr(storage, name), log))
    for code in WRITERS:
        patch.setattr(code, "get_storage", lambda: storage)
        for name in ("lock_order_row", "compose_note_png"):
            patch.setattr(code, name, logged(name, getattr(code, name), log))
    for routes in (old_routes, new_routes):
        def clear(*families: str) -> None:
            log.append(["invalidate", *families])
        patch.setattr(routes, "invalidate_dashboard_families", clear)


@contextmanager
def sql_in(log: list):
    """그동안 DB 에 보낸 명령의 종류와 표 이름, 커밋과 되돌리기를 ``log`` 에 적는다."""
    engine = db_session.get_bind()

    def sent(_conn, _cursor, statement, *_rest):
        found = _TABLE.match(statement)
        log.append(f"{found[1].split()[0]} {found[2]}" if found else statement)

    def commit(_conn):
        log.append("COMMIT")

    def rollback(_conn):
        log.append("ROLLBACK")

    hooks = (("before_cursor_execute", sent), ("commit", commit), ("rollback", rollback))
    for name, hook in hooks:
        event.listen(engine, name, hook)
    try:
        yield
    finally:
        for name, hook in hooks:
            event.remove(engine, name, hook)


def rows_of(order_id: int) -> list:
    """그 주문에 남은 펜 기록 · 첨부 · 이력 · 감사 기록 · 파일 지우기 예약과 주문의 고친 횟수."""
    db_session.expire_all()
    events = [row.id for row in db_session.query(OrderEvent.id).filter_by(order_id=order_id)]
    queries = (db_session.query(ProductionDrawingNote).filter_by(order_id=order_id),
               include_deleted(db_session.query(OrderAttachment).filter_by(order_id=order_id)),
               db_session.query(OrderEvent).filter_by(order_id=order_id),
               db_session.query(SecurityLog).filter_by(target_type="order", target_id=order_id),
               db_session.query(DomainSideEffectOutbox).filter(DomainSideEffectOutbox.order_event_id.in_(events)))
    models = (ProductionDrawingNote, OrderAttachment, OrderEvent, SecurityLog, DomainSideEffectOutbox)
    left = [[{column.name: getattr(row, column.name) for column in model.__table__.columns} for row in query.order_by(model.id)]
            for query, model in zip(queries, models, strict=True)]
    return [*left, db_session.get(Order, order_id).mutation_version]


def hide_numbers(seen: Any, order_id: int, keys: list[str]) -> Any:
    """주문을 두 번 만들어 다를 수밖에 없는 번호를 가린다. 첨부 번호는 그 주문의 몇째 첨부인지로 바꿔, 엉뚱한 첨부를 가리키면 드러난다."""
    text = json.dumps(masked(seen), ensure_ascii=False).replace(keys[0].rsplit("/", 1)[0], "도면")
    ids = [row.id for row in include_deleted(db_session.query(OrderAttachment).filter_by(order_id=order_id)).order_by(OrderAttachment.id)]
    for place, number in enumerate(ids, 1):
        text = re.sub(rf'("attachment_id": |attachment:){number}\b', rf"\g<1>{place}째", text)
    for pattern, word in ((rf"orders/{order_id}/", "orders/O/"), (r"/\d{4}_drawing", "/drawing"), (rf"#{order_id}\b", "#O"),
                          (rf'"(order_id|target_id)": {order_id}\b', r'"\1": "O"')):
        text = re.sub(pattern, word, text)
    return json.loads(re.sub(r'"attachment_id": (\d+째)', r'"attachment_id": "\1"', text))
