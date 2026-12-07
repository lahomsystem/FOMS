"""요청 하나가 날린 SQL 을 모으는 도우미(폰 출고 시험 복사본을 모았다)."""

from __future__ import annotations

from sqlalchemy import event

from db import engine
from foms.services.common import dashboard_cache as dc


def statements(client, url: str, headers: dict[str, str]) -> list[str]:
    """대시보드 캐시를 비우고 `url` 을 한 번 불러(200 확인) 그동안 나간 SQL 문장을 돌려준다."""
    seen: list[str] = []

    def _before(conn, cursor, statement, params, context, executemany):
        seen.append(statement)

    dc.reset_dashboard_cache_runtime_for_tests()
    event.listen(engine, "before_cursor_execute", _before)
    try:
        assert client.get(url, headers=headers).status_code == 200
    finally:
        event.remove(engine, "before_cursor_execute", _before)
    return seen
