"""주문을 끝까지 훑는 동안만 DB 의 시간 제한을 푼다."""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.orm import Session, scoped_session


def relax_statement_timeout(session: Session | scoped_session) -> None:
    """지금 열린 트랜잭션에서만 명령 하나의 시간 제한을 푼다. 트랜잭션이 끝나면 제한이 되살아난다."""
    if session.get_bind().dialect.name == "postgresql":
        session.execute(text("SET LOCAL statement_timeout = 0"))
