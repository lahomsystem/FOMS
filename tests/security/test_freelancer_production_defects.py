"""켜진 프리랜서의 생산 '불량' 탭(설계서 ``docs/specs/2026-12-01-production-defect-board_SPEC.md`` §4-5 · §8-1 ①) — 자기 주문만.

첫 화면 행에 있는 내 주문의 줄만 보이고 탭 숫자(오늘 알린 수)도 내 주문으로 센다. 첫 화면 밖 줄(내 묘비 · 끝난 주문)은 범위를
다시 판정하지 않고 아예 안 보인다(안전한 쪽). 준비물 · 새는지 보는 법은 ``test_freelancer_production_home.py`` 와 같다
(``tests/support/freelancer_production_home_seed.py``). 모든 이름 · 번호는 가짜 값이다.

⑤ 영업 폰 주문 목록 '불량' 표(§13): 내 카드 · 내 그날 줄에만 붙고 남의 주문은 화면에 0. 탭과 어긋나는 경우(§13-3-9)도 여기서 본다.
"""
from __future__ import annotations

import copy
import datetime

from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from foms.services.datetime_kst import get_today_kst
from foms.services.production import defect_board_read
from models import Order, ProductionDefect
from tests.security.test_freelancer_production_home import _WRITE_MARKERS, _get, world  # noqa: F401 — fixture
from tests.support.freelancer_production_home_seed import DEVICES, HOME, client_for, leaks, tomorrow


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


# ⑤ 영업 폰 주문 목록 '불량' 표(설계서 §13-3-5 · §13-3-8 · §13-3-9, 답 175 ~ 178)
_CARD = '<article class="queue-card foms-queue-card-v2" data-order-id="{}"'
_LIST_PATHS = ("/erp/dashboard?view=queue", "/erp/dashboard?mine=1&view=queue")


def _open_defects(orders) -> None:
    at = defect_board_read.kst_day_start_utc(get_today_kst()) + datetime.timedelta(minutes=30)
    for order in orders:
        db_session.add(ProductionDefect(order_id=order.id, reason="파손", reported_at=at, customer_name=order.customer,
                                        reported_by_name="가짜엣지", reported_by_label="엣지"))
    db_session.commit()


def _tag_on(monkeypatch) -> None:
    monkeypatch.setenv("FOMS_PRODUCTION_DEFECT_BOARD", "on")
    monkeypatch.setenv("FOMS_PRODUCTION_DEFECT_TAG", "on")


def _field(app, user) -> str:
    resp = client_for(app, user, "phone").get(f"/erp/dashboard/field-ops?date={tomorrow()}")
    assert resp.status_code == 200
    return resp.get_json()["data"]["html"]


def test_list_tag_is_own_only(world, app, monkeypatch):
    """처리 전 불량이 내 주문 · 남의 주문(모집단 안 대조군)에 다 있을 때: 프리랜서 가 = 내 카드 · 내 그날 줄에만 표, 남의 번호 · 이름 0.
    회사 영업 직원(대조군)은 같은 화면에서 남의 주문 카드에도 표를 본다(새 쿼리는 그린 번호만 묻는다 — 범위를 넓히지 않는다)."""
    _tag_on(monkeypatch)
    _open_defects([world.own, *world.foreign])
    for path in _LIST_PATHS:
        mine = _get(app, world.fl_a, path, "phone")
        assert _CARD.format(world.own.id) in mine and mine.count("foms-defect-tag") == 1, path
        assert leaks(mine, world.foreign) == [], path
    field = _field(app, world.fl_a)
    assert world.own.customer in field and field.count("foms-defect-tag") == 1 and leaks(field, world.foreign) == []
    staff = _get(app, world.staff, "/erp/dashboard?view=queue", "phone")
    shown = [o for o in [world.own, *world.foreign] if _CARD.format(o.id) in staff]
    assert world.b_order in shown and staff.count("foms-defect-tag") == len(shown) >= 2


def test_list_tag_can_point_to_a_line_missing_from_freelancer_defects_tab(world, app, monkeypatch):
    """설계서 §13-3-9 '어긋날 수 있는 곳'을 실제로 확인 — 사장님 답 전까지 지금 동작을 적어 둔다(고치면 이 시험을 바꾼다).

    켜진 프리랜서의 '불량' 탭은 생산 첫 화면 행에 있는 내 주문의 줄만 보인다(§4-5). 내 주문이 생산 첫 화면을 떠나면(여기서는 CS 단계)
    폰 주문 목록 카드에는 표가 붙는데 '불량' 탭에는 그 줄이 없다. 회사 영업 직원(대조군)은 탭에서 그 줄을 본다.
    """
    _tag_on(monkeypatch)
    _open_defects([world.own])
    order = db_session.get(Order, world.own.id)
    sd = copy.deepcopy(order.structured_data)
    sd["workflow"] = {"stage": "CS"}
    order.structured_data, order.status, order.erp_stage_code = sd, "CS", "CS"
    flag_modified(order, "structured_data")
    db_session.commit()
    card = _get(app, world.fl_a, "/erp/dashboard?view=queue", "phone")
    assert _CARD.format(world.own.id) in card and card.count("foms-defect-tag") == 1  # 카드에는 표
    tab = _get(app, world.fl_a, f"{HOME}?tab=defects", "phone")
    assert "data-foms-defect=" not in tab and world.own.customer not in tab  # 탭에는 줄 없음(어긋남)
    staff_tab = _get(app, world.staff, f"{HOME}?tab=defects", "phone")
    assert staff_tab.count("data-foms-defect=") == 1 and world.own.customer in staff_tab
