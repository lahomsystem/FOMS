"""과거 이력 검색: 휴지통에 버린 주문은 '취소'로 알린다. 새 화면은 아직 deploy 에만 있어 옛 화면만 본다."""

from __future__ import annotations

import re

import pytest

from db import db_session
from foms.platform import area_switch
from models import Order
from tests.support.query_count import count_queries
from tests.support.session_login import login_admin_user

NAME = "이력취소손님"


def _order(suffix: str, *, trashed: bool = False, **document) -> int:
    order = Order(
        received_date="2026-12-01", customer_name=f"{NAME}{suffix}", phone="010-1111-2222", address="서울 가짜로 1",
        product="붙박이장", is_erp_order=True, status="DELETED" if trashed else "RECEIVED", erp_stage_code="RECEIVED",
        deleted_at="2026-12-02 10:00:00" if trashed else None,
        structured_data={"workflow": {"stage": "RECEIVED"}, "items": [{"product_name": "가짜장"}],
                         "parties": {"customer": {"name": f"{NAME}{suffix}"}}, **document})
    db_session.add(order)
    db_session.commit()
    return order.id


@pytest.fixture(params=["옛 화면"])
def page(request, client, monkeypatch):
    monkeypatch.setenv(area_switch.LOCAL_ENV, "history" if request.param == "새 화면" else "")
    login_admin_user(client, "history_cancel_admin", name="가짜관리자")

    def _get(query: str) -> str:
        response = client.get(f"/erp/history/?{query}")
        assert response.status_code == 200
        return response.get_data(as_text=True)
    return _get


def test_새_화면을_정말_열었다(page, request) -> None:
    is_new = request.node.callspec.params["page"] == "새 화면"
    assert ("dist/history.js" in page("q=없음&from_dashboard=1")) is is_new


def _cancelled(body: str) -> set[int]:
    return {int(n) for n in re.findall(r'data-ship-cancelled="(\d+)"', body)}


def test_휴지통_주문만_있으면_취소로_보인다(page) -> None:
    trashed = _order("버림", trashed=True)
    body = page(f"q={NAME}&from_dashboard=1")
    assert _cancelled(body) == {trashed} and ">취소</span>" in body
    assert "조건에 맞는 이력이 없습니다." not in body and f"/edit/{trashed}" not in body


def test_살아_있는_주문_아래에_취소를_따로_보인다(page) -> None:
    live, trashed = _order("삶"), _order("버림", trashed=True)
    body = page(f"q={NAME}&from_dashboard=1")
    assert _cancelled(body) == {trashed}
    assert f'id="detail-{live}"' in body and f'id="detail-{trashed}"' not in body


@pytest.mark.parametrize("query", ["stage=RECEIVED", f"q={NAME}&from_dashboard=1&page=2", "q=세상에없는손님&from_dashboard=1"])
def test_찾는_말이_없거나_첫_쪽이_아니거나_맞지_않으면_안_나온다(page, query: str) -> None:
    _order("버림", trashed=True)
    assert not _cancelled(page(query))


def test_쓰다_만_초안은_휴지통에_있어도_안_나온다(page) -> None:
    _order("초안", trashed=True, meta={"draft": True})
    body = page(f"q={NAME}&from_dashboard=1")
    assert not _cancelled(body) and "조건에 맞는 이력이 없습니다." in body


def test_취소가_늘어도_쿼리는_늘지_않는다(page) -> None:
    _order("버림", trashed=True)
    page(f"q={NAME}&from_dashboard=1")
    _, few = count_queries(lambda: page(f"q={NAME}&from_dashboard=1"))
    for number in range(8):
        _order(f"버림{number}", trashed=True)
    body, many = count_queries(lambda: page(f"q={NAME}&from_dashboard=1"))
    assert len(_cancelled(body)) == 9 and many <= few + 1
