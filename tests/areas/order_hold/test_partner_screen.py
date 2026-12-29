"""협력사 화면에 보이는 보류. 옛 화면과 새 화면에서 표 · 까닭 · 단추 · 건수 · 차례를 보고, 직원 메모가 새지 않는지 확인한다."""

from __future__ import annotations

import re
from typing import Any

import pytest
from sqlalchemy import event

from db import db_session
from foms.services.order_hold.shown import short_date
from models import User
from tests.areas.order_hold.scene import SECRET, SHOE, TEAM_CS, Scene, day, ok
from tests.support.session_login import login_user

pytestmark = pytest.mark.usefixtures("code")

OURS = "가상가구"


class Portal:
    """협력사 주문 몇 건과 협력사 화면."""

    def __init__(self, scene: Scene) -> None:
        self.scene = scene
        scene.who = scene.partner

    def add(self, stage: str = "PRODUCTION", **more: Any) -> int:
        return self.scene.make(stage, org=OURS, **more)

    def hold(self, order_id: int, **more: Any) -> int:
        """협력사가 건 보류."""
        self.scene.id = order_id
        ok(self.scene.call("post", **{"reason": "고객이 시공을 미룸", "check_date": day(4),
                                      "owner": {"kind": "partner", "id": self.scene.orgs[OURS]}, **more}))
        return order_id

    def staff_hold(self, order_id: int, **more: Any) -> int:
        """본사가 건 보류. 직원끼리만 보는 메모를 남긴다."""
        self.scene.id, self.scene.who = order_id, self.scene.staff
        ok(self.scene.hold(owner=TEAM_CS, memo=SECRET, **more))
        self.scene.who = self.scene.partner
        return order_id

    def page(self, query: str = "", path: str = "/partner") -> str:
        login_user(self.scene.client, db_session.get(User, self.scene.partner))
        answer = self.scene.client.get(f"{path}?{query}")
        assert answer.status_code == 200, answer.status_code
        return re.sub(r">\s+<", "><", re.sub(r"\s+", " ", answer.get_data(as_text=True)))

    def detail(self, order_id: int) -> str:
        return self.page(path=f"/partner/orders/{order_id}")

    def pc_rows(self, query: str) -> list[int]:
        return [int(number) for number in re.findall(r'<tr class="pp-grid__row[^>]*/partner/orders/(\d+)', self.page(query))]

    def phone_rows(self, query: str) -> list[int]:
        return [int(number) for number in re.findall(r'<div class="pp-row[^"]*" data-pp-order-id="(\d+)"', self.page(query))]


@pytest.fixture
def portal(scene: Scene) -> Portal:
    return Portal(scene)


def both_rows(page: str, order_id: int) -> tuple[str, str]:
    """PC 표의 줄과 휴대폰의 줄."""
    pc = page[page.index(f'data-pp-row-href="/partner/orders/{order_id}'):]
    phone = page[page.index(f'data-pp-order-id="{order_id}"'):]
    return pc[:pc.index("</tr>")], phone[:phone.index("</button></div>") if "data-hold-do" in phone[:2500] else 2500]


def step(page: str, name: str) -> str:
    """프로세스 맵에서 그 단계 칸."""
    end = page.index(f"'{name}' 단계만 보기")
    return page[page.rindex("erp-pro-pipeline__count", 0, end):end]


def test_own_hold_shows_reason_and_can_be_released(portal: Portal) -> None:
    held, free = portal.hold(portal.add()), portal.add()
    page = portal.page("view=orders")
    for row in both_rows(page, held):
        assert '<span class="foms-hold-tag">보류</span>' in row
        assert '<div class="hd-why">고객이 시공을 미룸<span>오늘부터</span></div>' in row
        assert f'<div class="hd-sub">가상가구가 {short_date(day(4))}에 다시 확인합니다</div>' in row
        assert f'data-hold-do="free" data-order-id="{held}" aria-label="홍길동 주문 보류 풀기"' in row
        assert "공장에서 만들고 있습니다" not in row
    for row in both_rows(page, free):
        assert f'data-hold-do="hold" data-order-id="{free}" aria-label="홍길동 주문 보류"' in row
        assert "공장에서 만들고 있습니다" in row and "foms-hold-tag" not in row


def test_head_office_hold_has_no_button_and_no_staff_memo(portal: Portal) -> None:
    held = portal.staff_hold(portal.add())
    page = portal.page("view=orders")
    assert page.count(f"본사가 {short_date(day(7))}에 다시 확인합니다") == 2 and page.count("자재가 안 들어옴") == 2
    assert "data-hold-do" not in page and "CS팀" not in page
    shown = portal.scene.call("get").get_data(as_text=True)
    drawing_tab = portal.page("turn=1")
    for text in (page, portal.detail(held), shown, drawing_tab, portal.page("", "/partner/shipments")):
        assert SECRET not in text and "ON_HOLD" not in text


def test_part_of_an_order_is_named(portal: Portal) -> None:
    held = portal.hold(portal.add(), items=[SHOE])
    for row in both_rows(portal.page("view=orders"), held):
        assert '<span class="foms-hold-tag">일부 보류</span>' in row and "신발장만 멈춤" in row
    assert "<td>붙박이장, 신발장</td>" in portal.page("view=orders")


def test_finished_order_cannot_be_held(portal: Portal) -> None:
    portal.add("COMPLETED")
    page = portal.page("view=orders")
    assert "끝났습니다" in page and "data-hold-do" not in page


def test_counts_and_links(portal: Portal) -> None:
    portal.hold(portal.add())
    portal.staff_hold(portal.add())
    portal.hold(portal.add("CONSTRUCTION"))
    portal.add("DRAWING")
    page = portal.page("view=orders")
    assert re.search(r'<a class="hd-n" href="/partner\?stage=[^"]*&amp;hold=1"[^>]*>보류 2</a>', step(page, "생산 중"))
    assert "보류 1" in step(page, "시공 예정") and "보류" not in step(page, "도면 작업 중")
    assert '보류만 <span class="hd-ct">3</span>' in page and page.index("보류만") < page.index("내 담당")
    assert re.search(r'전체 4</a><a class="chip foms-chip" href="/partner\?hold=1">보류 3</a>', page)


def test_only_held_orders_come_in_check_order(portal: Portal) -> None:
    old = portal.add(status="ON_HOLD")
    late, soon = portal.hold(portal.add(date=day(1)), check_date=day(20)), portal.hold(portal.add(date=day(30)), check_date=day(3))
    portal.add()
    assert portal.pc_rows("hold=1") == portal.phone_rows("hold=1") == [soon, late, old]
    assert portal.pc_rows("hold=1&sort=check&q=홍길동") == [soon, late, old]
    assert portal.pc_rows("hold=1&sort=date") == portal.phone_rows("hold=1&sort=date") == [late, old, soon]
    page = portal.page("hold=1")
    assert 'name="hold" value="1" checked' in page and '<a class="chip foms-chip is-active" href="/partner?hold=1">보류 3</a>' in page
    assert '<input type="hidden" name="hold" value="1">' in page and "sort=recent&amp;hold=1" in page
    assert page.count("foms-section-header__title") == 1 and "보기" in page


def test_order_page_has_places_for_both_heads(portal: Portal) -> None:
    order_id = portal.add()
    page = portal.detail(order_id)
    assert [page.count(mark) for mark in (f'data-hold-order="{order_id}"', "data-hold-mark", "data-hold-now", "data-hold-button")] == [2] * 4
    assert 'data-side="partner" data-api="/api/partner/orders/"' in page
    assert "dist/order-hold.css" in page and "dist/order-hold.js" in page


def test_drawing_tab_marks_held_orders(portal: Portal) -> None:
    portal.staff_hold(portal.add("CONFIRM", drawing_status="CONFIRMED"))
    page = portal.page("turn=1")
    assert re.search(r'class="pp-tcard".*?<span class="foms-hold-tag">보류</span></div>', page)


def test_nothing_shows_while_the_switch_is_off(portal: Portal, monkeypatch: pytest.MonkeyPatch) -> None:
    held = portal.hold(portal.add())
    monkeypatch.setenv("FOMS_ORDER_HOLD", "")
    for page in (portal.page("hold=1"), portal.page("view=orders&hold=1"), portal.page("turn=1"), portal.detail(held)):
        assert not re.search(r"hd-|order-hold|data-hold|[?;]hold=|보류", page)
    assert portal.pc_rows("hold=1") == [held]


def test_list_reads_the_hold_without_another_query(portal: Portal, monkeypatch: pytest.MonkeyPatch) -> None:
    portal.hold(portal.add(), items=[SHOE])
    portal.page("view=orders")
    sent: list[str] = []
    engine = db_session.get_bind()

    def count(*args: Any) -> None:
        sent.append(args[2])

    event.listen(engine, "before_cursor_execute", count)
    try:
        portal.page("view=orders")
        with_hold = len(sent)
        sent.clear()
        monkeypatch.setenv("FOMS_ORDER_HOLD", "")
        portal.page("view=orders")
    finally:
        event.remove(engine, "before_cursor_execute", count)
    assert with_hold == len(sent) > 0
