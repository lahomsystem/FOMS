"""옛 함수와 새 함수가 표에 남긴 것을 견주는 도구 — 같은 출발선에서 다시 시작하고, 저장된 줄을 모두 읽는다."""

from __future__ import annotations

import datetime
from typing import Any

from sqlalchemy import select

from db import Base, db_session
from foms.services.cs_agent.knowledge import knowledge_key
from models import SystemSetting
from tests.domains.test_cs_drafting import KNOWLEDGE
from tests.domains.test_cs_weekly_fix import into_brain
from tests.support.brain_support import person


# 견주지 않는 칸 — 비밀번호, 그리고 준비할 때마다 새 번호가 붙는 칸(가짜 손님 글 번호 · 무작위 영수증 번호)
SKIPPED = frozenset({("users", "password"), ("cs_agent_turns", "last_user_message_id"),
                     ("system_setting_receipts", "read_receipt_id")})

# 옛 코드가 고쳐 쓰면서 판 번호를 올리지 않던 뒷일 기록. 새 코드는 설정 문으로 쓰니 판이 오른다. 이 번호를 읽는 곳은 없다.
UNCOUNTED = frozenset({
    "cs_agent_handoff_learn", "cs_agent_handoff_learn_link", "cs_agent_handoff_learn_link_day", "cs_agent_handoff_learn_link_orphans",
    "cs_agent_handoff_learn_lists", "cs_agent_card_resort", "cs_agent_photo_learn_weeks", "cs_agent_order_lookup_log",
    "cs_agent_turn_end_log", "ai_staff_ask_eval_last"})


def start_over() -> Any:
    """표를 비우고 승인 지식을 회사 지식 표에 옮긴 뒤 관리자를 돌려준다. 시험 DB(메모리 안 SQLite)에서만 쓴다."""
    assert db_session.get_bind().dialect.name == "sqlite"
    db_session.rollback()
    for table in reversed(Base.metadata.sorted_tables):
        db_session.execute(table.delete())
    db_session.expunge_all()  # 지운 줄의 객체가 세션에 남으면, 같은 번호로 새로 넣을 때 가끔 부딪힌다
    db_session.add(SystemSetting(setting_key=knowledge_key("LAHOM"), setting_value=KNOWLEDGE, version=1))
    db_session.commit()
    owner = person(db_session, "handoff-learn-admin")
    into_brain(owner)
    return owner


def _steady(value: Any) -> Any:
    """시험을 돌린 때가 찍힌 칸은 견주지 않는다(함수가 받은 시각으로 찍은 칸은 견준다)."""
    if isinstance(value, datetime.datetime):
        gap = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None) - value.replace(tzinfo=None)
        return "지금" if abs(gap) < datetime.timedelta(days=1) else value
    return value


def _compared(table: str, name: str, row: Any) -> bool:
    """이 칸을 견주는지."""
    if (table, name) == ("system_settings", "version"):
        return row["setting_key"] not in UNCOUNTED
    return (table, name) not in SKIPPED


def saved_rows() -> dict[str, list[dict[str, Any]]]:
    """줄이 있는 표마다 모든 줄(SKIPPED 칸과 UNCOUNTED 기록의 판 번호는 뺀다)."""
    db_session.rollback()
    db_session.expire_all()
    out = {}
    for table in Base.metadata.sorted_tables:
        rows = db_session.execute(select(table).order_by(*table.primary_key.columns)).mappings().all()
        if rows:
            out[table.name] = [{name: _steady(value) for name, value in row.items() if _compared(table.name, name, row)}
                               for row in rows]
    return out
