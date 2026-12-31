"""출고 화면 검색: 기준 날짜와 상관없이 전체에서 찾고, 휴지통에 버린 주문은 '취소'로 알린다."""

from __future__ import annotations

import io
import re
import zipfile
from datetime import timedelta

import pytest

from db import db_session
from foms.services.erp_display import get_today_kst
from foms.services.shipment import search_list
from models import Order, OrderScheduleDate
from tests.domains.test_erp_mobile_layout_and_shipment import _login_erp_admin

NAME = "전체검색손님"


def _day(offset: int) -> str:
    return (get_today_kst() + timedelta(days=offset)).isoformat()


def _shown(offset: int) -> str:
    """줄에 보이는 날짜 글: '12/28 (월)', 올해가 아니면 해도 적는다."""
    today = get_today_kst()
    date = today + timedelta(days=offset)
    year = "" if date.year == today.year else f"{date.year}/"
    return f"시공 {year}{date.month}/{date.day} ({'월화수목금토일'[date.weekday()]})"


def _order(suffix: str, offset: int | None, *, trashed: bool = False, **document) -> int:
    """``offset`` 일 뒤에 시공하는 주문. None 이면 시공일이 없다."""
    day = _day(offset) if offset is not None else None
    order = Order(
        received_date=_day(0), customer_name=f"{NAME}{suffix}", phone="010-1111-2222", address="서울 가짜로 1",
        product="붙박이장", is_erp_order=True, status="DELETED" if trashed else "CONFIRM",
        deleted_at="2026-12-01 10:00:00" if trashed else None,
        structured_data={"workflow": {"stage": "CONSTRUCTION"}, "items": [{"product_name": f"가짜제품{suffix}"}],
                         "parties": {"customer": {"name": f"{NAME}{suffix}"}},
                         "schedule": {"construction": {"date": day}} if day else {}, **document})
    db_session.add(order)
    db_session.commit()
    if day and not db_session.query(OrderScheduleDate).filter_by(order_id=order.id, date=day).count():
        db_session.add(OrderScheduleDate(order_id=order.id, kind="construction", date=day, source="beta_item"))
        db_session.commit()
    return order.id


def _body(client, query: str) -> str:
    response = client.get(f"/erp/shipment?{query}")
    assert response.status_code == 200
    return response.get_data(as_text=True)


def _row_ids(body: str) -> list[int]:
    return [int(n) for n in re.findall(r'id="shipment-row-(\d+)"', body)]


@pytest.fixture()
def pc(client, monkeypatch):
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "false")
    _login_erp_admin(client)
    return client


def test_고른_날짜와_상관없이_가까운_날부터_모두_찾는다(pc) -> None:
    past, undated, far, near = _order("지난", -400), _order("미정", None), _order("먼", 60), _order("곧", 3)
    body = _body(pc, f"q={NAME}&date={_day(0)}")
    assert _row_ids(body) == [near, far, past, undated]
    assert _shown(60) in body and "시공일 미정" in body
    assert "<strong>4건</strong>" in body


def test_검색하지_않으면_그날_주문만_나온다(pc) -> None:
    today = _order("오늘", 0)
    _order("먼", 60)
    trashed = _order("버림", 0, trashed=True)
    body = _body(pc, f"date={_day(0)}")
    assert _row_ids(body) == [today]
    assert f'data-ship-cancelled="{trashed}"' not in body and "data-ship-search-note" not in body


def test_휴지통_주문은_취소로_보이고_고칠_수_없다(pc) -> None:
    trashed = _order("버림", 5, trashed=True)
    body = _body(pc, f"q={NAME}&date={_day(0)}")
    row = re.search(rf'<tr[^>]*data-ship-cancelled="{trashed}".*?</tr>', body, re.S).group(0)
    assert ">취소</span>" in row and f"{NAME}버림" in row and _shown(5) in row
    assert _row_ids(body) == [] and "찾는 주문이 없습니다." not in body
    assert "<a " not in row and "<button" not in row and "shipment-row" not in row
    assert "취소 <strong>1건</strong>" in body


def test_쓰다_만_초안은_휴지통에_있어도_안_나온다(pc) -> None:
    draft = _order("초안", 5, trashed=True, meta={"draft": True})
    assert f'data-ship-cancelled="{draft}"' not in _body(pc, f"q={NAME}")


def test_맞는_주문이_없으면_없다고_한다(pc) -> None:
    body = _body(pc, "q=세상에없는손님")
    assert "찾는 주문이 없습니다." in body and "데이터가 없습니다." not in body
    assert "데이터가 없습니다." in _body(pc, f"date={_day(300)}")


def test_검색_중에도_왼쪽_날짜는_그날_전체를_세고_누르면_검색을_끝낸다(pc) -> None:
    _order("오늘", 0)
    body = _body(pc, "q=세상에없는손님")
    link = re.search(rf'<a id="date-{_day(0)}".*?</a>', body, re.S).group(0)
    assert 'erp-scheduler-count">1</span>' in link and "is-selected" not in link
    assert re.search(r'q=(?:#|")', link)


def test_많이_찾으면_끝을_알린다(pc, monkeypatch) -> None:
    monkeypatch.setattr(search_list, "FOUND_LIMIT", 2)
    for offset in (1, 2, 3):
        _order(str(offset), offset)
    body = _body(pc, f"q={NAME}")
    assert len(_row_ids(body)) == 2 and "가까운 날부터 2건까지만" in body


def test_엑셀은_가까운_날을_적고_취소는_싣지_않는다(pc) -> None:
    _order("엑셀", 40)
    _order("버림", 5, trashed=True)
    answer = pc.get(f"/erp/shipment?q={NAME}&export=xlsx")
    assert answer.status_code == 200 and "shipment-search.xlsx" in answer.headers["Content-Disposition"]
    book = zipfile.ZipFile(io.BytesIO(answer.data))
    text = "".join(book.read(name).decode("utf-8") for name in book.namelist() if name.endswith(".xml"))
    assert f"{NAME}버림" not in text


def test_표에_검색어를_적어_이미지_제목이_하루_일정이_되지_않게_한다(pc) -> None:
    _order("가", 5)
    assert f'data-ship-search="{NAME}"' in _body(pc, f"q={NAME}")
    assert "data-ship-search=" not in _body(pc, f"date={_day(5)}")


def test_취소가_많으면_더_있다고_알린다(pc) -> None:
    for number in range(search_list.CANCELLED_LIMIT + 1):
        _order(f"버림{number}", None, trashed=True)
    assert "이상(늦게 받은 주문부터 50건만 보입니다)" in _body(pc, f"q={NAME}")


@pytest.fixture()
def phone(client, monkeypatch):
    _login_erp_admin(client)
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    with client.session_transaction() as sess:
        monkeypatch.setenv("FOMS_V3_SHELL_COHORT", str(sess["user_id"]))
    client.set_cookie("foms_ptr", "coarse")
    client.set_cookie("foms_vw", "narrow")
    return client


def test_휴대폰_검색에도_취소가_보인다(phone) -> None:
    trashed = _order("버림", 5, trashed=True)
    body = _body(phone, f"q={NAME}")
    assert "is-find" in body and f'data-ship-cancelled="{trashed}"' in body and "찾는 주문이 없어요" not in body


def test_휴대폰_검색은_시공일_없는_주문을_맨_뒤에_보인다(phone) -> None:
    undated, dated = _order("미정", None), _order("가", 5)
    body = _body(phone, f"q={NAME}")
    assert [int(n) for n in re.findall(r'data-ship-ph-row="(\d+)"', body)] == [dated, undated]
    assert "시공일 미정" in body


def test_휴대폰_검색도_오래전_주문과_먼_주문까지_찾는다(phone) -> None:
    old, far, near = _order("옛", -1200), _order("먼", 1200), _order("가", 5)
    body = _body(phone, f"q={NAME}")
    assert [int(n) for n in re.findall(r'data-ship-ph-row="(\d+)"', body)] == [near, far, old]
