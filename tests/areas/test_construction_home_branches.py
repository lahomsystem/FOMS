"""견주기 자료에 없는 갈래를 옛 템플릿과 새 템플릿으로 그려 견준다.

화면을 한 번 진짜로 열어 템플릿에 넘어온 값을 얻고, 그 값을 조금 고쳐 두 템플릿에 똑같이 넣는다.
"""
from __future__ import annotations

import copy
import re
from collections.abc import Callable
from typing import Any

import pytest

from db import db_session
from foms.areas.construction_home.service import counts as new_counts
from foms.core.company import current_company
from models import Order
from tests.areas._construction_home_rewritten import as_new
from tests.areas.test_construction_home_page import _DEVICES, _URL, _filled_lines, _open, people  # noqa: F401 — 자료를 심는 fixture
from tests.support.production_factory_seed import set_cookies
from tests.support.session_pin_login import login_pinned

Values = dict[str, Any]
_OLD, _NEW = "construction/partials/dashboard_fragment.html", "construction_home/fragment.html"
_LOGO = re.compile(r'(<img src="[^"?]+)\?v=[^"]*("[^>]*foms-cons-brand-logo)')


def _more_and_next(values: Values) -> None:
    """이 날 집이 넘치고 다음 일정이 있다."""
    values["cons_phone"]["home"] |= {"more": True, "hidden": 3, "next": {"date": "2026-12-18", "label": "12/18 금", "count": 2}}


def _no_next(values: Values) -> None:
    """이 날 집이 없고 다음 일정도 없다."""
    values["cons_phone"]["home"] |= {"cards": [], "more": False, "next": None}


def _pay(values: Values) -> None:
    """이번 달에 받을 돈이 있다."""
    values["cons_phone"]["pay_card"] = {"label": "12월 시공비", "net": "1,234,000", "badge": {"kind": "wait", "text": "확인 전"}}


def _no_day_picked(values: Values) -> None:
    """태블릿에서 갈래가 정해지지 않아 기간 단추가 나온다."""
    values["cons_tablet"] = {"mode": ""}


def _next_day(values: Values) -> None:
    """태블릿에서 고른 날에는 집이 없고 뒤에 시공이 있다."""
    values["cons_tablet"]["first"] |= {"selected_count": 0, "next_date": "2026-12-18", "next_count": 2}


def _photos(state: str) -> Callable[[Values], None]:
    """AS 완결 사진에 영상이 섞여 있다."""
    def change(values: Values) -> None:
        done = values["site"]["as_done"]
        done["state"] = state
        done["done"] = {**(done.get("done") or {}), "photos": [
            {"id": 901, "url": "/api/files/view/as/a.mp4", "thumb_url": "", "is_video": True},
            {"id": 902, "url": "/api/files/view/as/b.jpg", "thumb_url": "/api/files/view/as/b_s.jpg", "is_video": False}]}
    return change


def _inspected(values: Values) -> None:
    """공장 검수 사진이 도면마다 있다. 카드에는 사진 단추가, 상세에는 도면마다 한 칸이 나온다."""
    photos = [{"thumb": f"/api/files/view/insp/{n}.jpg"} for n in range(3)]
    values["site"]["insp"] = {"count": 3, "viewer": [{"url": photo["thumb"], "name": '홍길동 "도면"'} for photo in photos], "groups": [
        {"label": "붙박이장", "by": "김철수", "at": "12/15 10:00", "photos": photos[:2]},
        {"label": "신발장", "by": "", "at": "12/15 11:00", "photos": photos[2:]}]}


def _cards(**changed: Any) -> Callable[[Values], None]:
    """첫 화면의 카드를 줄이지 않고 그리고, 카드마다 값을 바꾼다."""
    def change(values: Values) -> None:
        values["cons_phone"]["home"]["compact"] = False
        cards = values["cons_phone"]["home"]["cards"]
        assert cards, "바꿀 카드가 없다"
        for card in cards:
            card |= copy.deepcopy(changed)
    return change


def _own_brand(values: Values) -> None:
    """우리 회사 브랜드로 들어온 주문이라 이름 옆에 상표가 붙는다."""
    for row in values["orders"]:
        row["orderer_name"] = f"{current_company().brand_keyword} 매장"


#: 이름 → (기기, 주소, 값을 바꾸는 일, 새 화면에 있어야 할 글자). 주소에 손님 이름이 있으면 그 집 번호로 연다.
_CASES: dict[str, tuple[str, str, Callable[[Values], None], tuple[str, ...]]] = {
    "phone_more_and_next": ("phone", "", _more_and_next, ("이 날 시공이 3곳 더 있습니다", "다음 일정", "date=2026-12-18")),
    "phone_nothing": ("phone", "", _no_next, ("이 날은 시공이 없습니다.",)),
    "phone_pay": ("phone", "", _pay, ("1,234,000원", "내 시공비 보기")),
    "phone_as_drawing": ("phone", "", _cards(as_visit=True, as_drawing_count=2), ("data-fld-as-drawing", "AS 도면 2")),
    "phone_card_photos": ("phone", "", _cards(insp={"count": 2, "viewer": [{"url": "/a.jpg"}, {"url": "/b.jpg"}]}), ("공장 검수 사진 2",)),
    "phone_card_changed": ("phone", "", _cards(drawing_changed=True, drawing_missing=False, drawing_text="도면 바뀜 · 12/15"), ("<small>12/15</small>",)),
    "phone_as_open_video": ("phone", "에이손님내것", _photos("open"), ("data-asdone-form",)),
    "phone_as_done_video": ("phone", "에이손님오늘끝", _photos("done_installer"), ("완결 영상 1", "완결 사진 2")),
    "phone_inspected": ("phone", "시공손님오전", _inspected, ('data-insp-at="2"', "검수 사진 3 크게 보기", "신발장")),
    "tablet_range": ("tablet", "", _no_day_picked, tuple(f'data-cwork-range="{name}"' for name in ("today", "tomorrow", "week", "all"))),
    "tablet_next_day": ("tablet", "", _next_day, ("다음 시공", "12/18 보기")),
    "pc_brand": ("pc", "", _own_brand, ("foms-cons-brand-logo",)),
}


@pytest.mark.parametrize("name", _CASES)
def test_branch_is_the_same(app: Any, client: Any, people: dict[str, Any], monkeypatch: pytest.MonkeyPatch, name: str) -> None:  # noqa: F811 — fixture
    """값을 고쳐 그린 화면이 옛 템플릿과 새 템플릿에서 같다."""
    device, house, change, expected = _CASES[name]
    set_cookies(client, _DEVICES[device])
    login_pinned(client, db_session.merge(people["admin"]))
    query = f"focus_order={db_session.query(Order.id).filter(Order.customer_name == house).scalar()}" if house else ""
    opened = _open(client, query, new_counts).values
    plain = {key: copy.deepcopy(opened[key]) for key in ("cons_phone", "cons_tablet", "orders", "site") if key in opened}
    values = {**opened, **plain}
    change(values)
    monkeypatch.setenv("FOMS_NEW_AREAS", "construction_home")
    monkeypatch.setenv("FOMS_NEW_AREAS_PARTIAL", "1")
    with app.test_request_context(f"{_URL}?{query}"):
        old, before, new = (app.jinja_env.get_template(path).render(shown)
                            for path, shown in ((_OLD, values), (_NEW, opened), (_NEW, values)))
    assert _filled_lines(as_new(old)) == _filled_lines(_LOGO.sub(r"\1\2", new))
    assert new != before, "고친 값이 화면에 닿지 않았다"
    assert [text for text in expected if text not in new] == []
