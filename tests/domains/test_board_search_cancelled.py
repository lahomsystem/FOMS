"""ERP 대시보드 검색: 휴지통에 버린 주문은 결과 아래에 '취소'로 알린다. 옛 화면과 새 화면이 똑같다."""

from __future__ import annotations

import pytest

from db import db_session
from foms.platform import area_switch
from models import Order
from tests.domains.test_history_search_cancelled import NAME, _cancelled, _order
from tests.support.query_count import count_queries
from tests.support.session_login import login_admin_user


@pytest.fixture(params=["옛 화면", "새 화면"])
def page(request, client, monkeypatch):
    monkeypatch.setenv(area_switch.LOCAL_ENV, "board" if request.param == "새 화면" else "")
    login_admin_user(client, "board_cancel_admin", name="가짜관리자")

    def _get(query: str) -> str:
        response = client.get(f"/erp/dashboard?{query}")
        assert response.status_code == 200
        return response.get_data(as_text=True)
    return _get


def test_새_화면을_정말_열었다(page, request) -> None:
    is_new = request.node.callspec.params["page"] == "새 화면"
    assert ("dist/board.js" in page("q=없음&from_history=1")) is is_new


def test_진행_중인_주문이_있어도_취소를_함께_보인다(page) -> None:
    _order("삶")
    trashed = _order("버림", trashed=True)
    body = page(f"q={NAME}")
    assert _cancelled(body) == {trashed} and ">취소</span>" in body and f"{NAME}삶" in body


def test_이력에서_돌아와_찾은_것이_없어도_취소는_보인다(page) -> None:
    trashed = _order("버림", trashed=True)
    assert _cancelled(page(f"q={NAME}&from_history=1")) == {trashed}


def test_내_주문만_볼_때는_내_취소_주문만_보인다(page) -> None:
    _order("남의것", trashed=True)
    mine = _order("내것", trashed=True)
    order = db_session.get(Order, mine)
    order.manager_name = "가짜관리자"
    order.structured_data = {**order.structured_data, "parties": {**order.structured_data["parties"], "manager": {"name": "가짜관리자"}}}
    db_session.commit()
    assert _cancelled(page(f"q={NAME}&mine=1")) == {mine}


@pytest.mark.parametrize("query", [
    "", f"q={NAME}&page=2", f"q={NAME}&team=CS", f"q={NAME}&urgent=1", f"q={NAME}&has_alert=1", f"q={NAME}&risk=balance_due&from_history=1",
    "q=세상에없는손님&from_history=1", "q=ㅇㄹㅊㅅ&from_history=1",
])
def test_찾는_말이_없거나_조건을_더_걸었으면_안_나온다(page, query: str) -> None:
    _order("버림", trashed=True)
    assert not _cancelled(page(query))


def test_취소가_늘어도_쿼리는_늘지_않는다(page) -> None:
    _order("삶")
    _order("버림", trashed=True)
    page(f"q={NAME}")
    _, few = count_queries(lambda: page(f"q={NAME}"))
    for number in range(8):
        _order(f"버림{number}", trashed=True)
    body, many = count_queries(lambda: page(f"q={NAME}"))
    assert len(_cancelled(body)) == 9 and many <= few + 1
