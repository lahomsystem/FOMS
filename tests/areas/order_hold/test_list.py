"""주문 목록에 보이는 보류. 표 · 까닭 · 단추 · 경보 · 거르기 · 위쪽 숫자를 옛 화면과 새 화면에서 본다."""

from __future__ import annotations

import datetime
import re
from typing import Any

import pytest

from db import db_session
from foms.services.common import dashboard_cache
from foms.services.erp_sync_columns import sync_erp_flat_columns
from foms.services.order_hold.listing import short_date, with_particle
from models import Order, OrderFreelancerLink, User
from tests.areas.order_hold.scene import SHOE, Scene, day, ok
from tests.areas.order_hold.test_who_can import _add_freelancer
from tests.domains.test_shipment_separate_install_counts import _cache_on
from tests.support.session_login import login_user
from tests.support.users import create_user

pytestmark = pytest.mark.usefixtures("code", "phone_shell")

PC_ROW, TABLET_ROW, CARD = '<tr class="erp-main-row"', '<tr class="erp-main-row foms-tqrow"', '<article class="queue-card foms-queue-card-v2"'


@pytest.fixture
def phone_shell(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", "*")
    monkeypatch.delenv("REDIS_URL", raising=False)
    dashboard_cache.reset_dashboard_cache_runtime_for_tests()


@pytest.fixture
def board(scene: Scene) -> "Board":
    return Board(scene)


class Board:
    """주문 몇 건과 그 주문이 보이는 목록."""

    def __init__(self, scene: Scene) -> None:
        self.scene = scene
        db_session.query(Order).delete()
        db_session.commit()

    def add(self, stage: str = "PRODUCTION", *, days: int = 60, **more: Any) -> int:
        """시공일이 ``days`` 일 뒤인 주문. 60일 뒤면 늦음 경보가 붙지 않는다."""
        order_id = self.scene.make(stage, date=day(days), **more)
        order = self.scene.order
        sync_erp_flat_columns(order, order.structured_data)
        db_session.commit()
        return order_id

    def hold(self, order_id: int, **more: Any) -> int:
        self.scene.id = order_id
        ok(self.scene.hold(**more))
        return order_id

    def age(self, order_id: int, **saved: Any) -> None:
        """적힌 보류를 지난 날의 것으로 바꾼다."""
        order = db_session.get(Order, order_id)
        doc = {**order.structured_data}
        doc["workflow"] = {**doc["workflow"], "hold": {**doc["workflow"]["hold"], **saved}}
        order.structured_data = doc
        db_session.commit()

    def page(self, query: str = "", who: int | None = None) -> str:
        login_user(self.scene.client, db_session.get(User, who or self.scene.staff))
        answer = self.scene.client.get(f"/erp/dashboard?{query}")
        assert answer.status_code == 200, answer.status_code
        return re.sub(r"\s+", " ", answer.get_data(as_text=True))

    def rows(self, query: str = "", start: str = PC_ROW) -> list[int]:
        return [int(number) for number in re.findall(re.escape(start) + r' data-order-id="(\d+)"', self.page(query))]


def cut(page: str, order_id: int, start: str = PC_ROW) -> str:
    begin = page.index(f'{start} data-order-id="{order_id}"')
    return page[begin:page.index("</article>" if start == CARD else "</tr>", begin)]


def step(page: str, name: str) -> str:
    """프로세스 맵에서 그 단계 칸."""
    begin = page.index(f'data-stage="{name}" role="button"')
    return page[begin:page.index("erp-pro-pipeline__label", begin)]


def tab(page: str, name: str) -> str:
    return re.search(rf'<a class="hd-tab" href="[^"]*"[^>]*>({name}[^<]*)</a>', page)[1].strip()


def alarms(page: str, name: str) -> int:
    found = re.search(r'title="경보">(\d+)<', step(page, name))
    return int(found[1]) if found else 0


def test_row_says_why_and_who_checks_when(board: Board) -> None:
    held, free = board.hold(board.add(), memo="직원 메모"), board.add()
    page = board.page("view=queue")
    for start in (PC_ROW, TABLET_ROW, CARD):
        row = cut(page, held, start)
        assert '<span class="foms-hold-tag">보류</span>' in row
        assert '<div class="hd-why">자재가 안 들어옴<span>오늘부터</span></div>' in row
        assert f'<div class="hd-sub">CS팀이 {short_date(day(7))}에 다시 확인합니다</div>' in row
        assert f'class="hd-t" data-hold-do="free" data-order-id="{held}" aria-label="홍길동 주문 보류 풀기">보류 풀기</button>' in row
        assert "직원 메모" not in row and "멈춤" not in row
        row = cut(page, free, start)
        assert f'class="hd-t hd-t--q" data-hold-do="hold" data-order-id="{free}" aria-label="홍길동 주문 보류">보류</button>' in row
        assert "hd-why" not in row and "foms-hold-tag" not in row


def test_row_of_some_items_and_late_check(board: Board) -> None:
    order_id = board.hold(board.add(), items=[SHOE])
    board.age(order_id, check_date=day(0))
    assert '<div class="hd-sub">오늘 CS팀이 다시 확인합니다</div>' in cut(board.page(), order_id)
    held_at = (datetime.datetime.fromisoformat(day(-9)) + datetime.timedelta(hours=3)).isoformat()
    board.age(order_id, check_date=day(-2), held_at=held_at)
    page = board.page("view=queue")
    for start in (PC_ROW, TABLET_ROW, CARD):
        row = cut(page, order_id, start)
        assert '<span class="foms-hold-tag">일부 보류</span>' in row and "확인일 지남" in row
        assert '<span>9일째</span></div><div class="hd-sub hd-only">신발장만 멈춤</div>' in row
        assert '<span class="hd-late">CS팀 확인일이 2일 지났습니다</span>' in row


def test_old_hold_has_no_reason(board: Board) -> None:
    order_id = board.add(status="ON_HOLD")
    row = cut(board.page(), order_id)
    assert '<div class="hd-why">까닭 없음</div></div><button type="button" class="hd-t" data-hold-do="free"' in row


def test_finished_order_and_reader_have_no_button(board: Board) -> None:
    done, open_order = board.add("COMPLETED"), board.add()
    assert "data-hold-do" not in cut(board.page(), done)
    reader = create_user("reader", "가짜공장", team="PRODUCTION", hash_password=False, returns="id")
    assert "data-hold-do" not in cut(board.page(who=reader), open_order)


def test_freelancer_sees_button_only_on_own_orders(board: Board) -> None:
    free = _add_freelancer("가짜프리")
    other, mine = board.add(), board.add(parties={"customer": {"name": "홍길동"}, "manager": {"name": "가짜프리"}})
    if not db_session.query(OrderFreelancerLink).filter_by(order_id=mine, user_id=free).count():
        db_session.add(OrderFreelancerLink(order_id=mine, user_id=free, relation="MANAGER_PRIMARY"))
        db_session.commit()
    page = board.page("view=queue", who=free)
    assert f'data-order-id="{other}"' not in page
    assert 'data-hold-do="hold"' in cut(page, mine) and "전체 1" == tab(page, "전체")


@pytest.mark.parametrize("some", [False, True])
def test_late_alarm_stops_only_when_whole_order_is_held(board: Board, some: bool) -> None:
    order_id = board.add(days=0)
    before = board.page()
    assert "시공D-" in cut(before, order_id) and alarms(before, "생산") == 1
    board.hold(order_id, **({"items": [SHOE]} if some else {}))
    page = board.page("view=queue")
    assert ("시공D-" in cut(page, order_id)) is some
    assert alarms(page, "생산") == int(some)
    assert tab(page, "경보") == f"경보 {int(some)}"
    assert board.rows("has_alert=1") == ([order_id] if some else [])
    assert board.rows("alert_type=construction_d3") == ([order_id] if some else [])


def test_three_alarm_places_agree(board: Board) -> None:
    late, urgent = board.add(days=0), board.add(flags={"urgent": True})
    overdue = board.hold(board.add())
    board.age(overdue, check_date=day(-1))
    held_urgent = board.hold(board.add(flags={"urgent": True}))
    board.hold(board.add(days=0))
    board.add()
    page = board.page("view=queue")
    badges = [row for row in board.rows() if re.search(r'class="(badge bg-(danger|warning text-dark) fw-bold|hd-past)', cut(page, row))]
    assert set(badges) == {late, urgent, overdue, held_urgent}
    assert set(board.rows("has_alert=1")) == set(badges)
    assert alarms(page, "생산") == len(badges) and tab(page, "경보") == "경보 4" and tab(page, "전체") == "전체 6"


def test_map_links_to_held_orders_of_one_stage(board: Board) -> None:
    held = [board.hold(board.add()), board.hold(board.add(), items=[SHOE])]
    board.hold(board.add("DRAWING"))
    board.add("CONFIRM")
    page = board.page("mine=")
    link = re.search(r'<a class="hd-n"[^>]*title="생산 단계의 보류 주문만 봅니다" href="([^"]*)">보류 2</a>', step(page, "생산"))
    assert "hd-n" not in step(page, "고객컨펌")
    query = link[1].split("?")[1].replace("&amp;", "&")
    assert set(board.rows(query)) == set(held)


def test_only_held_orders_come_in_check_order(board: Board) -> None:
    old = board.add(status="ON_HOLD")
    late, soon = board.hold(board.add(), check_date=day(20)), board.hold(board.add(), check_date=day(3), items=[SHOE])
    board.add()
    for start in (PC_ROW, CARD):
        assert board.rows("view=queue&hold=1", start) == [soon, late, old]
    assert board.rows("status=ON_HOLD") == [soon, late, old]
    assert board.rows("hold=1&stage=%EC%83%9D%EC%82%B0&q=%ED%99%8D%EA%B8%B8%EB%8F%99&team=PRODUCTION") == [soon, late, old]
    page = board.page("view=queue&hold=1")
    assert 'name="hold" checked' in page and '보류만 <span class="hd-ct">3</span>' in page
    assert tab(page, "보류") == "보류 3" and 'hold=1" aria-current="page"' in page


def test_check_order_and_filter_hold_across_pages(board: Board, monkeypatch: pytest.MonkeyPatch) -> None:
    held = [board.hold(board.add(), check_date=day(60 - number)) for number in range(52)]
    page = board.page("view=queue&hold=1")
    links = [link.replace("&amp;", "&") for link in re.findall(r'href="(/erp/dashboard\?[^"]*page=2[^"]*)"', page)]
    assert len(links) >= 2 and all("hold=1" in link for link in links)
    assert board.rows("hold=1") == held[::-1][:50]
    assert board.rows("hold=1&page=2") == held[::-1][50:]
    assert board.rows("view=queue&hold=1&mobile_chunk=1&page=2", CARD) == held[::-1][50:]
    assert re.search(r'href="[^"]*sort=construction_date[^"]*hold=1', page)


def test_counts_change_at_once_while_cached(board: Board, monkeypatch: pytest.MonkeyPatch) -> None:
    cached = _cache_on(monkeypatch)
    order_id = board.add()
    assert "보류 1" not in step(board.page(), "생산")
    board.hold(order_id)
    assert "보류 1" in step(board.page(), "생산")
    board.scene.id = order_id
    ok(board.scene.free())
    assert "보류 1" not in step(board.page(), "생산")
    assert any("summary_counts" in key for key in cached.store)


def test_stage_choices_include_cs(board: Board) -> None:
    order_id = board.add("CS")
    page = board.page("view=queue")
    assert page.count('<option value="CS" >CS</option>') == 2
    assert board.rows("stage=CS") == [order_id]


def test_switched_off_screen_has_nothing_new(board: Board, monkeypatch: pytest.MonkeyPatch) -> None:
    held, late = board.hold(board.add(), items=[SHOE]), board.hold(board.add(days=0))
    monkeypatch.setenv("FOMS_ORDER_HOLD", "0")
    page = board.page("view=queue")
    assert not re.search(r'class="hd-|data-hold|hold=1|name="hold"|<option value="CS" >CS</option>|확인일', page)
    assert set(board.rows("hold=1")) == {held, late}
    assert cut(page, held).count('<span class="foms-hold-tag">보류</span>') == 1
    assert "시공D-" in cut(page, late) and 'title="임박">1<' in step(page, "생산")


@pytest.mark.parametrize(("name", "text"), [("영업팀", "영업팀이"), ("모의가구", "모의가구가"), ("홍길동", "홍길동이"), ("LX", "LX가")])
def test_particle(name: str, text: str) -> None:
    assert with_particle(name) == text


def test_short_date() -> None:
    assert short_date("2027-01-04") == "1/4(월)"
