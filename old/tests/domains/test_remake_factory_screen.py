"""공장 태블릿 재시공 칩 · 카드(설계서 ``docs/specs/2026-12-16-remake-one-item_SPEC.md`` §6 · 시안 FactoryTablet 17-43줄).

서버가 그린 진짜 생산 첫 화면을 본다. 재시공은 진짜 API(접수 → 공장으로)로 만든다.
되돌리면 실패: 스위치가 꺼졌는데 칩 · 카드 · 쿼리가 생김 · 0건인데 칩이 보임 · 공장 일이 아닌 상태(접수 · 제작 완료)가 보임 ·
PC 에 단추가 생김 · 날짜가 없는데 '재방문 희망'이 보임 · 카드가 늘면 쿼리도 늚(N+1) · 단추 API 가 상태를 안 바꿈.
이름은 모두 지어낸 값이다(가짜고객 · 가짜기사 · 박공장).
"""
from __future__ import annotations

import copy

import pytest
from sqlalchemy import event
from sqlalchemy.orm.attributes import flag_modified

from db import db_session, engine
from foms.services.orders import remake_state as rs
from foms.services.production.remake_rows import remake_cards
from models import Order
from tests.domains.test_production_flow_read import cohort  # noqa: F401
from tests.domains.test_remake_api import _login, _order, _post, _register
from tests.support.production_factory_seed import PC, TABLET
from tests.support.production_part_claim_seed import make_user
from tests.support.production_page_get import get_page

HOME = "/erp/production/home"
CHIP = 'class="fph-rm-chip"'
CARD = "data-foms-remake-card"


@pytest.fixture(autouse=True)
def _remake_on(monkeypatch):
    monkeypatch.setenv(rs.FLAG, "true")


def _to_factory(client, *, note: str = "가짜 흠집") -> int:
    _login(client)
    oid = _order()
    assert _register(client, oid, note=note).status_code == 200
    assert _post(client, oid, "/decide", {"route": "factory"}).status_code == 200
    return oid


def _set_visit(oid: int, day: str) -> None:
    order = db_session.get(Order, oid)
    sd = copy.deepcopy(order.structured_data)
    sd["remake"]["cycles"][-1]["visit"] = {"date": day}
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()


def _home(client, who=None, cookies=TABLET) -> str:
    who = who or make_user("박공장", role="ADMIN", team="PRODUCTION")
    return get_page(client, who, HOME, cookies=cookies)


def test_switch_off_no_chip_no_card_no_query(client, cohort, monkeypatch) -> None:  # noqa: F811
    _to_factory(client)
    monkeypatch.setenv(rs.FLAG, "false")
    html = _home(client)
    assert CHIP not in html and CARD not in html and "remake.css" not in html and "foms-production-remake.js" not in html
    seen: list[str] = []
    listener = lambda *a: seen.append(a[2])  # noqa: E731
    event.listen(engine, "before_cursor_execute", listener)
    try:
        from foms.services.production.remake_rows import remake_screen
        assert remake_screen(db_session, None, partner_org="", can_act=True, pc_view=False) == {"remake_tab": None}
    finally:
        event.remove(engine, "before_cursor_execute", listener)
    assert seen == []


def test_no_factory_remake_no_chip(client, cohort) -> None:  # noqa: F811
    _login(client)
    oid = _order()
    assert _register(client, oid).status_code == 200      # 접수만 = 아직 공장 일이 아니다
    html = _home(client)
    assert CHIP not in html and CARD not in html


def test_tablet_card_and_buttons(client, cohort) -> None:  # noqa: F811
    oid = _to_factory(client, note="문짝 색이 달라요")
    html = _home(client)
    assert CHIP in html and "재시공 1</a>" in html
    assert f'data-order-id="{oid}"' in html and "재시공 1회" in html and "가짜고객" in html
    assert "이 장만 다시 만듭니다" in html and "가짜 붙박이장" in html and "까닭: 제작 잘못" in html and "“문짝 색이 달라요”" in html
    assert 'data-foms-remake-step="start"' in html and "제작 완료 → 출고로" in html
    assert "재방문 희망" not in html                       # 출고가 날을 안 잡았다
    assert "remake.css?v=" in html and "foms-production-remake.js?v=" in html


def test_visit_date_shows_only_when_set(client, cohort) -> None:  # noqa: F811
    oid = _to_factory(client)
    _set_visit(oid, "2026-12-19")
    assert "재방문 희망 12/19" in _home(client)


def test_pc_is_view_only(client, cohort) -> None:  # noqa: F811
    _to_factory(client)
    html = _home(client, cookies=PC)
    assert CARD in html and "data-foms-remake-step" not in html and "foms-production-remake.js" not in html


def test_buttons_move_status_and_card_leaves(client, cohort) -> None:  # noqa: F811
    oid = _to_factory(client)
    assert _post(client, oid, "/make", {"step": "start"}).get_json()["data"]["remake"]["status"] == rs.MAKING
    html = _home(client)
    assert 'data-status="MAKING"' in html and "제작 중" in html     # 만드는 중에도 카드는 남는다
    assert _post(client, oid, "/make", {"step": "done"}).get_json()["data"]["remake"]["status"] == rs.MADE
    html = _home(client)
    assert CARD not in html and CHIP not in html                     # 제작 완료 = 출고 몫


def test_query_count_flat(client, cohort) -> None:  # noqa: F811
    _to_factory(client)

    def count() -> tuple[int, int]:
        seen: list[str] = []
        listener = lambda *a: seen.append(a[2])  # noqa: E731
        event.listen(engine, "before_cursor_execute", listener)
        try:
            n = len(remake_cards(db_session, None))
        finally:
            event.remove(engine, "before_cursor_execute", listener)
        return n, len(seen)

    n1, q1 = count()
    _to_factory(client)
    _to_factory(client)
    n3, q3 = count()
    assert (n1, n3) == (1, 3) and q3 == q1
