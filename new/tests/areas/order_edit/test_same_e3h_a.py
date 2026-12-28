"""PC 주문서가 옛것과 같은지 본다. 같은 주문을 옛 템플릿과 새 템플릿으로 그려 태그 · 속성 · 글을 차례대로 견준다."""

from __future__ import annotations

import re
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

import pytest
from flask import render_template, session

from db import db_session
from models import Order, User
from tests.support.asset_urls import with_logo_hashes

ROOT = Path(__file__).resolve().parents[3]
OLD, NEW = "orders/partials/erp_order_tab.html", "order_edit/erp_order_tab.html"

#: 클래스로 바꾼 옛 인라인 스타일.
STYLES = {
    "order-tab-start-hidden": "display: none",
    "order-tab-amount-row": "max-width: 16rem",
    "order-tab-coin-btn": "background: none; border: 0; padding: 0.1rem; cursor: pointer",
    "order-tab-attach-box": "border-style: dashed !important; background-color: #f8f9fa",
    "order-tab-attach-kind": "max-width: 140px",
    "order-tab-attach-file": "max-width: 420px",
    "order-tab-attach-progress": "height: 18px",
    "order-tab-attach-bar": "width: 0%",
}
#: 결제 확인 단추의 옛 onclick 과 새 표지.
PRESS = re.compile(r"window\.erpTogglePayment\(this, '(\w+)'\)")
#: 견적서는 제 시험(test_same_e7h.py)이 있어, 여기서는 그 안에서 바뀐 동작 하나만 뺀다.
STAMP = "erp-est-hidden"

Event = tuple[Any, ...]


class _Page(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.events: list[Event] = []
        self.quiet = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.quiet = tag in ("script", "style")
        if not self.quiet and tag != "link":
            self.events.append(("열기", tag, {name: " ".join((value or "").split()) for name, value in attrs}))

    def handle_endtag(self, tag: str) -> None:
        self.quiet = False
        if tag not in ("script", "style"):
            self.events.append(("닫기", tag))

    def handle_data(self, data: str) -> None:
        text = " ".join(data.split())
        if text and not self.quiet:
            self.events.append(("글", text))


def _lines(style: str) -> dict[str, str]:
    """스타일 글을 줄마다 나눈다. 같은 것을 두 번 적었으면 뒤엣것이 남는다."""
    pairs = [line.split(":", 1) for line in style.split(";") if line.strip()]
    return {name.strip(): " ".join(value.split()) for name, value in pairs}


def _from_old(event: Event) -> Event:
    if event[0] != "열기":
        return event
    values = dict(event[2])
    if press := PRESS.fullmatch(values.get("onclick", "")):
        del values["onclick"]
        values["data-payment-toggle"] = press[1]
    if STAMP in values.get("onerror", ""):
        del values["onerror"]
    style = _lines(values.pop("style", ""))
    if "d-flex" in values.get("class", "").split():
        style.pop("display", None)  # 부트스트랩의 d-flex 가 important 라 옛 화면에서도 숨겨지지 않는다
    return event[0], event[1], values, style


def _from_new(event: Event) -> Event:
    if event[0] != "열기":
        return event
    values = dict(event[2])
    style = _lines(values.pop("style", ""))
    classes = values.get("class", "").split()
    for name in classes:
        style.update(_lines(STYLES.get(name, "")))
    if "order-tab-coin-btn" in classes and values.get("aria-disabled") == "true":
        style["cursor"] = "default"
    if "class" in values:
        values["class"] = " ".join(name for name in classes if name not in STYLES)
    return event[0], event[1], values, style


KINDS = {
    "ERP 주문": {"is_erp_order": True},
    "지방 주문": {"is_erp_order": True, "is_regional": True},
    "AS 받은 주문": {"is_erp_order": True, "status": "AS_RECEIVED"},
    "네이버 주문": {"is_erp_order": True, "structured_data": {"source": "NAVER_SMARTSTORE", "workflow": {"stage": "RECEIVED"}}},
}


def _order(kind: str) -> int | None:
    if kind == "새 주문":
        return None
    values: dict[str, Any] = {
        "received_date": "2026-08-11", "customer_name": "홍길동", "phone": "010-0000-0000", "address": "서울 어딘가 1",
        "product": "붙박이장", "status": "RECEIVED",
        "structured_data": {"workflow": {"stage": "RECEIVED"}, "items": [{"product_name": "붙박이장"}]},
    }
    made = Order(**{**values, **KINDS[kind]})
    db_session.add(made)
    db_session.commit()
    return made.id


def _person(role: str) -> int:
    user = User(username=f"e3h-a-{role}", password="x", role=role, team="CS" if role == "ADMIN" else "SALES", name="김철수", is_active=True)
    db_session.add(user)
    db_session.commit()
    return user.id


def _draw(app: Any, name: str, order_id: int | None, user_id: int, **more: Any) -> str:
    from foms.areas.order_edit.service.view_context import build_order_edit_get_context

    with app.test_request_context(f"/edit/{order_id}" if order_id else "/add"):
        session["user_id"] = user_id
        user = db_session.get(User, user_id)
        if order_id:
            values = {**build_order_edit_get_context(db_session.get(Order, order_id), user=user), "preserved_args": {}}
        else:
            values = {"erp_order_default_stage_received": True, "erp_order_active": True}
        return render_template(name, **{**values, "current_user": user, **more})


def _events(html: str) -> list[Event]:
    page = _Page()
    page.feed(with_logo_hashes(html))
    return page.events


def _same(app: Any, order_id: int | None, user_id: int, **more: Any) -> str:
    old, new = (_draw(app, name, order_id, user_id, **more) for name in (OLD, NEW))
    before, after = [_from_old(event) for event in _events(old)], [_from_new(event) for event in _events(new)]
    assert len(before) > 500
    for number, (left, right) in enumerate(zip(before, after, strict=False)):
        assert right == left, number
    assert len(after) == len(before)
    return new


@pytest.mark.parametrize("role", ["ADMIN", "VIEWER"], ids=["관리자", "보기만 하는 사람"])
@pytest.mark.parametrize("kind", [*KINDS, "새 주문"])
def test_order_sheet_draws_the_same(app: Any, kind: str, role: str) -> None:
    new = _same(app, _order(kind), _person(role))
    assert new.count("data-payment-toggle=") == (2 if role == "ADMIN" else 0)
    assert new.count('aria-disabled="true"') >= (0 if role == "ADMIN" else 2)
    assert "onclick=" not in new
    assert ('id="erpOrderTabs"' in new) == (kind == "새 주문" or "erp-estimate-tab" in new)


@pytest.mark.parametrize("more", [
    {"erp_estimate_in_outer_tab": True},
    {"can_toggle_order_flags": False, "can_toggle_factory2_flag": False},
    {"can_toggle_order_flags": True, "can_toggle_factory2_flag": True},
    {"deposit_last_change": {"by": "이영희", "at": "08-11 10:00"}},
    {"flag_pen_record": True, "can_remove_drawing_file": True},
], ids=["견적서는 바깥 탭", "표시를 못 바꿈", "표시를 바꿈", "예약금 고친 사람", "펜 그림과 도면 지우기"])
def test_every_choice_draws_the_same(app: Any, more: dict[str, Any]) -> None:
    _same(app, _order("ERP 주문"), _person("ADMIN"), **more)


def test_class_gives_what_the_inline_style_gave() -> None:
    css = (ROOT / "frontend/order_edit/page/order-tab.css").read_text(encoding="utf-8")
    rules = {pick.strip(): _lines(body) for pick, body in re.findall(r"([^{}]+)\{([^}]*)\}", re.sub(r"/\*.*?\*/", "", css, flags=re.S))}
    wanted = {f"#erp-order .{name}": _lines(style) for name, style in STYLES.items()}
    wanted['#erp-order .order-tab-coin-btn[aria-disabled="true"]'] = {"cursor": "default"}
    assert rules == wanted
