"""생산 자재 통계(``/erp/production/materials/stats``) — 갈래 규칙 · 셈 · 거르기 · 권한 · API 모양 · 쿼리 수(SQLite 레인).

설계서 ``docs/specs/2026-12-17-production-materials_SPEC.md`` §7. 이름은 모두 지어낸 값이다(김재단 · 박반장 · 고객 정하늘 · 한바다).
기간은 다른 시험과 안 섞이게 2031년 3월(앞 기간 2월)을 쓴다.

되돌리면 실패: 띄어쓰기가 갈래를 가름 · 무몰딩이 몰딩으로 감 · 1m 당이 같은 품목을 두 번 셈 · 1.3배 문턱이나 5장 문턱이 빠짐 ·
못 이은 장이 갈래에 섞이거나 많이 쓴 주문으로 셈 · 시험 주문 · 휴지통 주문이 숫자에 들어감 · 공장 고르기가 안 먹음 ·
앞 기간 비교가 틀림 · KST 날 경계가 UTC 로 잘림 · 쓰기 길이 열림 · 스위치 꺼짐에 열림 · 쿼리가 주문 수만큼 늚.
대조군: 평균 이하 장은 표시 안 됨 · 앞 기간 0 이면 비교 없음 · 생산을 안 마친 주문은 입력률에 안 들어감.
"""
from __future__ import annotations

import datetime
from itertools import count

import pytest

from db import db_session
from foms.areas.production_materials.service import materials_stats as new_stats
from foms.services.production import materials_stats as old_stats
from models import Order, OrderEvent, ProductionMaterial, ProductionMaterialNone, ProductionMaterialUse
from tests.domains.test_production_materials import (  # noqa: F401 — fixture 는 이름으로 불려 온다
    MaterialRefusal,
    _login,
    _person,
    _switch_off_by_default,
    switch_on,
)
from tests.support.production_materials_paths import PATHS
from tests.support.query_count import count_queries

API = "/api/production/materials/stats"
PAGE = "/erp/production/materials/stats"
MAR = (datetime.date(2031, 3, 1), datetime.date(2031, 3, 31))
IN_MAR = datetime.datetime(2031, 3, 10, 3, 0)   # UTC naive
IN_FEB = datetime.datetime(2031, 2, 10, 3, 0)
_seq = count(1)
_picked, _families = PATHS.get("materials_stats"), PATHS.get("product_family")
parse_query, period_kind, prev_period = _picked.parse_query, _picked.period_kind, _picked.prev_period
stats, width_mm = _picked.stats, _picked.width_mm
FAMILY_UNKNOWN, family_of = _families.FAMILY_UNKNOWN, _families.family_of


@pytest.fixture(autouse=True)
def _tables(client):
    """client 고정물이 시험 DB 표를 만든다 — 서비스만 부르는 시험도 이것을 거친다."""
    return client


def _mat(name: str, *, pinned: bool = True, category: str = "BOARD", unit: str = "장", order: int = 1) -> int:
    row = ProductionMaterial(name=name, category=category, unit=unit, models=[], pinned=pinned, active=True, sort_order=order)
    db_session.add(row)
    db_session.commit()
    return row.id


def _order(items: list[dict], sheets: list[list[int]], *, customer: str = "정하늘", deleted: bool = False) -> int:
    files = [{"key": f"orders/st{next(_seq)}/drawing/{i}.png", "filename": f"{i}.png", "sheet_id": f"s-{i}",
              **({"item_uids": [f"idx:{j}" for j in linked]} if linked else {})} for i, linked in enumerate(sheets, start=1)]
    sd = {"workflow": {"stage": "PRODUCTION"}, "items": items, "drawing_current_files": files}
    order = Order(received_date="2031-03-01", customer_name=customer, phone="010-0000-0000", address="가짜시", product="붙박이장",
                  status="DELETED" if deleted else "PRODUCTION", is_erp_order=True, erp_stage_code="PRODUCTION", structured_data=sd)
    db_session.add(order)
    db_session.commit()
    return order.id


def _ident(order_id: int, no: int = 1) -> str:
    from foms.services.orders.drawing_fix import fix_ident
    return fix_ident(db_session.get(Order, order_id).structured_data["drawing_current_files"][no - 1])


def _use(order_id: int, mid: int | None, qty: float, *, no: int = 1, name: str = "18T MDF", unit: str = "장", category: str = "BOARD",
         factory: int = 1, at: datetime.datetime = IN_MAR, model: str | None = None, by: str = "김재단") -> None:
    db_session.add(ProductionMaterialUse(
        order_id=order_id, drawing_ident=_ident(order_id, no), drawing_key="k", material_id=mid, material_name=name, category=category,
        unit=unit, model_no=model, qty=qty, factory=factory, created_by_name=by, created_at=at, updated_by_name=by, updated_at=at))
    db_session.commit()


def _done(order_id: int, at: datetime.datetime = IN_MAR) -> None:
    db_session.add(OrderEvent(order_id=order_id, event_type="PRODUCTION_COMPLETED", payload={}, created_at=at))
    db_session.commit()


def _stats(factory: int = 0) -> dict:
    """3월 통계 — 부를 때마다 옛 함수와 새 함수의 답이 같은지도 본다."""
    db_session.expire_all()
    data = old_stats.stats(db_session, *MAR, factory)
    assert new_stats.stats(db_session, *MAR, factory) == data
    return data


def _family(data: dict, name: str) -> dict:
    return next(f for f in data["families"] if f["name"] == name)


# --------------------------------------------------------------------------- 갈래 · 가로 · 기간

@pytest.mark.parametrize(("name", "family"), [
    ("몰딩 여닫이", "몰딩 여닫이"), ("몰딩여닫이", "몰딩 여닫이"), ("무몰딩 여닫이", "무몰딩 여닫이"), ("무 몰딩여닫이 붙박이장", "무몰딩 여닫이"),
    ("슬라이딩 붙박이장", "슬라이딩"), ("여닫이장", "여닫이 · 스윙"), ("스윙 도어", "여닫이 · 스윙"), ("붙박이장", "붙박이장"),
    ("주방 상부장", "부엌가구"), ("아일랜드", "부엌가구"), ("현관장", "신발장"), ("냉장고장", "냉장고장"), ("수납장", "수납장"),
    ("파우더장", "화장대 · 파우더장"), ("월플렉스", "월플렉스"), ("공틀 도어", "도어 교체"), ("책상", "그 밖"), ("", FAMILY_UNKNOWN),
])
def test_family_rules_ignore_spaces_and_keep_order(name, family):
    assert family_of(name) == family


def test_width_reads_first_number_and_drops_bad_values():
    assert width_mm("1,200") == 1200 and width_mm("1200mm") == 1200 and width_mm(900) == 900
    assert width_mm(0) is None and width_mm("") is None and width_mm(None) is None and width_mm(True) is None


def test_previous_period_matches_month_week_or_same_length():
    assert period_kind(*MAR) == "month" and prev_period(*MAR) == (datetime.date(2031, 2, 1), datetime.date(2031, 2, 28))
    week = (datetime.date(2031, 3, 3), datetime.date(2031, 3, 9))  # 월 ~ 일
    assert period_kind(*week) == "week" and prev_period(*week) == (datetime.date(2031, 2, 24), datetime.date(2031, 3, 2))
    span = (datetime.date(2031, 3, 5), datetime.date(2031, 3, 7))
    assert period_kind(*span) == "range" and prev_period(*span) == (datetime.date(2031, 3, 2), datetime.date(2031, 3, 4))


@pytest.mark.parametrize("args", [
    {"from": "2031-03-01"}, {"from": "2031-03-05", "to": "2031-03-01"}, {"from": "x", "to": "2031-03-01"},
    {"from": "2030-01-01", "to": "2031-03-01"}, {"from": "2031-03-01", "to": "2031-03-02", "factory": "3"},
])
def test_bad_query_is_refused(args):
    with pytest.raises(MaterialRefusal):
        parse_query(args)


def test_empty_query_is_this_month_all_factories():
    assert parse_query({}, today=datetime.date(2031, 3, 17)) == (*MAR, 0)


# --------------------------------------------------------------------------- 셈

def _molding_orders(totals: list[float], mid: int) -> list[int]:
    ids = []
    for qty in totals:
        oid = _order([{"product_name": "몰딩 여닫이", "spec_width": "1,000"}], [[0]])
        _use(oid, mid, qty)
        ids.append(oid)
    return ids


def test_per_sheet_per_meter_and_over_threshold():
    mdf = _mat("18T MDF")
    ids = _molding_orders([4, 4, 4, 4, 4, 10], mdf)
    data = _stats()
    fam = _family(data, "몰딩 여닫이")
    assert fam["sheets"] == 6 and fam["per_sheet"][str(mdf)] == 5.0 and fam["per_meter"] == 5.0  # 30장 / 6m
    assert fam["over"] == 1 and data["over_count"] == 1
    row = data["over"][0]
    assert row["order_id"] == ids[-1] and row["total"] == 10 and row["avg"] == 5.0 and row["diff_pct"] == 100
    assert row["drawing_no"] == 1 and row["by"] == "김재단" and row["url"] == f"/erp/orders/{ids[-1]}"
    assert all(o["order_id"] != i for o in data["over"] for i in ids[:-1])  # 대조군: 평균 이하 장은 없음


def test_family_with_fewer_than_five_sheets_is_not_counted():
    mdf = _mat("18T MDF")
    _molding_orders([1, 1, 1, 9], mdf)
    data = _stats()
    assert _family(data, "몰딩 여닫이")["over"] is None and data["over"] == []


def test_unlinked_sheet_goes_to_unknown_row_at_the_bottom_and_is_never_over():
    mdf = _mat("18T MDF")
    _molding_orders([2, 2, 2, 2, 2], mdf)
    two = [{"product_name": "신발장"}, {"product_name": "수납장"}]
    for qty in (1, 1, 1, 1, 30):
        _use(_order(two, [[]]), mdf, qty)
    only = _order([{"product_name": "현관장", "spec_width": 600}], [[]])  # 품목 하나뿐인 주문은 그 품목
    _use(only, mdf, 3)
    data = _stats()
    assert data["families"][-1]["name"] == FAMILY_UNKNOWN and data["families"][-1]["sheets"] == 5
    assert data["families"][-1]["over"] is None and all(o["family"] != FAMILY_UNKNOWN for o in data["over"])
    assert _family(data, "신발장")["per_meter"] == 5.0  # 3장 / 0.6m
    assert next(k for k in data["kpis"] if k["id"] == mdf)["total"] == 2 * 5 + 34 + 3  # 제품 모름도 합계에는 들어감


def test_same_item_on_two_sheets_counts_width_once_and_missing_width_skips_only_meter():
    mdf = _mat("18T MDF")
    oid = _order([{"product_name": "슬라이딩 붙박이장", "spec_width": 2000}], [[0], [0]])
    _use(oid, mdf, 3, no=1)
    _use(oid, mdf, 5, no=2)
    bare = _order([{"product_name": "슬라이딩", "spec_width": ""}], [[0]])
    _use(bare, mdf, 7)
    fam = _family(_stats(), "슬라이딩")
    assert fam["sheets"] == 3 and fam["per_meter"] == 4.0  # (3+5) / 2m — 가로 없는 장은 이 칸에서만 빠짐


def test_test_orders_and_trash_are_left_out():
    mdf = _mat("18T MDF")
    _use(_order([{"product_name": "신발장"}], [[0]], customer="CLAUDE-TEST-한바다"), mdf, 50)
    _use(_order([{"product_name": "신발장"}], [[0]], deleted=True), mdf, 50)
    real = _order([{"product_name": "신발장"}], [[0]])
    _use(real, mdf, 2)
    data = _stats()
    assert next(k for k in data["kpis"] if k["id"] == mdf)["total"] == 2 and _family(data, "신발장")["sheets"] == 1


def test_factory_filter_and_kst_day_edge():
    mdf = _mat("18T MDF")
    oid = _order([{"product_name": "신발장"}], [[0]])
    _use(oid, mdf, 2, factory=1)
    _use(oid, mdf, 5, factory=2, at=datetime.datetime(2031, 2, 28, 16, 0))  # KST 3/1 01:00 — 3월에 든다
    _use(oid, mdf, 9, factory=2, at=datetime.datetime(2031, 3, 31, 15, 0))  # KST 4/1 00:00 — 3월 밖
    total = {f: next(k for k in _stats(f)["kpis"] if k["id"] == mdf)["total"] for f in (0, 1, 2)}
    assert total == {0: 7, 1: 2, 2: 5}


def test_previous_period_change_and_no_compare_when_zero():
    mdf, pb = _mat("18T MDF", order=1), _mat("15T PB", order=2)
    oid = _order([{"product_name": "신발장"}], [[0]])
    _use(oid, mdf, 20, at=IN_FEB)
    _use(oid, mdf, 30)
    _use(oid, pb, 4, name="15T PB")
    kpis = {k["id"]: k for k in _stats()["kpis"]}
    assert kpis[mdf]["prev"] == 20 and kpis[mdf]["change_pct"] == 50
    assert kpis[pb]["prev"] == 0 and kpis[pb]["change_pct"] is None


def test_etc_kpi_and_model_rows():
    mdf = _mat("18T MDF")
    mirror = _mat("거울", pinned=False, category="ETC", unit="개")
    oid = _order([{"product_name": "신발장"}], [[0]])
    _use(oid, mdf, 3, model="LX ES-W01")
    _use(oid, mirror, 2, name="거울", unit="개", category="ETC")
    _use(oid, None, 12, name="엣지 테이프", unit="m", category="EDGE", model="화이트 0.5T")
    data = _stats()
    assert data["etc"] == {"total": 2.0, "unit": "개", "names": ["거울"]}
    rows = {m["model"]: m for m in data["models"]}
    assert rows["엣지 테이프 · 화이트 0.5T"]["pill_kind"] == "add" and rows["엣지 테이프 · 화이트 0.5T"]["show_unit"] is True
    assert rows["LX ES-W01"]["pill"] == "18T MDF" and rows["LX ES-W01"]["pill_class"] == "k-mdf18" and not rows["LX ES-W01"]["show_unit"]
    assert rows["거울"]["pill_kind"] == "etc" and data["models"][0]["qty"] == 12


def test_pinned_etc_material_folds_into_the_etc_box():
    _mat("18T MDF", order=1)
    etc = _mat("기타", category="ETC", order=2)  # 첫 자료의 "기타"는 ETC 이면서 늘 보이기다
    _use(_order([{"product_name": "신발장"}], [[0]]), etc, 2, name="기타", category="ETC", model="거울 5T")
    data = _stats()
    assert [k["name"] for k in data["kpis"]] == ["18T MDF"] and data["etc"]["total"] == 2.0
    assert _family(data, "신발장")["etc"] == 2.0
    assert data["models"][0]["pill_kind"] == "etc" and data["models"][0]["model"] == "거울 5T"


def test_coverage_counts_finished_orders_only():
    mdf = _mat("18T MDF")
    done = _order([{"product_name": "신발장"}], [[0], [0], [0]])
    _use(done, mdf, 2, no=1)
    db_session.add(ProductionMaterialNone(order_id=done, drawing_ident=_ident(done, 2), drawing_key="k", factory=1))
    db_session.commit()
    _done(done)
    _done(_order([{"product_name": "신발장"}], [[0]]), at=IN_FEB)  # 대조군: 2월에 마친 주문
    _use(_order([{"product_name": "신발장"}], [[0]]), mdf, 1)        # 대조군: 아직 안 마친 주문
    assert _stats()["coverage"] == {"done": 2, "total": 3, "pct": 67}
    assert _stats(2)["coverage"] == {"done": 0, "total": 0, "pct": None}


def test_query_count_does_not_grow_with_orders():
    mdf = _mat("18T MDF")
    for _ in range(3):
        oid = _order([{"product_name": "신발장"}], [[0]])
        _use(oid, mdf, 1)
        _done(oid)
    _r, few = count_queries(lambda: stats(db_session, *MAR, 0))
    for _ in range(6):
        oid = _order([{"product_name": "수납장"}], [[0], [0]])
        _use(oid, mdf, 1)
        _done(oid)
    _r, many = count_queries(lambda: stats(db_session, *MAR, 0))
    assert few == many and many <= 4


# --------------------------------------------------------------------------- API · 화면 · 권한

def test_api_shape_and_read_only(client, switch_on):
    mdf = _mat("18T MDF")
    _use(_order([{"product_name": "신발장"}], [[0]]), mdf, 2)
    _login(client, _person("한검수", team="CS"))  # 본사도 본다
    resp = client.get(f"{API}?from=2031-03-01&to=2031-03-31&factory=0")
    body = resp.get_json()
    assert resp.status_code == 200 and body["success"] is True and body["error"] is None
    assert resp.headers["Cache-Control"] == "private, no-store"
    assert {"period", "prev", "factory", "coverage", "pinned", "kpis", "etc", "over_count", "families", "over", "models"} <= set(body["data"])
    assert body["data"]["period"]["kind"] == "month" and body["data"]["prev"] == {"from": "2031-02-01", "to": "2031-02-28"}
    bad = client.get(f"{API}?from=2031-03-05&to=2031-03-01")
    assert bad.status_code == 400 and bad.get_json()["success"] is False
    assert client.post(API, json={}).status_code == 405


def test_switch_off_is_404_and_partner_is_blocked(client, switch_on, monkeypatch):
    _login(client, _person("협력", partner=True))
    assert client.get(API).status_code == 403
    assert client.get(PAGE).status_code in (302, 403)
    monkeypatch.delenv("FOMS_PRODUCTION_MATERIALS", raising=False)
    _login(client, _person("관리자", role="ADMIN", team="CS"))
    assert client.get(API).status_code == 404 and client.get(PAGE).status_code == 404


def test_page_renders_without_inline_style_and_home_links(client, switch_on):
    _login(client, _person("김재단"))
    resp = client.get(PAGE)
    body = resp.get_data(as_text=True)
    assert resp.status_code == 200 and "data-fms-page" in body and "data-fms-presets=" in body
    assert "style=" not in body.split('data-fms-page', 1)[1].split("</section>", 1)[0]
    assert PATHS.get("stats_script") in body and PATHS.get("stats_style") in body
    assert 'href="/erp/production/materials/stats"' in client.get("/erp/production/materials").get_data(as_text=True)
