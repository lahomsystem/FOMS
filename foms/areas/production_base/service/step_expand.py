"""공정 칸 하나로만 남아 있던 완료를 도면마다의 완료 표시로 나눠 적는다."""

from __future__ import annotations

import datetime
from typing import Any, Iterable, Optional

from sqlalchemy import insert
from sqlalchemy.dialects import postgresql, sqlite

from foms.areas.production_base.service.part_constants import (
    MARK_STATE_BASIC,
    MARK_STATE_DONE,
    MARK_STATE_NEED,
)
from foms.areas.production_base.service.part_mark_rules import ACTION_DONE, MARK_COLUMNS
from foms.areas.production_base.service.part_mark_write import MarkWrite, plan_write
from foms.areas.production_base.service.part_progress import (
    mark_finished,
    marks_by_part,
)
from foms.services.drawing_confirm_cleanup import resolve_final_drawing_files
from models import OrderEvent, ProductionPartMark

#: 공정 칸의 완료를 도면마다 나눠 적은 이벤트의 ``via`` 값.
VIA_STEP_EXPAND = "step_expand"

#: 완료한 사람을 모른다는 이벤트 표시. 공정 칸에 이름이 없을 때 넣는다. 바뀐 기록 화면은 이 표시가 있어야 이름을 비우고,
#: 없으면 이벤트를 남긴 사람의 이름을 대신 보인다.
UNKNOWN_FINISHER = "by_unknown"

#: ``INSERT … ON CONFLICT`` 를 만드는 함수. 운영은 PostgreSQL, 시험은 SQLite 다.
_UPSERT_BUILDERS = {"postgresql": postgresql.insert, "sqlite": sqlite.insert}
_UNIQUE_MARK = ("order_id", "drawing_key", "part")


def _upsert_marks(db: Any, values: list[dict[str, Any]]) -> None:
    """표시 줄을 한 문장으로 넣거나 고친다(``INSERT … ON CONFLICT DO UPDATE``). 줄이 늘어도 쿼리는 하나다.

    이미 끝난 줄(DONE · BASIC)은 고치지 않는다. 읽은 뒤에 다른 사람이 끝냈더라도 덮지 않으려는 것이다. 같은 도면 · 공정의 값이 두 번
    들어오면 PostgreSQL 이 거절하므로 부르는 쪽이 미리 하나로 줄인다.
    """
    builder = _UPSERT_BUILDERS.get(db.get_bind().dialect.name)
    if builder is None:
        raise RuntimeError(f"한 문장 넣기 · 고치기를 모르는 DB: {db.get_bind().dialect.name}")
    table = ProductionPartMark.__table__
    stmt = builder(table).values(values)
    stmt = stmt.on_conflict_do_update(
        index_elements=list(_UNIQUE_MARK),
        set_={column: stmt.excluded[column] for column in MARK_COLUMNS if column not in _UNIQUE_MARK},
        where=table.c.state.notin_((MARK_STATE_DONE, MARK_STATE_BASIC)),
    )
    db.execute(stmt)


def expand_hand_step(db: Any, order: Any, sd: Any, marks: Iterable[Any], part: str, *, exclude_keys: Iterable[str], user: Any,
                     done_by_name: Optional[str] = None, done_by_user_id: Optional[int] = None,
                     done_at: Optional[datetime.datetime] = None) -> list[MarkWrite]:
    """공정 하나의 완료를 도면마다 적는다. ``exclude_keys`` 를 뺀 지금 확정 도면 전부를 공장과 상관없이 완료로 만든다.

    이미 끝난 도면(완료 · 기본)은 건드리지 않는다. 확정 도면에 같은 key 가 두 번 있어도 줄은 하나만 쓴다. 쿼리는 표시 줄에 하나,
    이벤트에 하나다.

    Args:
        db: 주문을 잠근 트랜잭션의 세션.
        order: 잠근 주문.
        sd: 주문의 ``structured_data``. 읽기만 한다.
        marks: 주문을 잠근 채 읽은 표시 줄.
        part: 공정 key.
        exclude_keys: 완료로 적지 않을 도면 key.
        user: 이 쓰기를 일으킨 사람. 표시 줄을 고친 사람과 이벤트의 사람으로 남는다.
        done_by_name: 완료한 사람 이름. None 이면 ``user`` 가 지금 완료한 것으로 적고, 빈 글이면 완료한 사람을 모르는 것으로 적는다.
        done_by_user_id: 완료한 사람 id. ``done_by_name`` 을 줄 때만 쓴다.
        done_at: 완료한 시각. ``done_by_name`` 을 줄 때만 쓰고, 없으면 지금이다.

    Returns:
        쓴 표시 목록. 쓴 것이 없으면 빈 목록.
    """
    rows = marks_by_part(list(marks)).get(part, {})
    skip, seen, writes = set(exclude_keys), set(), []
    for entry in resolve_final_drawing_files(sd):
        key, row = entry["key"], rows.get(entry["key"])
        if key in skip or key in seen or mark_finished(part, getattr(row, "state", None)):
            continue
        seen.add(key)
        holder = getattr(row, "picked_by_user_id", None) if getattr(row, "state", None) == MARK_STATE_NEED else None
        write = plan_write(order, entry, row, part=part, target=MARK_STATE_DONE, user=user, action=ACTION_DONE,
                           override=holder is not None and holder != getattr(user, "id", None))
        if done_by_name is not None:
            # 이름이 빈 글이면 완료한 사람을 모르는 것이라, 누른 사람으로 채우지 않고 비워 둔다
            write.values.update(done_by_user_id=done_by_user_id, done_by_name=done_by_name or None,
                                done_at=done_at or write.values["done_at"])
            # 바뀐 기록 화면은 이벤트의 ``by_name`` 을 먼저 읽으므로 표시 줄과 같은 이름을 넣는다
            write.event["payload"]["by_name"] = done_by_name or None
            if not done_by_name:
                write.event["payload"][UNKNOWN_FINISHER] = True
        write.event["payload"]["via"] = VIA_STEP_EXPAND
        writes.append(write)
    if writes:
        _upsert_marks(db, [w.values for w in writes])
        db.execute(insert(OrderEvent), [w.event for w in writes])
    return writes
