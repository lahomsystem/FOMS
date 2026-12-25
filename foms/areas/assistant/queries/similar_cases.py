"""비슷한 사례를 찾을 때 쓰는 PostgreSQL pg_trgm 문장."""

from __future__ import annotations

from typing import Any

from sqlalchemy import text


def can_split(session: Any, probe: str) -> bool:
    """pg_trgm 이 이 낱말을 글자 묶음으로 나눌 수 있나(DB 지역 설정에 따라 한글을 못 나누기도 한다)."""
    return bool(session.execute(text("SELECT show_trgm(:probe)"), {"probe": probe}).scalar())


def set_threshold(session: Any, value: float) -> None:
    """이 트랜잭션에서만 '비슷하다'의 문턱을 정한다."""
    session.execute(text("SELECT set_config('pg_trgm.similarity_threshold', :value, true)"), {"value": str(value)})
