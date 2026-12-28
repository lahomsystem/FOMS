"""주문서 뼈대 · 딸린 스크립트 · 옆 칸 조각이 옛것과 같은지 본다. 같은 주문을 옛 템플릿과 새 템플릿으로 그려 견준다."""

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
BODY = ("orders/partials/edit_order_body.html", "order_edit/edit_order_body.html")
TAIL = ("orders/partials/erp_order_js.html", "order_edit/erp_order_js.html")
FRAGMENT = ("partials/shared/foms_order_detail_fragment.html", "order_edit/foms_order_detail_fragment.html")
PANEL = ("orders/partials/order_detail_split_panel.html", "order_edit/order_detail_split_panel.html")
STAGE = "js/orders/erp-stage-override.js"

#: 주문서 묶음(dist/order-edit.js)에 들어 있어 따로 싣지 않는 스크립트.
IN_BUNDLE = {
    f"js/{name}.js"
    for name in (
        "orders/erp-channel-push-confirm", "orders/erp-send-trace", "orders/erp-discount-items", "orders/erp-name-chips",
        "orders/as-receive-draft", "orders/erp-date-multi", "orders/erp-order-as-rounds", "orders/erp-order-shared",
        "orders/erp-same-customer-notice", "orders/erp-as-drawing-panel", "orders/erp-construction-only",
        "orders/erp-measure-done", "orders/erp-item-construction-done", "orders/erp-items-master-detail",
        "orders/erp-order-autosave", "orders/erp-wdc-split", "orders/erp-spec-picker", "orders/erp-spec-calc",
        "foms/inline-edit", "orders/estimate-preview", "orders/estimate-table-columns", "orders/erp-order-cohort",
    )
}
#: 클래스로 바꾼 옛 인라인 스타일.
STYLES = {
    "order-sheet-start-hidden": "display: none;",
    "order-sheet-bar-empty": "width: 0%",
    "order-regional-progress": "height: 8px;",
    "order-blueprint-progress": "height: 20px;",
    "order-blueprint-drop": "border-style: dashed !important; cursor: pointer; background-color: #f8f9fa;",
    "order-blueprint-picture": "max-height: 500px; cursor: pointer; border: 1px solid #ddd;",
}
#: 본문이 부르는 PC 주문서의 클래스. 제 시험(test_same_e3h_a.py)이 옛 스타일과 견준다.
TAB_CLASS = re.compile(r"order-tab-.+")
#: 화면에 새로 적은 표지와 값.
ADDED = re.compile(r"data-(payment-toggle|pay-icon-.+|spec-picker-enabled|my-role|blueprint-.+|default-orderer|factory2-label)")

Event = tuple[Any, ...]


class _Page(HTMLParser):
    """태그 · 속성 · 글을 차례대로 적고, 싣는 파일은 따로 모은다."""

    def __init__(self) -> None:
        super().__init__()
        self.events: list[Event] = []
        self.files: list[str] = []
        self.inside = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {name: " ".join((value or "").split()) for name, value in attrs}
        address = values.get("src" if tag == "script" else "href", "")
        if tag in ("script", "link") and address:
            self.files.append(address.split("/static/")[-1].split("?")[0])
        if tag in ("script", "style"):
            self.inside = "" if values.get("type") == "application/json" else tag
        if tag not in ("script", "link", "style"):
            self.events.append(("열기", tag, values))

    def handle_endtag(self, tag: str) -> None:
        self.inside = ""
        if tag not in ("script", "style"):
            self.events.append(("닫기", tag))

    def handle_data(self, data: str) -> None:
        text = " ".join(data.split())
        if text and not self.inside:
            self.events.append(("글", text))


def _read(html: str) -> _Page:
    page = _Page()
    page.feed(with_logo_hashes(html))
    return page


def _as_old(event: Event) -> Event:
    """새 화면의 클래스 · 표지를 옛 화면의 인라인 스타일로 되돌려 놓는다."""
    if event[0] != "열기":
        return event
    values = {name: value for name, value in event[2].items() if not ADDED.fullmatch(name) and "erpTogglePayment" not in value}
    classes = [name for name in values.get("class", "").split() if name != "order-sheet-page" and not TAB_CLASS.fullmatch(name)]
    if styles := [STYLES[name] for name in classes if name in STYLES]:
        values["style"] = " ".join(styles)
    values["class"] = " ".join(name for name in classes if name not in STYLES)
    if not values["class"]:
        del values["class"]
    return event[0], event[1], values


def _without_tab_style(old: Event, new: Event) -> Event:
    """PC 주문서에서 클래스로 바꾼 자리와 금액 줄의 스타일은 옛것에서 빼고 본다."""
    if old[0] != "열기" or not any(TAB_CLASS.fullmatch(name) for name in new[2].get("class", "").split()):
        return old
    return old[0], old[1], {name: value for name, value in old[2].items() if name != "style"}


def _without_handlers(event: Event) -> Event:
    """단추 동작은 blueprint-tab.ts 와 payment-buttons.ts 로 옮겨 옛 화면에서도 빼고 본다. 견적서 인감의 onerror 도 같다."""
    if event[0] != "열기":
        return event
    moved = {"onclick", "ondrop", "ondragover", "ondragleave", "onchange", "onerror"}
    keep = {
        name: value for name, value in event[2].items()
        if name not in moved or not re.search(r"[bB]lueprint|backgroundColor|erp-est-hidden|erpTogglePayment", value)
    }
    if not keep.get("class", "x"):
        del keep["class"]
    if "class" in keep:
        keep["class"] = " ".join(keep["class"].split())
    return event[0], event[1], keep


@pytest.fixture()
def order(app: Any, request: pytest.FixtureRequest) -> int:
    erp = getattr(request, "param", True)
    made = Order(
        received_date="2026-08-11", customer_name="홍길동", phone="010-0000-0000", address="서울 어딘가 1", product="붙박이장",
        status="RECEIVED", is_erp_order=erp, is_regional=not erp, blueprint_image_url=None if erp else "/static/images/pay-coin.png",
        structured_data={"workflow": {"stage": "RECEIVED"}, "items": [{"product_name": "붙박이장"}]} if erp else None,
    )
    db_session.add(made)
    db_session.commit()
    return made.id


@pytest.fixture()
def boss(app: Any) -> int:
    user = User(username="e1h-boss", password="x", role="ADMIN", team="CS", name="김철수", is_active=True)
    db_session.add(user)
    db_session.commit()
    return user.id


def _draw(app: Any, name: str, order: int, user_id: int | None, **values: Any) -> str:
    from foms.areas.order_edit.service.view_context import build_order_edit_get_context

    with app.test_request_context(f"/edit/{order}"):
        session["user_id"] = user_id
        user = db_session.get(User, user_id) if user_id else None
        context = {**build_order_edit_get_context(db_session.get(Order, order), user=user), "preserved_args": {}, "current_user": user, **values}
        return render_template(name, **context)


both = pytest.mark.parametrize("order", [True, False], indirect=True, ids=["ERP 주문", "일반 지방 주문"])
FLAGS = {"flag_spec_picker": True, "flag_inline": True, "flag_offline_sw": True}


@both
@pytest.mark.parametrize("phone", [True, False], ids=["폰 폼도", "PC 폼만"])
@pytest.mark.parametrize("names", [BODY, FRAGMENT, PANEL], ids=["본문", "조각", "옆 칸"])
def test_page_draws_the_same(app: Any, order: int, boss: int, names: tuple[str, str], phone: bool) -> None:
    old, new = (_read(_draw(app, name, order, boss, erp_mobile_v2_enabled=phone, **FLAGS)) for name in names)
    before, after = [_without_handlers(event) for event in old.events], [_as_old(event) for event in new.events]
    assert len(before) > 200
    for number, (left, right) in enumerate(zip(before, after, strict=False)):
        assert right == _without_tab_style(left, new.events[number]), number
    assert len(after) == len(before)


def _scripts(page: _Page) -> list[str]:
    return [name for name in page.files if name.endswith(".js")]


@pytest.mark.parametrize("on", [True, False])
@pytest.mark.parametrize("names", [BODY, TAIL], ids=["본문", "딸린 것"])
def test_scripts_keep_their_order(app: Any, order: int, boss: int, names: tuple[str, str], on: bool) -> None:
    old, new = (_read(_draw(app, name, order, boss, **dict.fromkeys(FLAGS, on))) for name in names)
    rest = [name for name in _scripts(old) if name not in IN_BUNDLE]
    if names is TAIL:
        rest = [name for name in rest if name != STAGE] + ["dist/order-edit.js", STAGE]
    assert _scripts(new) == rest


@pytest.mark.parametrize("on", [True, False])
def test_styles_are_still_loaded(app: Any, order: int, boss: int, on: bool) -> None:
    old, new = (_read(_draw(app, name, order, boss, **dict.fromkeys(FLAGS, on))) for name in TAIL)
    in_bundle = set(re.findall(r"([\w-]+\.css)'", (ROOT / "frontend/order_edit/main.css").read_text(encoding="utf-8")))
    styles = [name for name in old.files if name.endswith(".css")]
    left = [name for name in styles if name.rsplit("/", 1)[-1] not in in_bundle]
    assert 0 < len(left) < len(styles)
    assert [name for name in new.files if name.endswith(".css")] == left


def _config(html: str) -> dict[str, str]:
    return next(event[2] for event in _read(html).events if event[0] == "열기" and event[2].get("id") == "erp-order-config")


@pytest.mark.parametrize("on", [True, False])
@pytest.mark.parametrize("known", [True, False], ids=["관리자", "모르는 사람"])
def test_page_values_are_the_old_ones(app: Any, order: int, boss: int, known: bool, on: bool) -> None:
    user = boss if known else None
    values = {"flag_spec_picker": on}
    script = re.search(r"<script>(.*?)</script>", _draw(app, TAIL[0], order, user, **values), flags=re.S)
    assert script
    page = _config(_draw(app, BODY[1], order, user, **values))
    icons = dict(re.findall(r'(\w+): "([^"]+)"', script[1]))
    names = {"depositConfirmed": "deposit-confirmed", "depositUnconfirmed": "deposit-unconfirmed",
             "balanceConfirmed": "balance-confirmed", "balanceUnconfirmed": "balance-unconfirmed"}
    assert icons == {old: page[f"data-pay-icon-{new}"] for old, new in names.items()}
    assert f"ERP_SPEC_PICKER_ENABLED = {page['data-spec-picker-enabled']};" in script[1]
    assert f'MY_ROLE = "{page["data-my-role"]}";' in script[1]
    assert page["data-my-role"] == ("ADMIN" if known else "")


def test_only_the_whole_page_is_marked(app: Any, order: int, boss: int) -> None:
    marked = [
        any("order-sheet-page" in event[2].get("class", "") for event in _read(_draw(app, name[1], order, boss)).events if event[0] == "열기")
        for name in (BODY, FRAGMENT, PANEL)
    ]
    assert marked == [True, False, False]


def _inline(html: str) -> list[str]:
    """화면에 바로 적힌 스크립트. 설명글과 빈칸은 뺀다."""
    found = re.findall(r"<script>(.*?)</script>", html, flags=re.S)
    return [" ".join(re.sub(r"^\s*//.*$", "", text, flags=re.M).split()) for text in found]


@pytest.mark.parametrize("names", [BODY, FRAGMENT, PANEL], ids=["본문", "조각", "옆 칸"])
def test_scripts_left_on_the_page_are_the_old_ones(app: Any, order: int, boss: int, names: tuple[str, str]) -> None:
    old, new = (_inline(_draw(app, name, order, boss, erp_mobile_v2_enabled=True)) for name in names)
    assert new == [text for text in old if "__ERP_PAYMENT_ICON_URLS" not in text]
    assert new


def _rules(css: str) -> list[tuple[str, str, frozenset[str]]]:
    """규칙을 (화면 너비 조건, 좁힌 앞머리를 뗀 선택자, important 를 뗀 줄들) 로 편다."""
    found: list[tuple[str, str, frozenset[str]]] = []
    media = ""
    for head, end in re.findall(r"([^{}]*)([{}])", re.sub(r"/\*.*?\*/", "", css, flags=re.S)):
        head = " ".join(head.split())
        if end == "{" and head.startswith("@media"):
            media = head
        elif end == "{":
            found.append((media, head, frozenset()))
        elif head:
            lines = frozenset(line.strip().replace(" !important", "") for line in head.split(";") if line.strip())
            found[-1] = (*found[-1][:2], lines)
        else:
            media = ""
    return found


def test_embedded_styles_keep_every_line() -> None:
    old = _rules((ROOT / "static/css/orders/erp-edit-embedded.css").read_text(encoding="utf-8"))
    new = _rules((ROOT / "frontend/order_edit/page/erp-edit-embedded.css").read_text(encoding="utf-8"))
    assert [(media, lines) for media, _, lines in new] == [(media, lines) for media, _, lines in old]
    names = re.compile(r"[.#][\w-]+")
    for (_, before, _), (_, after, _) in zip(old, new, strict=True):
        # 탭 묶음은 이 화면에 하나뿐이라, 힘이 센 id 로 바꿔 적은 곳이 있다.
        wanted = {("#orderTabContent" if name == ".tab-content" and "#orderTabContent" in after else name) for name in names.findall(before)}
        assert wanted <= set(names.findall(after)), after


def test_class_gives_what_the_inline_style_gave() -> None:
    css = re.sub(r"/\*.*?\*/", "", (ROOT / "frontend/order_edit/page/edit-order-body.css").read_text(encoding="utf-8"), flags=re.S)
    rules = {pick.split(".")[-1].strip(): set(re.findall(r"[\w-]+: [^;]+", body)) for pick, body in re.findall(r"([^{}]+)\{([^}]*)\}", css)}
    for name, style in STYLES.items():
        assert {line.strip() for line in rules[name]} == {line.strip() for line in style.split(";") if line.strip()}, name


CHECKS = ("measurement_completed", "regional_sales_order_upload", "regional_blueprint_sent", "regional_order_upload",
          "regional_cargo_sent", "regional_construction_info_sent")


@pytest.mark.parametrize("order", [False], indirect=True, ids=["일반 지방 주문"])
@pytest.mark.parametrize("ticked", CHECKS)
def test_each_regional_step_ticks_its_own_box(app: Any, order: int, boss: int, ticked: str) -> None:
    setattr(db_session.get(Order, order), ticked, True)
    db_session.commit()
    old, new = (_read(_draw(app, name, order, boss)) for name in BODY)
    boxes = [[event[2]["name"] for event in page.events if event[0] == "열기" and "checked" in event[2] and "regional-checkbox" in event[2].get("class", "")]
             for page in (old, new)]
    assert boxes == [[ticked], [ticked]]


@pytest.mark.parametrize("order", [False], indirect=True, ids=["일반 지방 주문"])
def test_blueprint_buttons_know_the_order(app: Any, order: int, boss: int) -> None:
    old, new = (_draw(app, name, order, boss) for name in BODY)
    assert re.findall(r"(openBlueprintViewer|deleteBlueprint)\D*(\d+)", "".join(re.findall(r'onclick="[^"]*"', old))) == [
        ({"view": "openBlueprintViewer", "delete": "deleteBlueprint"}[kind], number)
        for kind, number in re.findall(r'data-blueprint-(view|delete)="(\d+)"', new)
    ]
