"""주문 화면에 보류 자리가 나오는지, 창을 그릴 값이 오는지 본다."""

from __future__ import annotations

from typing import Any

import pytest

from db import db_session
from foms.services.order_hold.ask import held_order
from models import User
from tests.areas.order_hold.scene import SHOE, Scene, ok
from tests.support.session_login import login_user

MARKS = ("data-hold-order", "data-hold-mark", "data-hold-now", "data-hold-button")


@pytest.fixture(params=[1, 2], ids=["PC 주문서만", "휴대폰 주문서도"])
def forms(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> int:
    """서버가 보내는 주문서 수. 휴대폰 화면을 켜면 둘 다 보내고, 브라우저가 너비에 맞는 것만 남긴다."""
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "1" if request.param == 2 else "")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", "all")
    return int(request.param)


def page(scene: Scene, url: str) -> str:
    login_user(scene.client, db_session.get(User, scene.who))
    answer = scene.client.get(url)
    assert answer.status_code == 200, answer.headers.get("Location")
    return answer.get_data(as_text=True)


@pytest.mark.parametrize("pane", ["", "?pane=1"], ids=["한 화면", "옆 칸"])
def test_saved_order_has_a_place_for_the_hold(scene: Scene, code: str, forms: int, pane: str) -> None:
    html = page(scene, f"/edit/{scene.id}{pane}")
    assert [html.count(mark) for mark in MARKS] == [forms] * 4
    assert html.count(f'data-hold-order="{scene.id}"') == forms
    assert html.count('id="order-hold-root"') == 1 and 'data-side="staff"' in html
    assert "dist/order-hold.css" in html and "dist/order-hold.js" in html


def test_unsaved_order_has_no_place_but_can_still_ask(scene: Scene, code: str, forms: int) -> None:
    drafts = [page(scene, "/add")]
    scene.make(meta={"draft": True})
    drafts.append(page(scene, f"/edit/{scene.id}"))
    for html in drafts:
        assert not any(mark in html for mark in MARKS)
        assert 'id="order-hold-root"' in html


def test_nothing_shows_while_the_switch_is_off(scene: Scene, code: str, forms: int, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FOMS_ORDER_HOLD", "")
    html = page(scene, f"/edit/{scene.id}")
    assert ('id="erp-mobile-sec-customer"' in html) == (forms == 2)
    assert not any(mark in html for mark in (*MARKS, "hd-head", "hd-slot", "hd-now", "order-hold"))


def test_window_shows_whose_order_it_is(scene: Scene) -> None:
    shown = scene.show()
    assert (shown["order_id"], shown["customer_name"], shown["product"]) == (scene.id, "홍길동", "붙박이장, 신발장")
    assert shown["stage_team"]


def test_question_names_the_order_and_its_stage(scene: Scene, code: str) -> None:
    ok(scene.hold(items=[SHOE]))
    shown: dict[str, Any] = held_order(scene.order, db_session.get(User, scene.staff))
    assert (shown["order_id"], shown["customer_name"], shown["stage"]) == (scene.id, "홍길동", "PRODUCTION")
    assert shown["product"] == "붙박이장, 신발장"
