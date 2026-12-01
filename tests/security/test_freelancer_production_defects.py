"""켜진 프리랜서의 생산 '불량' 탭(설계서 ``docs/specs/2026-12-01-production-defect-board_SPEC.md`` §4-5 · §8-1 ①) — 자기 주문만.

첫 화면 행에 있는 내 주문의 줄만 보이고 탭 숫자(오늘 알린 수)도 내 주문으로 센다. 첫 화면 밖 줄(내 묘비 · 끝난 주문)은 범위를
다시 판정하지 않고 아예 안 보인다(안전한 쪽). 준비물 · 새는지 보는 법은 ``test_freelancer_production_home.py`` 와 같다
(``tests/support/freelancer_production_home_seed.py``). 모든 이름 · 번호는 가짜 값이다.
"""
from __future__ import annotations

import datetime

from db import db_session
from foms.services.datetime_kst import get_today_kst
from foms.services.production import defect_board_read
from models import ProductionDefect
from tests.security.test_freelancer_production_home import _WRITE_MARKERS, _get, world  # noqa: F401 — fixture
from tests.support.freelancer_production_home_seed import DEVICES, HOME, leaks


def test_defects_tab_is_own_only(world, app, monkeypatch):
    """남의 주문 · 남의 묘비 불량이 있는 상태에서: 프리랜서 가 = 내 줄 하나 · 숫자 1, 회사 영업 직원(대조군) = 전부.

    음성 대조군 둘: 거르기를 끄면 프리랜서에게도 남의 줄이 샌다 · 스위치를 끄면 탭이 없다.
    """
    monkeypatch.setenv("FOMS_PRODUCTION_DEFECT_BOARD", "on")
    at = defect_board_read.kst_day_start_utc(get_today_kst()) + datetime.timedelta(minutes=30)
    for order in [world.own, world.own_tomb, *world.foreign]:
        db_session.add(ProductionDefect(order_id=order.id, reason="파손", reported_at=at, customer_name=order.customer,
                                        reported_by_name="가짜엣지", reported_by_label="엣지"))
    db_session.commit()
    path = f"{HOME}?tab=defects"
    for device in sorted(DEVICES):
        mine = _get(app, world.fl_a, path, device)
        assert world.own.customer in mine and leaks(mine, world.foreign) == [], device
        assert '불량 <small class="is-hot">1</small>' in mine and mine.count("data-foms-defect=") == 1, device
        assert [m for m in _WRITE_MARKERS if m in mine] == [], device
        staff = _get(app, world.staff, path, device)
        assert [o.customer for o in [world.b_order, world.staff_order, *world.other_tombs] if o.customer not in staff] == []
    assert '불량 <small class="is-hot">1</small>' in _get(app, world.fl_a, f"{HOME}?tab=all", "tablet")  # 다른 탭 숫자도 내 것만
    monkeypatch.setattr(defect_board_read, "production_home_mine_only", lambda user: False)
    assert leaks(_get(app, world.fl_a, path, "tablet"), world.foreign) != []  # 거르기를 끄면 샌다(빈 검사가 아니다)
    monkeypatch.setenv("FOMS_PRODUCTION_DEFECT_BOARD", "off")
    assert "data-foms-defect" not in _get(app, world.fl_a, path, "tablet")
