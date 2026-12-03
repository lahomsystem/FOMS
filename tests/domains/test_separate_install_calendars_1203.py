"""별도 시공 ⑤ — 출고 화면 밖에서 같은 숫자를 쓰는 곳(설계서 docs/specs/2026-12-03-separate-install-count_SPEC.md §7 13 · 14 ·
15 · 17 · 20번 줄, §10 ⑤, §12-14 · 12-15 답).

사장님 답(글자 그대로): §12-14 "달력 둘만 빼기" — 프리랜서 달력 · 협력사 달력은 별도를 빼고, 모바일 홈 · 시공 탭은 지금처럼
다 센다. §12-15 "별도 줄은 기준에서 빼기".

견본 = 출고 화면 시험(``test_shipment_separate_install_counts._seed``) 그대로 + 확정 대기 협력사 희망일 둘(내일):
우리 이름(가짜우리B, 2.0자) 하나 · 외주 이름(가짜행거외주) 하나. 그래서 내일:

- 출고 화면: 출고 5 · AS 1 · 별도 4, 남은 자수 40 − (9 + 7 + 5 + 9 + 2) = 8, 남은 인원 0.
- 프리랜서 달력 '회사 전체': 시공 5건 · 남은 시공자 0명 · 남은 자수 8 — 출고 화면과 같다.
- 협력사 달력: 5건. 협력사 희망일 판 '남은 8' — 출고 화면 띠와 같은 값.
- 대조군: 모바일 홈 달력 · 시공일 고르기 달력은 시공 9건(별도 포함), 시공 탭 날짜 단추 수도 별도를 그대로 센다.
- AS 일정 추천 기준: 우리 줄 · 같이 든 주문은 그대로, 별도 셋(지방 상차 · 협력사 · 외주)은 빠진다.
모든 이름 · 주소 · 전화는 가짜 값이다.
"""
from __future__ import annotations

import re
from types import SimpleNamespace

import pytest
from sqlalchemy import event

import foms.api.shipment.recommendations as shipment_rec_api
import foms.web.orders.dashboard as orders_dashboard_web
from db import db_session, engine
from foms.services.common import dashboard_cache as dc
from foms.services.construction.tablet_first import count_houses_by_date, scope_conditions
from foms.services.datetime_kst import get_today_kst
from foms.services.erp_shipment_settings import ERP_SHIPMENT_SETTINGS_KEY
from foms.services.orders import dashboard_control_tower as tower
from foms.services.orders.calendar_company_load import company_separate_fingerprint
from foms.services.partners.construction_calendar import partner_construction_calendar
from foms.services.shipment.separate_day_counts import construction_counts_ours
from foms.services.shipment.separate_install import separate_map
from models import Order, OrderScheduleDate, PartnerOrg, SystemSetting
from tests.domains.test_shipment_separate_install_counts import (
    SETTINGS,
    _cache_on,
    _cut,
    _d,
    _item,
    _login,
    _numbers,
    _order,
    _remaining,
    _seed,
    _settings,
)
from tests.security.test_freelancer_lists import _client as _fl_client
from tests.security.test_freelancer_lists import _designate, _named_user

URL = "/erp/shipment"


@pytest.fixture(autouse=True)
def _reset_cache(monkeypatch):
    monkeypatch.delenv("REDIS_URL", raising=False)
    dc.reset_dashboard_cache_runtime_for_tests()
    yield
    dc.reset_dashboard_cache_runtime_for_tests()


def _pending(customer: str, workers: list[str], width: str, org_id: int) -> int:
    """확정 대기 협력사 주문 — 우리 시공일 없이 희망일(내일)만."""
    sd = {
        "parties": {"manager": {"name": "가짜영업"}, "customer": {"name": customer}, "orderer": {"name": "가짜협력사"}},
        "workflow": {"stage": "DRAWING"},
        "items": [_item(width)],
        "site": {"address_full": "가짜시 가짜구 희망로 1"},
        "shipment": {"construction_workers": workers},
        "partner_intake": {"requested_construction": {"date": _d(1), "time": "오후"}},
    }
    order = Order(received_date=_d(), customer_name=customer, phone="010-0000-0000", address="가짜시 가짜구 희망로 1",
                  product="가짜장", status="DRAWING", manager_name="가짜영업", is_erp_order=True, structured_data=sd,
                  erp_stage_code="DRAWING", partner_org_id=org_id)
    db_session.add(order)
    db_session.commit()
    return order.id


def _world() -> dict[str, int]:
    """출고 화면 견본 + 희망일 둘(우리 · 외주) + 협력사 하나."""
    ids = _seed()
    org = PartnerOrg(name="가짜협력회사")
    db_session.add(org)
    db_session.commit()
    ids["org"] = org.id
    ids["pending_our"] = _pending("가짜희망우리", ["가짜우리B"], "600", org.id)
    ids["pending_sep"] = _pending("가짜희망외주", ["가짜행거외주"], "1500", org.id)
    return ids


def _empty_separate_box() -> None:
    setting = db_session.query(SystemSetting).filter_by(setting_key=ERP_SHIPMENT_SETTINGS_KEY).one()
    setting.setting_value = {**SETTINGS, "separate_installers": []}
    db_session.commit()


def _freelancer():
    user = _named_user("STAFF", "SALES", "가짜프리영업")
    _designate(user, "가짜프리맞춤")
    return user


def _cell(cal: dict, iso: str) -> dict:
    return next(c for week in cal["weeks"] for c in week if c["iso"] == iso)


def _freelancer_cell(app, user) -> dict:
    with app.test_request_context("/"):
        cal = tower.build_month_calendar(db_session, user, _d(1)[:7], today=get_today_kst())
    return _cell(cal, _d(1))


# ── 프리랜서 달력 · 협력사 달력 — 별도를 뺀다 ─────────────────────────────────────────

def test_freelancer_company_numbers_match_shipment_screen(app, client, monkeypatch) -> None:
    """프리랜서 달력 '회사 전체 시공 건수 · 남은 시공자 · 남은 자수' = 출고 화면 '출고' · 띠 숫자(같은 판정)."""
    _world()
    _login(client, monkeypatch)
    html = client.get(f"{URL}?date={_d(1)}").get_data(as_text=True)
    assert _numbers(html, _d(1))["pc"] == (5, 1, 4)
    assert _remaining(html, _d(1)) == "8.0"
    assert "인원 0<" in _cut(html, f'<span class="remaining-panel-date">{_d(1)}</span>', "</tr>")

    cell = _freelancer_cell(app, _freelancer())
    assert (cell["all_construction"], cell["workers_left"], cell["units_left"]) == (5, 0, 8)
    # 칸의 '내 것' 숫자는 모바일 홈 셈 그대로(이 프리랜서 주문은 없다)
    assert cell["construction"] == 0


def test_freelancer_calendar_control_empty_box_keeps_only_regional_loading(app) -> None:
    """대조군: 별도 상자를 비우면 협력사 · 외주 이름이 우리 셈으로 돌아온다 — 지방 상차(저절로)만 빠진다(9 − 1 = 8)."""
    _world()
    _empty_separate_box()
    cell = _freelancer_cell(app, _freelancer())
    assert cell["all_construction"] == 8
    # 협력사 10 + 외주 8 + 희망 외주 5 + 같이 든 주문의 외주 표시 품목 7 이 돌아와 자수가 넘친다(0 아래로 안 감)
    assert cell["units_left"] == 0


def test_freelancer_calendar_route_shows_count_without_separate(app, client, monkeypatch) -> None:
    """화면 길(/erp/dashboard/field-calendar)도 같은 숫자 — 칸 읽기 글에 '전체 시공 5건, 남은 시공자 0명, 남은 자수 8'."""
    _world()
    user = _freelancer()
    body = _fl_client(app, user).get(f"/erp/dashboard/field-calendar?month={_d(1)[:7]}&tower_mine=0").get_json()
    assert body["success"] is True
    aria = re.search(rf'data-iso="{_d(1)}" aria-label="([^"]*)"', body["data"]["html"]).group(1)
    assert "전체 시공 5건, 남은 시공자 0명, 남은 자수 8" in aria


def test_partner_calendar_count_drops_separate(app) -> None:
    ids = _world()
    cal = partner_construction_calendar(db_session, ids["org"], _d(1)[:7], today=get_today_kst())
    assert _cell(cal, _d(1))["count"] == 5
    assert cal["days"][_d(1)]["count"] == 5  # 희망일 고르기 달력(같은 칸 숫자)
    _empty_separate_box()
    cal = partner_construction_calendar(db_session, ids["org"], _d(1)[:7], today=get_today_kst())
    assert _cell(cal, _d(1))["count"] == 8  # 대조군: 지방 상차만 빠짐


def test_partner_request_board_remaining_follows_shipment_screen(app, client, monkeypatch) -> None:
    """협력사 희망일 판 '남은 N' = 출고 화면 '날짜별 잔여' 띠와 같은 셈(설계서 §7 13번 줄 '저절로 따라감')."""
    _world()
    _login(client, monkeypatch)
    html = client.get(f"{URL}?date={_d(1)}").get_data(as_text=True)
    cell = _cut(html, f'data-prb-cell="{_d(1)}"', "prb-cell__body")
    assert 'data-remaining="8.0"' in cell and "남은 8<" in cell
    assert _remaining(html, _d(1)) == "8.0"


# ── 대조군 — 모바일 홈 · 시공 탭은 지금처럼 다 센다 ──────────────────────────────────

def test_mobile_home_and_construction_tab_still_count_separate(app) -> None:
    _world()
    admin = SimpleNamespace(id=None, role="ADMIN", team="CS", name="가짜관리", username="fake_admin", partner_org_id=None)
    with app.test_request_context("/"):
        cal = tower.build_month_calendar(db_session, admin, _d(1)[:7], today=get_today_kst())
        picker = tower.construction_day_counts(db_session, admin, _d(1)[:7], today=get_today_kst())
    assert _cell(cal, _d(1))["construction"] == 9  # 우리 4 + 별도 3 + 희망일 2
    assert _cell(cal, _d(1))["all_construction"] == 0 and cal["company"] is False  # 회사 전체 칸은 프리랜서만
    assert picker["days"][_d(1)] == 9
    conds = scope_conditions(user=None, mine_only=False, partner_org="", worker="")
    houses = count_houses_by_date(db_session, conds, [_d(1)])[_d(1)]
    _empty_separate_box()
    assert count_houses_by_date(db_session, conds, [_d(1)])[_d(1)] == houses == 8  # 우리 4 + 별도 3 + AS 1


# ── 셈 함수 — 판정 · 읽는 양 ──────────────────────────────────────────────────────

def _statements(fn):
    seen: list[str] = []

    def _on(_c, _cur, statement, *_a) -> None:
        seen.append(statement)

    event.listen(engine, "before_cursor_execute", _on)
    try:
        out = fn()
    finally:
        event.remove(engine, "before_cursor_execute", _on)
    return out, seen


def _everyone():
    return db_session.query(Order).filter(Order.dashboard_active_filter(days=60), Order.is_erp_order.is_(True))


def test_counts_read_no_order_data_when_box_is_empty(app) -> None:
    """별도 상자가 비면 추가 읽기 0 — 시공 수 1 문장(지방 상차는 같은 문장 안에서 뺌) + 희망일 1 문장, 주문 자료(JSON) 안 읽음."""
    _world()
    db_session.expire_all()
    out, seen = _statements(lambda: construction_counts_ours(_everyone(), [_d(1)], {}))
    assert out[_d(1)] == 8
    assert len(seen) == 2
    count_sql = seen[0].lower()
    assert "order_schedule_dates" in count_sql and "shipment" not in count_sql


def test_counts_with_box_read_only_named_orders(app) -> None:
    """상자가 있으면 시공자 칸만 읽어 추리고, 추린 주문 + 희망일 주문만 통째로 읽는다 — 2 문장 더, 주문 수가 늘어도 그대로."""
    _world()
    sep = separate_map(SETTINGS)
    db_session.expire_all()
    out, seen = _statements(lambda: construction_counts_ours(_everyone(), [_d(1)], sep))
    assert out[_d(1)] == 5 and len(seen) == 4
    for i in range(4):
        _order(f"가짜더지방{i}", workers=["가짜우리A"], regional=True, loading=_d(0))
        _order(f"가짜더외주{i}", workers=["가짜행거외주"])
        _order(f"가짜더우리{i}", workers=["가짜우리B"])
    db_session.expire_all()
    out, seen_more = _statements(lambda: construction_counts_ours(_everyone(), [_d(1)], sep))
    assert out[_d(1)] == 9 and len(seen_more) == len(seen)


def test_regional_loading_after_first_build_is_still_ours_on_every_day(app) -> None:
    """상차 예정일이 첫 시공일보다 뒤(잘못 적힘)면 생산 탭처럼 우리 시공 — 시공일 둘 다 센다(SQL 술어가 판정과 같은 뜻).

    같은 SQL 문이 일정 표를 잇고 있어도 '가장 이른 시공일'은 그 주문의 시공일 전부에서 고른다(그날 줄 하나가 아니다).
    """
    _settings()
    oid = _order("가짜늦은상차", workers=["가짜우리A"], regional=True, loading=_d(2),
                 items=[_item("1500"), {**_item("1500"), "construction_date": _d(2)}])
    if not db_session.query(OrderScheduleDate).filter_by(order_id=oid, kind="construction", date=_d(2)).count():
        db_session.add(OrderScheduleDate(order_id=oid, kind="construction", date=_d(2), source="beta_schedule"))
        db_session.commit()
    out = construction_counts_ours(_everyone(), [_d(1), _d(2)], {})
    assert (out.get(_d(1)), out.get(_d(2))) == (1, 1)
    order = db_session.get(Order, oid)
    order.shipping_scheduled_date = _d(0)  # 대조군: 상차일이 첫 시공일 앞이면 두 날 다 별도
    db_session.commit()
    out = construction_counts_ours(_everyone(), [_d(1), _d(2)], {})
    assert (out.get(_d(1), 0), out.get(_d(2), 0)) == (0, 0)


# ── 캐시 지문 ───────────────────────────────────────────────────────────────────

def test_freelancer_calendar_cache_key_follows_separate_box(app, monkeypatch) -> None:
    """별도 상자를 바꾸면(저장 길의 캐시 비우기를 거치지 않아도) 다음 요청에서 바로 새 숫자 — 캐시 지문에 상자가 든다.

    대조군: 지문에서 상자를 빼면 캐시의 옛 숫자가 남는다(캐시가 실제로 걸려 있다는 증거).
    """
    _world()
    user = _freelancer()
    fake = _cache_on(monkeypatch)
    path = f"/erp/dashboard/field-calendar?month={_d(1)[:7]}&tower_mine=0"

    def _html() -> str:
        return _fl_client(app, user).get(path).get_json()["data"]["html"]

    assert "전체 시공 5건" in _html() and any(":mobile_month_calendar:" in k for k in fake.store)
    _empty_separate_box()
    assert "전체 시공 8건" in _html()
    monkeypatch.setattr(orders_dashboard_web, "company_separate_fingerprint", lambda _u: "")
    _html()  # 지문 없는 열쇠로 한 번 채운다(상자 빈 상태 = 8)
    setting = db_session.query(SystemSetting).filter_by(setting_key=ERP_SHIPMENT_SETTINGS_KEY).one()
    setting.setting_value = dict(SETTINGS)
    db_session.commit()
    assert "전체 시공 8건" in _html()


def test_non_freelancer_fingerprint_reads_no_settings(app) -> None:
    _settings()
    staff = SimpleNamespace(id=None, role="STAFF", team="CS", name="가짜직원", username="fake_staff", partner_org_id=None)
    out, seen = _statements(lambda: company_separate_fingerprint(staff))
    assert out == "" and seen == []


# ── AS 일정 추천 — 별도 줄은 기준에서 뺀다 ──────────────────────────────────────────

def test_as_recommendation_targets_skip_separate_lines(app) -> None:
    ids = _world()
    wanted = [ids[k] for k in ("our_a", "our_b", "unknown", "mixed", "load", "partner", "outsource")]
    with app.test_request_context("/"):
        targets = shipment_rec_api._build_targets_for_order_ids(db_session, wanted)
    assert [t["order_id"] for t in targets] == [ids[k] for k in ("our_a", "our_b", "unknown", "mixed")]
    mixed = next(t for t in targets if t["order_id"] == ids["mixed"])
    assert mixed["workers"] == ["가짜우리A", "가짜행거외주"] and mixed["target_date"] == _d(1)  # 우리 줄은 지금 그대로
    _empty_separate_box()  # 대조군: 상자가 비면 협력사 · 외주 줄은 기준으로 돌아온다(지방 상차는 저절로 별도)
    with app.test_request_context("/"):
        again = shipment_rec_api._build_targets_for_order_ids(db_session, wanted)
    assert {t["order_id"] for t in again} == set(wanted) - {ids["load"]}


def test_as_recommendation_target_judgement_reads_no_extra_columns(app) -> None:
    """판정 칸(지방 · 상차 예정일 · 단계)을 같이 읽는다 — 기준 주문이 늘어도 쿼리 수 그대로(N+1 없음)."""
    ids = _world()
    few = [ids["our_a"], ids["load"]]
    db_session.expire_all()
    with app.test_request_context("/"):
        _, small = _statements(lambda: shipment_rec_api._build_targets_for_order_ids(db_session, few))
    many = few + [ids[k] for k in ("our_b", "unknown", "mixed", "partner", "outsource")]
    db_session.expire_all()
    with app.test_request_context("/"):
        _, large = _statements(lambda: shipment_rec_api._build_targets_for_order_ids(db_session, many))
    assert len(large) == len(small)
