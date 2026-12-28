"""새 주문 화면이 옛것과 같은지 본다. 같은 사람 · 같은 값으로 옛 템플릿과 새 템플릿을 그려 견준다."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest
from flask import render_template, session

from db import db_session
from models import User
from tests.areas.order_edit import test_same_e1h as body
from tests.areas.order_edit import test_same_e3h_a as tab

ROOT = Path(__file__).resolve().parents[3]
OLD, NEW = "orders/add_order.html", "order_new/add_order.html"
SHEET_JS, OUR_JS = "dist/order-edit.js", "dist/order-new-add.js"
STYLES = ["dist/order-edit.css", "dist/order-new-add.css"]
#: 옛 화면에서 스타일로 숨기던 자리. 새 화면은 d-none 으로 숨긴다.
HIDDEN = {"options_direct_group", "restore_direct_options_btn", "regional_fields"}
FLAGS = ("flag_spec_picker", "flag_inline", "flag_offline_sw")

Event = tuple[Any, ...]


def _person(role: str) -> int:
    user = User(username=f"n3h-{role}", password="x", role=role, team="CS" if role == "ADMIN" else "SALES", name="김철수", is_active=True)
    db_session.add(user)
    db_session.commit()
    return user.id


def _draw(app: Any, name: str, role: str = "ADMIN", **more: Any) -> str:
    user = db_session.query(User).filter_by(username=f"n3h-{role}").first()
    with app.test_request_context("/add"):
        session["user_id"] = user.id if user else _person(role)
        values = {"today": "2026-01-03", "current_time": "04:05", "current_user": db_session.get(User, session["user_id"])}
        return render_template(name, **{**values, **more})


def _from_old(event: Event) -> Event:
    event = tab._from_old(event)
    if event[0] == "열기" and event[2].get("id") in HIDDEN:
        assert event[3].pop("display") == "none"
        event[2]["class"] = f"{event[2].get('class', '')} d-none".strip()
    return event


def _is_config(event: Event) -> bool:
    return event[0] == "열기" and event[2].get("id") == "erp-order-config"


def _events(html: str, new: bool) -> list[Event]:
    """값을 두는 빈 상자는 제 시험이 따로 견주므로 뺀다."""
    found = [tab._from_new(event) if new else _from_old(event) for event in tab._events(html)]
    at = next(number for number, event in enumerate(found) if _is_config(event))
    return found[:at] + found[at + 2:]


@pytest.mark.parametrize("more", [
    {}, dict.fromkeys(FLAGS, True), {"erp_mobile_v2_enabled": True}, {"can_toggle_order_flags": True, "can_toggle_factory2_flag": True},
], ids=["그대로", "스위치 켬", "폰 화면", "표시를 바꿀 수 있음"])
@pytest.mark.parametrize("role", ["ADMIN", "VIEWER"], ids=["관리자", "보기만 하는 사람"])
def test_page_draws_the_same(app: Any, role: str, more: dict[str, Any]) -> None:
    before, after = _events(_draw(app, OLD, role, **more), False), _events(_draw(app, NEW, role, **more), True)
    assert len(before) > 700
    for number, (left, right) in enumerate(zip(before, after, strict=False)):
        assert right == left, number
    assert len(after) == len(before)


def test_long_text_keeps_every_space(app: Any) -> None:
    old, new = (re.findall(r"<textarea[^>]*>(.*?)</textarea>", _draw(app, name), flags=re.S) for name in (OLD, NEW))
    assert new == old
    assert any(text.count("\n") > 10 for text in old)


@pytest.mark.parametrize("on", [True, False])
def test_files_keep_their_order(app: Any, on: bool) -> None:
    old, new = (body._read(_draw(app, name, **dict.fromkeys(FLAGS, on))).files for name in (OLD, NEW))
    scripts = [name for name in old if name.endswith(".js") and name not in body.IN_BUNDLE and name != body.STAGE]
    assert [name for name in new if name.endswith(".js") and name not in (OUR_JS, SHEET_JS, body.STAGE)] == scripts
    assert new.index(OUR_JS) < new.index(SHEET_JS) < new.index(body.STAGE)
    in_bundle = set(re.findall(r"([\w-]+\.css)'", (ROOT / "frontend/order_edit/main.css").read_text(encoding="utf-8")))
    in_bundle.discard("erp-order-measurement-panel.css")  # 모든 화면의 머리말이 싣는 파일이라 그대로 남는다
    styles = [name for name in old if name.endswith(".css") and name.rsplit("/", 1)[-1] not in in_bundle]
    assert [name for name in new if name.endswith(".css") and name not in STYLES] == styles
    assert [name for name in new if name in STYLES] == STYLES


@pytest.mark.parametrize("on", [True, False])
@pytest.mark.parametrize("role", ["ADMIN", "VIEWER"])
def test_values_for_the_sheet(app: Any, role: str, on: bool) -> None:
    values = {"flag_spec_picker": on, "use_direct_upload": on}
    old, new = (_draw(app, name, role, **values) for name in (OLD, NEW))
    before, after = body._config(old), body._config(new)
    assert before.items() <= after.items()
    assert before["data-use-direct-upload"] == str(on).lower()
    icons = dict(re.findall(r'(\w+): "([^"]+pay-[^"]+)"', old))
    assert {name.replace("-", ""): after[f"data-pay-icon-{name}"] for name in (
        "deposit-confirmed", "deposit-unconfirmed", "balance-confirmed", "balance-unconfirmed")} == {key.lower(): value for key, value in icons.items()}
    assert (after["data-my-role"], after["data-spec-picker-enabled"]) == (role, str(on).lower())
    assert after["data-default-orderer"] and after["data-factory2-label"]


def test_style_keeps_its_lines() -> None:
    old = body._rules((ROOT / "templates" / OLD).read_text(encoding="utf-8").split("<style>")[1].split("</style>")[0])
    new = body._rules((ROOT / "frontend/order_new/add/page.css").read_text(encoding="utf-8"))
    assert new == [rule for rule in old if "toggle" not in rule[1]]
    assert "toggle-icon" not in (ROOT / "templates/order_new/add_order.html").read_text(encoding="utf-8")
