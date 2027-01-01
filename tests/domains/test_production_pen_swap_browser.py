"""펜으로 쓰는 사이에 도면팀이 도면을 바꾼 때 — 진짜 크롬으로 처음부터 끝까지 이어서 누른다(사장님 2027-01-01 "이전 기록으로 저장").

쓰는 중 → 도면 교체 → [저장] → 새 도면이 열리고, 쓴 것은 그 도면의 [이전] 단추에서 보인다. 쓰는 중에 긴급 알림 [확인]을 눌렀을 때 묻는 창도 여기서 본다.
크롬이 없는 곳에서는 건너뛴다.
"""
from __future__ import annotations

from urllib.parse import urlparse

import pytest

from db import db_session
from models import Order, ProductionDrawingNote, User
from foms.services.production.floor_alarm import SWITCH_ENV as ALARM_SWITCH
from tests.domains.test_production_drawing_notes_api import SWITCH, storage  # noqa: F401 — fixture 도 가져온다
from tests.domains.test_production_flow_read import cohort  # noqa: F401
from tests.domains.test_production_parts_swipe_browser import _card, _open, _order, _png, _says, _shot, browser  # noqa: F401
from tests.support.production_factory_seed import TABLET, set_cookies
from tests.support.production_part_claim_seed import login, make_user


def _day_answers(page, app, who) -> None:
    """판 다시 받기(``view=day``)는 어느 날 장인지 적은 머리글까지 있어야 끼운다 — ``_open`` 은 본문만 넘기므로 여기서 머리글도 넘긴다."""
    client = app.test_client()
    login(client, who)
    set_cookies(client, TABLET)

    def answer(route):
        u = urlparse(route.request.url)
        resp = client.get(f"{u.path}?{u.query}", headers={"X-Requested-With": "XMLHttpRequest"})
        db_session.remove()
        keep = {k: v for k, v in resp.headers.items() if k.lower().startswith(("x-foms", "content-type"))}
        route.fulfill(status=resp.status_code, body=resp.get_data(), headers=keep)

    page.route("**/*view=day*", answer)


@pytest.fixture
def writing(app, cohort, browser, storage, monkeypatch):  # noqa: F811
    """펜 권한이 있는 직원이 첫 도면에 선을 하나 그어 둔 화면."""
    monkeypatch.setenv(SWITCH, "on")
    monkeypatch.setenv(ALARM_SWITCH, "on")
    who = make_user("김재단", part="cut")
    db_session.get(User, who.id).production_pen_write = True
    db_session.commit()
    order = _order("가람", 2)
    for key in order.keys:
        storage.objects[key] = _png()
    page = _open(browser, app, who)
    _day_answers(page, app, who)
    _card(page, order).locator("[data-pp-open]").first.click()
    page.locator("[data-pp-pen-open]").click()
    page.wait_for_function("window.FomsPen && FomsPen.editing() && document.querySelector('[data-pp-ink]')")
    page.wait_for_timeout(600)
    box = page.locator("[data-pp-v-zoom]").bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    page.mouse.move(x - 100, y)
    page.mouse.down()
    page.mouse.move(x, y + 30)
    page.mouse.move(x + 100, y)
    page.mouse.up()
    page.wait_for_function("!document.querySelector('[data-pp-pen=save]').disabled")
    return page, order, who, storage


def _swap(order, store) -> str:
    """도면팀이 첫 도면을 새 도면으로 바꿔 넘겼다. 새 도면의 key 를 돌려준다."""
    row = db_session.get(Order, order.id)
    before = row.structured_data["drawing_current_files"]
    fresh = {**before[0], "key": before[0]["key"].replace("d0.png", "new0.png"), "filename": "new0.png"}
    row.structured_data = {**row.structured_data, "drawing_current_files": [fresh, *before[1:]],
                           "drawing_transfer_history": [{"action": "TRANSFER", "files": [fresh], "previous_current_files": before}]}
    db_session.commit()
    store.objects[fresh["key"]] = _png()
    return fresh["key"]


def test_쓰는_사이_도면이_바뀌면_이전_기록으로_남고_새_도면이_열린다(writing):
    page, order, who, store = writing
    fresh = _swap(order, store)
    page.locator('[data-pp-pen="save"]').click()
    page.wait_for_function("k => (document.querySelector('[data-pp-v-img]').getAttribute('src') || '').indexOf(k) > 0", arg="new0.png")
    page.wait_for_function("!document.querySelector('[data-pp-ptoast]').hidden")
    assert _says(page.locator("[data-pp-ptoast]")) == "도면이 바뀌어서 이전 기록으로 저장했어요."
    assert page.locator("[data-foms-home-status]").first.text_content() == ""  # 같은 글이 아래 단추를 가리지 않는다
    _shot(page, "pen_swap_new")
    db_session.expire_all()
    rows = db_session.query(ProductionDrawingNote).filter_by(order_id=order.id).all()
    assert [(r.drawing_key, r.owner_user_id) for r in rows] == [(order.keys[0], who.id)]  # 새 도면에는 아무것도 쓰지 않았다
    old = page.locator("[data-pp-pshow] [data-pp-show]:visible", has_text="이전")
    assert old.count() == 1, _says(page.locator("[data-pp-pbar]"))
    was = page.locator("[data-pp-v-img]").get_attribute("src")
    old.click()
    page.wait_for_function("s => document.querySelector('[data-pp-v-img]').getAttribute('src') !== s", arg=was)
    assert "바뀌기 전 도면" in _says(page.locator("[data-pp-pmeta]"))
    _shot(page, "pen_swap_old")
    assert page.evaluate("FomsPen.editing()") is False and fresh != order.keys[0]
    assert not page.errors, page.errors


def test_쓰는_중에_급한_알림을_확인하면_먼저_묻는다(writing):
    page, order, _who, _store = writing
    at = page.url
    acked = "document.dispatchEvent(new CustomEvent('foms:urgent-acked', {detail: {notification_id: 1, order_id: %d, notification_type: 'PRODUCTION_FLOOR_NEW'}}))"
    page.evaluate(acked % order.id)
    ask = page.locator(".foms-floor-leave")
    ask.wait_for(state="visible")
    assert "쓰던 내용이 아직 저장되지 않았어요." in _says(ask)
    _shot(page, "pen_leave_ask")
    ask.get_by_role("button", name="계속 쓰기").click()
    page.wait_for_timeout(300)
    assert ask.count() == 0 and page.url == at and page.evaluate("FomsPen.editing()") is True
    page.evaluate(acked % order.id)
    with page.expect_navigation():
        ask.get_by_role("button", name="저장하지 않고 이동").click()
    assert page.url != at and not page.errors, page.errors
