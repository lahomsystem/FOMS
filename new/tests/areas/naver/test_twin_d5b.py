"""전체 내역 탭이 주소의 거르기와 쪽 번호를 읽는 법이 옛 코드와 같은지 견준다."""

from __future__ import annotations

import json
from collections.abc import Callable

import pytest

from db import db_session
from models import User
from tests.areas.naver.samples import link, order
from tests.support.naver_twin import DB, pair


@pytest.fixture
def viewer(twin) -> int:
    """받아 두기만 한 집 50곳(딱 한 쪽), 받다가 실패한 집 둘, 주문이 된 집 하나. 보는 사람은 회계팀이다."""
    made = User(username="viewer", password="x", name="홍길동", role="STAFF", team="ACCOUNTING", is_active=True)
    db_session.add(made)
    for at in range(50):
        link(None, f"N-WAIT-{at}", 1, days=2)
    for at in range(2):
        link(None, f"N-FAIL-{at}", 1).sync_status = "FAILED"
    link(order(), "N-DONE", 1, relation="ADDON")
    db_session.commit()
    return made.id


@pytest.mark.parametrize(("query", "total", "page", "pages", "rows"), [
    ("", 53, 1, 2, 50),
    ("?page=2", 53, 2, 2, 3),
    ("?page=0", 53, 1, 2, 50),
    ("?page=-3", 53, 1, 2, 50),
    ("?page=abc", 53, 1, 2, 50),
    ("?page=99", 53, 99, 2, 0),
    ("?status=COLLECTED", 50, 1, 1, 50),
    ("?status=%20failed%20", 2, 1, 1, 2),
    ("?status=NOPE", 53, 1, 2, 50),
    ("?rel=%20addon_repay%20", 1, 1, 1, 1),
    ("?rel=addon", 53, 1, 2, 50),
    ("?place=pending", 53, 1, 2, 50),
    ("?dispatch=pending", 53, 1, 2, 50),
    ("?q=%EC%97%86%EB%8A%94%EB%A7%90", 0, 1, 1, 0),
])
def test_거르기와_쪽_번호를_똑같이_읽는다(twin, viewer, query, total, page, pages, rows):
    def run(function: Callable) -> Callable:
        return lambda session: json.dumps(function(session), ensure_ascii=False,
                                          default=lambda value: getattr(value, "id", None) or str(value))

    old, new = pair("naver_ingest:_history_view")
    seen = twin.same((run(old), run(new)), DB, request={"path": f"/admin/naver-ingest/triage{query}"}, user_id=viewer)
    view = json.loads(seen.result.get_data(as_text=True))
    assert (view["total"], view["page"], view["pages"], len(view["rows"])) == (total, page, pages, rows)
    assert view["place_pending"] is query.startswith("?place")
    assert view["dispatch_pending"] is query.startswith("?dispatch")
