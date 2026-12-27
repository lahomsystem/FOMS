"""AS 화면의 새 템플릿이 옛 템플릿과 같은 화면을 그리는지 본다.

옛 화면을 열어 템플릿에 넘어간 값을 그대로 받아 새 템플릿에도 넣는다. 글 · 태그 · 속성 · 클래스가 모두 같아야 한다.
일부러 바꾼 것(인라인 스타일을 클래스로, 스크립트와 CSS 를 한 묶음으로)만 아래 표에 적어 두고 맞춘다.
"""

from __future__ import annotations

import datetime
from functools import partial

import pytest
from bs4 import BeautifulSoup, Comment
from flask import render_template, render_template_string, template_rendered, url_for

from db import db_session
from foms.areas.as_board.routes.page import brand_marks
from foms.api.cs import as_orders
from foms.services.orders import as_log
from models import Order, OrderAttachment
from tests.support.session_login import login_admin_user

PARTS = "cs/partials"
NEW_NAMES = {
    "cs/as_dashboard.html": "as_board/page.html",
    f"{PARTS}/as_dashboard_fragment.html": "as_board/fragment.html",
    f"{PARTS}/as_card_detail_partial.html": "as_board/card_detail.html",
    f"{PARTS}/as_timeline_partial.html": "as_board/timeline.html",
    f"{PARTS}/as_billing_badge_partial.html": "as_visits/billing_badge.html",
    f"{PARTS}/as_timeline_entry_partial.html": "as_visits/timeline_entry.html",
    f"{PARTS}/as_timeline_cell_partial.html": "as_visits/timeline_cell.html",
}
STYLE_NOW = {
    "z-index:1060": {"class": "as-toasts"},
    "display:none": {"hidden": ""},
    "display:none;white-space:nowrap": {"hidden": "", "class": "text-nowrap"},
    "width:100%": {"class": "w-100"},
    "font-size:0.75rem;line-height:1.5": {"class": "as-nearby-btn"},
    "font-size:0.75rem;white-space:nowrap": {"class": "as-nearby-btn text-nowrap"},
}
BUNDLED = (
    "foms-as-timeline.css", "foms-as-round-chart.css", "foms-as-attachment-order.css", "as-dashboard-body.css",
    "foms-as-close-no-visit.css", "foms-as-mobile-card.css", "foms-as-finish-ask.css", "as-board.css",
    "as-attachment-order.js", "as-push-confirm.js", "as-dashboard.js", "as-dashboard-drawing-request.js",
    "as-dashboard-columns.js", "as-finish-ask.js", "as-reintake-sheet.js", "erp-as-cancel.js",
    "erp-as-close-no-visit.js", "tablet-as-compare.js", "as-camera-bar.js", "as-board.js",
)
DEVICES = {
    "마우스 PC": {"foms_ptr": "fine", "foms_vw": "wide"},
    "태블릿": {"foms_ptr": "coarse", "foms_vw": "wide"},
    "휴대폰": {"foms_ptr": "coarse", "foms_vw": "narrow"},
    "처음 여는 기기": {},
}
_login = partial(login_admin_user, username="as_screens_same", name="홍길동")


def _day(offset: int) -> str:
    return (datetime.date.today() + datetime.timedelta(days=offset)).isoformat()


def _entry(name: str, kind: str, **more) -> dict:
    return {"id": name, "type": kind, "ts": f"{_day(-3)}T09:00:00", "text": f"<b>글</b> {name}", "by": "김철수", **more}


def _rich_shipment() -> dict:
    return {
        "as_content": "<div>문 처짐</div>",
        "as_content_2": "<div>옛 내용</div>",
        "as_pending": True,
        "as_blueprint": True,
        "as_billing": {"type": "paid", "decided": True, "amount": 30000},
        "construction_workers": ["이영희", "김철수"],
        "as_log": [
            _entry("a", "reception", cycle_id="c1"),
            _entry("b", "visit", cycle_id="c1", round=1),
            _entry("v", "verdict", cycle_id="c1", round=1, verdict="unresolved"),
            _entry("d", "reception", cycle_id="c2"),
            _entry("e", "plan", cycle_id="c2"),
            _entry("f", "memo", cycle_id="c2", legacy=True),
            _entry("g", "call", cycle_id="c2", deleted=True),
        ],
    }


def _structured(name: str, orderer: str, shipment: dict, visit: str) -> dict:
    waiting = [{"to": "RECEIVED"}]
    return {
        "parties": {"customer": {"name": name, "phone": "010-0000-0000"}, "orderer": {"name": orderer}},
        "site": {"address_full": "서울시 어딘가 1"},
        "shipment": shipment,
        "schedule": {"as_visit": {"date": visit, "time": "10:00", "availability": {"days": "주말", "note": "전화 먼저"}}},
        "as_lifecycle": {
            "current_cycle_id": "c2",
            "cycles": [
                {"cycle_id": "c1", "transitions": [*waiting, {"to": "COMPLETED"}], "received_date": _day(-9)},
                {"cycle_id": "c2", "transitions": waiting, "received_date": _day(-3)},
            ],
        },
    }


def _add(name: str, orderer: str, shipment: dict, status: str = "AS_RECEIVED", visit: str = "", **dates) -> Order:
    order = Order(
        received_date=_day(-20), customer_name=name, phone="010-0000-0000", address="서울시 어딘가 1", product="붙박이장",
        status=status, manager_name="이영희", as_received_date=_day(-3), is_erp_order=True,
        structured_data=_structured(name, orderer, shipment, visit), **dates,
    )
    db_session.add(order)
    db_session.commit()
    return order


def _seed() -> Order:
    """발주사 셋과 빈 발주사, 사진 있는 건과 없는 건, 미결 · 완료 건을 넣는다."""
    first = _add("홍길동", "라홈 강남", _rich_shipment(), visit=_day(1))
    _add("김철수", "하우드", {"as_content": "<div>서랍</div>", "sales_delivery": True}, visit=_day(-1))
    _add("이영희", "다른 가구", {"as_content": ""})
    _add("홍길동", "", _rich_shipment(), status="AS_COMPLETED", visit=_day(-2), as_completed_date=_day(-1))
    db_session.add(OrderAttachment(
        order_id=first.id, filename="a.jpg", file_type="image", category="as", file_size=1, storage_key="as/a.jpg",
    ))
    db_session.commit()
    return first


def _apply_style(tag) -> None:
    """옛 인라인 스타일을 새 템플릿이 쓰는 클래스나 hidden 으로 바꾼다."""
    raw = tag.attrs.pop("style", None)
    if raw is None:
        return
    now = STYLE_NOW.get(raw.replace(" ", "").rstrip(";"))
    if now is None:
        tag["style"] = raw
        return
    if "hidden" in now:
        tag["hidden"] = ""
    tag["class"] = [*tag.get("class", []), *now.get("class", "").split()]


def _shape(html: str) -> list:
    """견줄 모양만 남긴다. 설명글 · 줄 간격 · 묶음으로 옮긴 싣는 줄은 뺀다."""
    page = BeautifulSoup(html, "html.parser")
    for note in page.find_all(string=lambda text: isinstance(text, Comment)):
        note.extract()
    page.smooth()
    shape: list = []
    for node in page.descendants:
        if getattr(node, "attrs", None) is None:
            if text := " ".join(str(node).split()):
                shape.append(text)
            continue
        address = str(node.get("src") or node.get("href") or "")
        if node.name in ("script", "link") and any(f"/{name}" in address for name in BUNDLED):
            continue
        _apply_style(node)
        attrs = {key: sorted(value) if key == "class" else value for key, value in node.attrs.items()}
        shape.append((node.name, sorted(attrs.items(), key=lambda pair: pair[0])))
    return shape


@pytest.fixture
def both(app, monkeypatch):
    """옛 템플릿이 그려질 때마다 같은 값으로 새 템플릿을 그려 (이름, 옛 모양, 새 모양)을 모은다."""
    monkeypatch.delenv("FOMS_NEW_AREAS", raising=False)  # 새 코드를 켜고 돌려도 옛 화면을 열어야 견줄 수 있다
    drawn: list = []

    def redraw(_sender, template, context, **_more) -> None:
        if template.name not in NEW_NAMES:
            return
        values = {**context, "brands": brand_marks()}
        old = template.render(context)
        drawn.append((template.name, _shape(old), _shape(render_template(NEW_NAMES[template.name], **values))))

    with template_rendered.connected_to(redraw, app):
        yield drawn


def _open(client, monkeypatch, device: str, phone_screen: bool) -> Order:
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", str(phone_screen).lower())
    monkeypatch.setenv("FOMS_V3_AS_THUMB_ENABLED", "true")
    user = _login(client)
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", str(user.id))
    for name, value in DEVICES[device].items():
        client.set_cookie(name, value)
    return _seed()


def _check(drawn: list, name: str) -> None:
    assert [seen for seen, _old, _new in drawn] == [name], "옛 템플릿이 한 번 그려져야 합니다"
    _name, old, new = drawn[0]
    assert len(old) > 5, "빈 화면끼리 견주면 안 됩니다"
    assert new == old


@pytest.mark.parametrize("phone_screen", [True, False])
@pytest.mark.parametrize("device", list(DEVICES))
@pytest.mark.parametrize("query", ["tab=incomplete", "tab=completed&foms_shell=fragment", "tab=all&as_pc_table=1&sort=visit"])
def test_board_screen_same(client, both, monkeypatch, device, phone_screen, query):
    _open(client, monkeypatch, device, phone_screen)
    assert client.get(f"/erp/as?{query}", follow_redirects=True).status_code == 200
    _check(both, both[0][0])


@pytest.mark.parametrize("phone_screen", [True, False])
@pytest.mark.parametrize("page, total", [(1, 2), (1, 12), (6, 12), (12, 12)])
def test_page_numbers_same(app, client, monkeypatch, phone_screen, page, total):
    """쪽 번호 줄은 주문이 백 건을 넘어야 나온다. 받은 값에서 쪽만 바꿔 앞 · 가운데 · 끝을 그려 견준다."""
    monkeypatch.delenv("FOMS_NEW_AREAS", raising=False)
    _open(client, monkeypatch, "처음 여는 기기", phone_screen)
    drawn: list = []

    def redraw(_sender, template, context, **_more) -> None:
        if template.name == "cs/as_dashboard.html":
            values = {**context, "page": page, "total_pages": total}
            drawn.append((template.render(values), render_template(NEW_NAMES[template.name], **values, brands=brand_marks())))

    with template_rendered.connected_to(redraw, app):
        assert client.get("/erp/as?tab=incomplete", follow_redirects=True).status_code == 200
    [(old, new)] = drawn
    assert f"({page}/{total}페이지)" in old and "page-link" in old
    assert _shape(new) == _shape(old)


@pytest.mark.parametrize("address", ["erp_as_card_detail", "erp_as_timeline"])
@pytest.mark.parametrize("readonly", ["0", "1"])
def test_pieces_same(app, client, both, monkeypatch, address, readonly):
    order_id = _open(client, monkeypatch, "휴대폰", True).id
    with app.test_request_context():
        url = url_for(f"erp_as_page.{address}", order_id=order_id, readonly=readonly)
    assert client.get(url).status_code == 200
    _check(both, both[0][0])


@pytest.mark.parametrize("kind", ["entry", "badge", "cell"])
def test_saved_pieces_same(app, both, kind):
    """저장하고 나서 화면에 끼우는 조각도 옛것과 같다."""
    shipment = _rich_shipment()
    with app.test_request_context():
        if kind == "entry":
            for entry in shipment["as_log"]:
                as_orders._render_as_log_entry(entry)
        elif kind == "badge":
            for billing in ({}, shipment["as_billing"], {"type": "free", "decided": True}, {"type": "paid"}):
                as_orders._render_as_billing_badge(billing)
        else:
            as_orders._render_as_timeline_cell(7, {"shipment": shipment})
            as_orders._render_as_timeline_cell(7, {})
    assert both and any(old for _name, old, _new in both)
    for _name, old, new in both:
        assert new == old


@pytest.mark.parametrize("show_more, words", [("true", "이전 기록 더보기 (2)"), ("false", "이전 기록 2건은")])
def test_long_history_same(app, show_more, words):
    """기록이 많아 줄여 그린 목록. 나머지를 부르는 단추와, 단추 대신 내는 안내 글이 옛것과 같다."""
    view = as_log.build_as_timeline_view(
        {"shipment": {"as_log": [_entry(str(number), "memo") for number in range(5)]}}, recent_limit=3)
    assert view["has_more"] is True
    with app.test_request_context():
        old, new = (
            render_template_string(
                f"{{% from '{name}' import render_as_timeline %}}"
                f"{{{{ render_as_timeline(7, view, true, show_more={show_more}) }}}}", view=view)
            for name in (f"{PARTS}/as_card_macros.html", "as_visits/macros_history.html"))
    assert words in old
    assert _shape(new) == _shape(old)
