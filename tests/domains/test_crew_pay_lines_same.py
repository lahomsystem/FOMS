"""시공비 줄 · 하루 셈이 옛 코드와 새 코드에서 같은지 본다."""
from __future__ import annotations

import dataclasses
import importlib

import pytest

from foms.services.installer_pay.days import DayOverride, Extra, KIND_FILL, KIND_FREIGHT
from foms.services.installer_pay.item_picks import CategoryPick, WorkerPick
from foms.services.installer_pay.line_types import (
    AsCase, AsConfirm, Dismissal, LineOverride, RemakeVisit,
)
from foms.services.installer_pay.manual_lines import ManualLine
from tests.domains._installer_pay_support import AS_DAY, D, M, ROSTER, it, od
from tests.domains._crew_pay_money_support import (
    NEW,
    answer,
    config,
    new,
    old,
)

NEW_TYPES = "foms.areas.crew_pay.schemas.line_types"


_NEW_HOMES = {"DayOverride": NEW + "days", "Extra": NEW + "days", "WorkerPick": NEW + "item_picks",
              "CategoryPick": NEW + "item_picks", "ManualLine": NEW + "manual_lines", "Roster": NEW_TYPES}


def to_new(value):
    """옛 모듈의 준비물을 새 모듈의 같은 이름 클래스로 다시 만든다."""
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        name = type(value).__name__
        cls = getattr(importlib.import_module(_NEW_HOMES.get(name, NEW_TYPES)), name)
        return cls(**{f.name: to_new(getattr(value, f.name)) for f in dataclasses.fields(value)})
    if isinstance(value, tuple):
        return tuple(to_new(v) for v in value)
    if isinstance(value, list):
        return [to_new(v) for v in value]
    if isinstance(value, dict):
        return {k: to_new(v) for k, v in value.items()}
    return value


def money(service, orders, *, cfg=None, month=M, roster=ROSTER, overrides=(), dismissals=(), as_confirms=(),
          worker_picks=None, category_picks=None, distances=None, manual_km=None, addresses=None, day_overrides=(),
          extras=(), min_units=None, manual=(), adjustments=None, workers=None):
    cfg = config() if cfg is None else cfg
    lines = service("lines").build_lines(
        month, orders, roster=roster, config=cfg, overrides=overrides, dismissals=dismissals, as_confirms=as_confirms,
        worker_picks=worker_picks, category_picks=category_picks)
    for line in manual:
        lines.manual_lines.append(line)
        lines.visits.setdefault((line.worker_key, line.day), {})
    if distances is None:
        distances = {o.order_id: 10_000 for o in orders}
    days, checks = service("days").compute_days(
        lines, config=cfg, distances_m=distances, manual_km=manual_km, addresses=addresses,
        day_overrides=day_overrides, extras=extras, min_units=min_units)
    people = service("days").person_totals(lines, days, workers=cfg.get("workers", ()) if workers is None else workers,
                                           adjustments=adjustments)
    return {"줄": lines, "하루": days, "하루 확인": checks, "사람": people}


def same_money(orders, **kw):
    want = answer(money, old, orders, **kw)
    got = answer(money, new, to_new(orders), **to_new(kw))
    assert got == want
    return want


def _ov(ref, worker="김일", order_id=1, day=D, **kw):
    return LineOverride(day=day, worker=worker, order_id=order_id, item_ref=ref, **kw)


def _dis(ref, reason, name="붙박이장", units=6, order_id=1, day=D):
    return Dismissal(day=day, order_id=order_id, item_ref=ref, reason=reason, item_name=name, item_units=units)


def _pick(workers=("이이",), ref="a", **kw):
    return WorkerPick(day=kw.pop("day", D), order_id=1, item_ref=ref, workers=tuple(workers), **kw)


OTHER = "2026-11-30"
D2, D3 = "2026-12-04", "2026-12-05"
BARE = {"extras": []}

#: (이름, 답에 꼭 있어야 할 글, 주문들, 나머지 준비물)
LINE_CASES = [
    ("취소한 주문은 없는 셈", "'product_lines': []", [od(1, it("a", 6), status="CANCELLED")], {}),
    ("품목이 없는데 이 달에 시공일", "품목 없음", [od(1, order_dates=(D, D2))], {}),
    ("품목도 이 달 날도 없음", "'checks': []", [od(1, order_dates=(OTHER,))], {}),
    ("한 품목만 날이 없음", "시공일 없음", [od(1, it("a", 6), it("b", 6, dates=()))], {}),
    ("날 없는 품목을 확인해 둠", "'checks': []",
     [od(1, it("a", 6), it("b", 6, dates=()))], {"dismissals": [_dis("b", "시공일 없음")]}),
    ("모두 날이 없음", "'product_lines': []", [od(1, it("a", 6, dates=()))], {}),
    ("다른 달 시공", "'product_lines': []", [od(1, it("a", 6, dates=(OTHER,)))], {}),
    ("여러 날 — 앞날은 다녀온 날로만", D2, [od(1, it("a", 6, dates=(D, D2)))], {}),
    ("여러 날 — 끝 날이 다음 달", "'product_lines': []", [od(1, it("a", 6, dates=(D, "2027-01-02")))], {}),
    ("시공자를 정해 둠", "'workers_picked': True", [od(1, it("a", 6))], {"worker_picks": [_pick(entry_id=5)]}),
    ("시공자를 정해 둠 — 바뀐 주문도 고른 이름대로", "'workers_picked': True",
     [od(1, it("a", 6), workers_changed=True, status="AS_RECEIVED")], {"worker_picks": [_pick(("최에이",))]}),
    ("시공자를 지움", "ClearedItem", [od(1, it("a", 6))], {"worker_picks": [_pick((), cleared=True, entry_id=5)]}),
    ("못 쓰는 시공자 정하기", "'entry_id': 5", [od(1, it("a", 6, workers=()))],
     {"worker_picks": [_pick(entry_id=5, item_name="다른 장")]}),
    ("시공자 없음", "시공자 없음", [od(1, it("a", 6, workers=()))], {}),
    ("비용 품목은 시공자가 없어도 됨", "'checks': []", [od(1, it("a", 0, name="운임", workers=()))], {}),
    ("비용 품목이라도 자수가 있으면 물음", "시공자 없음", [od(1, it("a", 6, name="철거", workers=()))], {}),
    ("시공자 없음을 확인해 둠", "'checks': []", [od(1, it("a", 6, workers=()))],
     {"dismissals": [_dis("a", "시공자 없음")]}),
    ("확인해 둔 뒤 자수가 바뀜", "시공자 없음", [od(1, it("a", 7, workers=()))],
     {"dismissals": [_dis("a", "시공자 없음")]}),
    ("시공자 칸이 비워진 주문", "시공자 바뀜", [od(1, it("a", 6, workers=()), workers_changed=True)], {}),
    ("시공자가 바뀐 주문", "시공자 바뀜", [od(1, it("a", 6), workers_changed=True)], {}),
    ("모두 외주", "'product_lines': []", [od(1, it("a", 6, workers=("외주팀",)))], {}),
    ("외주와 함께", "'with_outsource': True", [od(1, it("a", 7, workers=("김일", "협력사", "이이")))], {}),
    ("세 분이 나눔 — 나누어떨어지지 않음", "Fraction:7/3", [od(1, it("a", 7, workers=("김일", "이이", "박삼")))], {}),
    ("이름을 못 나눔", "이름을 나누지 못함", [od(1, it("a", 6, workers=("김일이이모름",)))], {}),
    ("품목 번호로 나눔", "'name_split': True",
     [od(1, it("a", 6, workers=("김일(1)이이(2)",)), it("b", 8, workers=("김일(1)이이(2)",)))], {}),
    ("모르는 이름", "설정에 없는 이름", [od(1, it("a", 6, workers=("모르미",)))], {}),
    ("AS 기사님 이름이 본 시공에", "AS 기사님 이름이 본 시공에 적힘",
     [od(1, it("a", 6, workers=("최에이",)), status="AS_RECEIVED")], {}),
    ("AS 기사님이 품목 칸에 적힘", "최에이",
     [od(1, it("a", 6, workers=("최에이",), workers_from_order=False), status="AS_RECEIVED")], {}),
    ("옛 이름으로 적힘", "'worker': '김일'", [od(1, it("a", 6, workers=("김하나",)))], {}),
    ("자수 0", "자수 0", [od(1, it("a", 0, workers=("김일", "이이")))], {}),
    ("자수 0 을 확인해 둠", "'checks': []", [od(1, it("a", 0))], {"dismissals": [_dis("a", "자수 0", units=0)]}),
    ("자수 0 — 모두 자수를 넣음", "'units_overridden': True", [od(1, it("a", 0))],
     {"overrides": [_ov("a", units=3, unit_price=8_000)]}),
    ("자수 0 — 한 분만 자수를 넣음", "자수 0", [od(1, it("a", 0, workers=("김일", "이이")))],
     {"overrides": [_ov("a", units="2.5", unit_price=8_000)]}),
    ("자수 0 — 금액만 넣은 고침은 못 씀", "짝을 잃은 고침", [od(1, it("a", 0))], {"overrides": [_ov("a", amount=9_000)]}),
    ("자수 0 — 다른 품목의 고침", "짝을 잃은 고침", [od(1, it("a", 0))],
     {"overrides": [_ov("a", units=3, unit_price=8_000, item_name="다른 장")]}),
    ("자수를 읽을 수 없음", "오류", [od(1, it("a", "모름"))], {}),
    ("분류를 못 찾음", "분류를 못 찾음", [od(1, it("a", 6, name="의자"))], {}),
    ("분류를 정해 둠", "'category_picked': True", [od(1, it("a", 6, name="의자"))],
     {"category_picks": [CategoryPick(D, 1, "a", "하프장", entry_id=7)]}),
    ("못 쓰는 분류 정하기", "'category_pick_entry_id': 7", [od(1, it("a", 6, name="의자"))],
     {"category_picks": [CategoryPick(D, 1, "a", "하프장", item_units=9, entry_id=7)]}),
    ("시공비 아님", "시공비 아님", [od(1, it("a", 6, name="철거"), it("b", 6))], {}),
    ("단가 없음", "단가 없음", [od(1, it("a", 6, name="단가없음 장"))], {}),
    ("재시공 품목은 절반 — 사사오입", "'remake_half': True",
     [od(1, it("a", 7, uid="u1"), it("b", 3), remake_items=frozenset({"uid:u1"}))], {}),
    ("재시공 품목 — 자리로 찾음", "'remake_half': True", [od(1, it("a", 5), remake_items=frozenset({"ref:a"}))], {}),
    ("재시공 품목 · 크기별 값", "'remake_half': True",
     [od(1, it("a", 7, ("김일", "이이"), name="공틀도어", width_mm=1800), remake_items=frozenset({"ref:a"}))], {}),
    ("낮은 붙박이장은 하프장", "'category': '하프장'", [od(1, it("a", 6, height_mm=1500))], {}),
    ("높이가 넘으면 그대로", "'category': '붙박이장'", [od(1, it("a", 6, height_mm=1501))], {}),
    ("한 줄에 고침 둘", "짝을 잃은 고침", [od(1, it("a", 6))],
     {"overrides": [_ov("a", amount=1, entry_id=1), _ov("a", worker="김하나", amount=2, entry_id=2)]}),
    ("금액 고침", "'override_mode': 'AMOUNT'", [od(1, it("a", 6))], {"overrides": [_ov("a", amount=77_777, entry_id=3)]}),
    ("단가 고침", "'override_mode': 'RATE_UNITS'", [od(1, it("a", 7, workers=("김일", "이이", "박삼")))],
     {"overrides": [_ov("a", unit_price=7_777)]}),
    ("자수 고침 — 같은 몫", "'units_overridden': False", [od(1, it("a", 6))],
     {"overrides": [_ov("a", units=6, unit_price=7_777)]}),
    ("자수 고침 — 소수 둘째 자리까지 같은 몫", "'units_overridden': False",
     [od(1, it("a", 7, workers=("김일", "이이", "박삼")))], {"overrides": [_ov("a", units="2.33", unit_price=7_777)]}),
    ("자수 고침 — 다른 몫", "'units_overridden': True", [od(1, it("a", 6))],
     {"overrides": [_ov("a", units="4.5", unit_price=7_777)]}),
    ("단가 없는 품목에 금액 고침", "'overridden': True", [od(1, it("a", 6, name="단가없음 장"))],
     {"overrides": [_ov("a", amount=33_000)]}),
    ("고친 뒤 품목 이름이 바뀜", "짝을 잃은 고침", [od(1, it("a", 6))],
     {"overrides": [_ov("a", amount=1, item_name="다른 장", entry_id=4)]}),
    ("고친 뒤 자수가 바뀜", "짝을 잃은 고침", [od(1, it("a", 6))],
     {"overrides": [_ov("a", amount=1, item_units=9, entry_id=4)]}),
    ("빼는 금액 고침은 거절", "오류", [od(1, it("a", 6))], {"overrides": [_ov("a", amount=-1)]}),
    ("빼는 단가 고침은 거절", "오류", [od(1, it("a", 6))], {"overrides": [_ov("a", unit_price=-1)]}),
    ("줄이 사라진 고침", "짝을 잃은 고침", [od(1, it("a", 6))],
     {"overrides": [_ov("없는칸", amount=1, entry_id=4), _ov("a", day="2026-11-01", amount=1)]}),
    # 크기별 값
    ("공틀도어 — 기본", "가로 1500 · 기본", [od(1, it("a", 5, name="공틀도어", width_mm=1500))], {}),
    ("공틀도어 — 기본보다 좁음", "가로 1200 · 기본", [od(1, it("a", 5, name="공틀도어", width_mm=1200))], {}),
    ("공틀도어 — 한 칸 못 채움", "가로 1799 · 기본'", [od(1, it("a", 6, name="공틀도어", width_mm=1799))], {}),
    ("공틀도어 — 두 칸 더, 두 분", "+ 2자", [od(1, it("a", 7, ("김일", "이이"), name="공틀도어", width_mm=2100))], {}),
    ("공틀도어 — 외주와 나눔", "+ 1자", [od(1, it("a", 6, ("김일", "외주팀", "이이"), name="공틀도어", width_mm=1800))], {}),
    ("공틀도어 — 가로를 모름", "크기 확인 필요", [od(1, it("a", 5, name="공틀도어"))], {}),
    ("공틀도어 — 두 물건이 한 줄", "크기 확인 필요", [od(1, it("a", 5, name="공틀도어+붙박이", width_mm=1500))],
     {"cfg": {**config(), "category_rules": [{"contains": "공틀", "category": "공틀도어"}]}}),
    ("공틀도어 — 값이 없음", "단가 없음", [od(1, it("a", 5, name="공틀도어", width_mm=1500))], {"cfg": config(**BARE)}),
    ("리폼 — 첫 칸", "2300 이하", [od(1, it("a", 5, name="냉장고 리폼", width_mm=2300))], {}),
    ("리폼 — 둘째 칸", "2600 이하", [od(1, it("a", 5, name="냉장고 리폼", width_mm=2301))], {}),
    ("리폼 — 값이 없는 칸", "단가 없음", [od(1, it("a", 5, name="냉장고 리폼", width_mm=3000))], {}),
    ("리폼 — 너무 넓음", "크기 확인 필요", [od(1, it("a", 5, name="냉장고 리폼", width_mm=3001))], {}),
    ("리폼 — 가로를 모름", "크기 확인 필요", [od(1, it("a", 5, name="냉장고 리폼"))], {}),
    ("이전 — 8자", "8자 이하", [od(1, it("a", 8, name="이전 설치"))], {}),
    ("이전 — 값이 없는 칸", "단가 없음", [od(1, it("a", 9, name="이전 설치"))], {}),
    ("이전 — 너무 큼", "크기 확인 필요", [od(1, it("a", "13.5", name="이전 설치"))], {}),
    ("이전 — 자수 0 에 자수를 넣음", "크기 확인 필요", [od(1, it("a", 0, name="이전 설치"))],
     {"overrides": [_ov("a", units=4)]}),
    ("공틀도어 — 자수 0 에 자수를 넣음", "단가 없음", [od(1, it("a", 0, name="공틀도어", width_mm=1500))],
     {"overrides": [_ov("a", units=4)]}),
    ("홈바 — 5자 미만", "홈바장 5자 미만", [od(1, it("a", "4.9", name="홈바"))], {}),
    ("홈바 — 5자 미만인데 값이 없음", "단가 없음", [od(1, it("a", 4, name="홈바"))], {"cfg": config(**BARE)}),
    ("홈바 — 5자부터는 자수 셈", "'auto_amount': 45035", [od(1, it("a", 5, name="홈바"))], {}),
    ("크기별 값을 금액으로 고침", "'price_label': None", [od(1, it("a", 5, name="공틀도어", width_mm=1500))],
     {"overrides": [_ov("a", amount=5)]}),
]


@pytest.mark.parametrize("sees, orders, kw", [c[1:] for c in LINE_CASES], ids=[c[0] for c in LINE_CASES])
def test_lines_same(sees, orders, kw):
    assert sees in str(same_money(orders, **kw))


def _as(order_id=9, *items, **kw):
    base = {"status": "AS_RECEIVED", "as_visit_date": AS_DAY, "as_workers": ("김일", "이이")}
    base.update(kw)
    return od(order_id, *items, **base)


def _ok(worker="김일", slot=None, **kw):
    return AsConfirm(day=kw.pop("day", AS_DAY), order_id=kw.pop("order_id", 9), slot_worker=slot or worker,
                     worker=worker, **kw)


def _case(**kw):
    return AsCase(**{"cycle_id": "c1", "visit_date": AS_DAY, "current": True, **kw})


AS_CASES = [
    ("확인 전 AS", "AS 금액 · 기사님 확인", [_as()], {}),
    ("취소한 AS", "'as_lines': []", [_as(status="CANCELLED")], {}),
    ("AS 가 아닌 주문", "'as_lines': []", [_as(status="COMPLETED")], {}),
    ("다른 달 방문", "'as_lines': []", [_as(as_visit_date=OTHER)], {}),
    ("방문 없이 끝낸 건", "'as_lines': []", [_as(as_cases=(_case(no_visit=True),))], {"as_confirms": [_ok(amount=5)]}),
    ("기사님 이름이 없음", "'slot_worker': ''", [_as(as_workers=())], {}),
    ("빈 칸에 확정한 뒤 그 기사님을 적음", "'slot_worker': '김일', 'amount': 8000", [_as(as_workers=("김일",))],
     {"as_confirms": [AsConfirm(day=AS_DAY, order_id=9, slot_worker="", worker="김일", amount=8_000)]}),
    ("외주와 겹친 이름은 뺌", "'slot_worker': '박삼'", [_as(as_workers=("외주팀", "김일(3)박삼", "김하나"))], {}),
    ("금액을 넣음", "'amount': 13000", [_as()], {"as_confirms": [_ok(amount=13_000, entry_id=3)]}),
    ("항목으로 넣음", "'amount': 7000", [_as()], {"as_confirms": [_ok(as_item_key="as_basic")]}),
    ("없는 항목", "'confirmed': False", [_as()], {"as_confirms": [_ok(as_item_key="as_none"), _ok("이이", amount=0)]}),
    ("다른 분이 다녀옴", "'worker': '박삼'", [_as()], {"as_confirms": [_ok("박삼", slot="김일", amount=5_000)]}),
    ("다녀온 분이 빈칸", "AS 금액 · 기사님 확인", [_as()], {"as_confirms": [_ok("", slot="김일", amount=5_000)]}),
    ("안 간 기사님", "'absent': True", [_as()], {"as_confirms": [_ok(absent=True, amount=9)]}),
    ("한 줄에 확정 둘", "AS 금액 · 기사님 확인", [_as()], {"as_confirms": [_ok(amount=1), _ok(amount=2)]}),
    ("안 간 것과 간 것이 겹침", "'absent': True", [_as()], {"as_confirms": [_ok(amount=1), _ok(absent=True)]}),
    ("방문일이 지워진 뒤에도 확정한 줄", "'amount': 4000", [_as(as_visit_date=None, as_cases=(_case(),))],
     {"as_confirms": [_ok(amount=4_000), _ok(order_id=77, amount=6_000), _ok(day=OTHER, amount=1)]}),
    ("빼는 금액은 거절", "오류", [_as()], {"as_confirms": [_ok(amount=-1)]}),
    ("시공 잘못 — 본 시공자는 0원", "'fault_own': True",
     [_as(as_cases=(_case(fault=True, content="문틀"),), main_workers=("김일",))], {}),
    ("시공 잘못 — 넣은 금액도 0원", "'fault_own': True",
     [_as(as_cases=(_case(fault=True),), main_workers=("김일",))],
     {"as_confirms": [_ok(amount=9_000), _ok("이이", amount=3_000)]}),
    ("월급 기사님 무상", "'salaried': True", [_as(as_workers=("최에이",), as_cases=(_case(billing="free"),))], {}),
    ("월급 기사님 유상", "유상 AS · 시공비 판단 필요",
     [_as(as_workers=("최에이",), as_cases=(_case(billing="paid", customer_amount=50_000),))], {}),
    ("재시공 재방문", "RemakeLine",
     [od(4, it("a", 6), remake_visits=(
         RemakeVisit("r1", 1, D2, ("김하나", "이이"), amount=15_000, items=("붙박이장",), reason="모름",
                     first_day=D, first_workers=("김일",), refs=("a",)),
         RemakeVisit("r2", 2, D3, ("이이",)), RemakeVisit("r3", 3, OTHER, ("이이",), amount=1)))], {}),
]


@pytest.mark.parametrize("sees, orders, kw", [c[1:] for c in AS_CASES], ids=[c[0] for c in AS_CASES])
def test_as_and_remake_lines_same(sees, orders, kw):
    assert sees in str(same_money(orders, **kw))


def _day(kind, amount, worker="김일", day=D, **kw):
    return DayOverride(day=day, worker=worker, kind=kind, amount=amount, **kw)


def _regions(*rows):
    out = config()
    out["workers"][0]["freight_regions"] = [{"region": r, "amount": a} for r, a in rows]
    return out


TWO = [od(1, it("a", "3.3")), od(2, it("a", "1.7", ("김일", "이이")), it("b", 9, ("이이",)))]
SMALL = [od(1, it("a", 3))]
DAY_CASES = [
    ("하루 채움 — 집마다", "'fill_auto': 23002", SMALL + [od(2, it("a", "4.7"))], {}),
    ("하루 채움 — 두 분 · 두 집", "'needs_fill': True", TWO, {}),
    ("하루 채움 — 딱 다섯 자", "'fill_auto': None", [od(1, it("a", 5))], {}),
    ("하루 채움 — 금액을 모르는 줄", "채움 보류", [od(1, it("a", 3), it("b", 1, name="의자"))], {}),
    ("하루 채움 — 크기별 값만 있는 집", "'fill_auto': None", [od(1, it("a", 2, name="홈바"))], {}),
    ("하루 채움 — 크기별 값과 섞인 집", "'fill_auto'", [od(1, it("a", 2, name="홈바"), it("b", 1))], {}),
    ("하루 채움 — 시공비 아닌 줄은 뺌", "'fill_auto': 20002", [od(1, it("a", 3), it("b", 9, name="철거"))], {}),
    ("하루 채움을 고침", "'fill_overridden': True", SMALL, {"day_overrides": [_day(KIND_FILL, 5_500, entry_id=8)]}),
    ("보류된 채움을 고침", "'fill': 5500", [od(1, it("a", 3), it("b", 1, name="의자"))],
     {"day_overrides": [_day(KIND_FILL, 5_500)]}),
    ("붙을 날이 없는 하루 고침", "'target': 'FILL'", SMALL,
     {"day_overrides": [_day(KIND_FILL, 1, day=D2, entry_id=8), _day(KIND_FREIGHT, 2, day=D2),
                        _day(KIND_FREIGHT, 3, day=OTHER)]}),
    ("하루 고침이 겹침", "짝을 잃은 고침", SMALL,
     {"day_overrides": [_day(KIND_FILL, 1), _day(KIND_FILL, 2), _day(KIND_FILL, 3), _day(KIND_FREIGHT, 4),
                        _day(KIND_FREIGHT, 5), _day(KIND_FREIGHT, 6, day=D3), _day(KIND_FREIGHT, 7, day=D3)]}),
    ("모르는 하루 고침", "오류", SMALL, {"day_overrides": [_day("lunch", 1)]}),
    ("빼는 하루 고침", "오류", SMALL, {"day_overrides": [_day(KIND_FILL, -1)]}),
    ("최소 자수가 0", "'fill_auto': None", SMALL, {"min_units": 0}),
    ("최소 자수를 못박음", "'min_units': 'Fraction:7/2'", SMALL, {"min_units": "3.5"}),
    ("최소 자수가 단가표에 있음", "'min_units': 'Fraction:4'", SMALL, {"cfg": config(min_day_units=4)}),
    ("운임 — 무료 거리", "'freight_auto': 0", SMALL, {"distances": {1: 19_499}}),
    ("운임 — 첫 거리", "'freight_auto': 7000", SMALL, {"distances": {1: 19_500}}),
    ("운임 — 남은 거리는 한 칸 더", "'freight_auto': 9200", SMALL, {"distances": {1: 31_000}}),
    ("운임 — 남은 거리가 짧음", "'freight_auto': 8100", SMALL, {"distances": {1: 30_499}}),
    ("운임 — 가장 먼 집 하나", "'far_km': 50", SMALL + [od(2, it("a", 6))], {"distances": {1: 21_000, 2: 50_000}}),
    ("운임 — 직접 넣은 거리가 먼저", "'far_km': 44", SMALL, {"distances": {1: 21_000}, "manual_km": {1: 44}}),
    ("운임 — 거리를 못 잼", "거리를 못 잼", SMALL, {"distances": {}}),
    ("운임 — 누가 갔는지 모름", "운임 보류", [od(1, it("a", 6, workers=("모르미",)))], {"distances": {1: 40_000}}),
    ("운임을 고침", "'freight_overridden': True", SMALL,
     {"distances": {}, "day_overrides": [_day(KIND_FREIGHT, 0, worker="김일", entry_id=9)]}),
    ("지역 운임 — 큰 금액", "'freight_region': '가짜시 나구'", SMALL + [od(2, it("a", 6))],
     {"cfg": _regions(("가짜시", 1_000), ("가짜시 나구", 9_000)),
      "addresses": {1: "가짜시 가구 1", 2: {"address": "가짜시나구 2"}}}),
    ("지역 운임 — 표에 없는 곳", "'freight_auto': 0", SMALL, {"cfg": _regions(("가짜시", 1_000)), "addresses": {1: "충북 청주시 1"}}),
    ("지역 운임 — 주소가 없음", "주소로 지역을 알 수 없어", SMALL, {"cfg": _regions(("가짜시", 1_000)), "addresses": {1: ""}}),
    ("지역 운임 — 누가 갔는지 모름", "운임 보류", [od(1, it("a", 6), workers_changed=True)],
     {"cfg": _regions(("가짜시", 1_000)), "addresses": {1: "가짜시"}}),
    ("추가 금액 — 단가 곱하기 수량", "'extras_total': 15000", SMALL, {"extras": [Extra(D, "김일", extra_key="ladder", qty=3)]}),
    ("추가 금액 — 직접", "'extras_total': 4300", SMALL,
     {"extras": [Extra(D, "김일", amount=4_000), Extra(D, "김일", extra_key="etc", amount=300, order_id=1),
                 Extra(OTHER, "김일", amount=9), Extra(D3, "새사람", amount=100)]}),
    ("추가 금액 — 없는 항목", "그날 단가표에 없는", SMALL, {"extras": [Extra(D, "김일", extra_key="none")]}),
    ("추가 금액 — 금액이 빠짐", "오류", SMALL, {"extras": [Extra(D, "김일")]}),
    ("추가 금액 — 직접 넣는 항목에 금액이 빠짐", "오류", SMALL, {"extras": [Extra(D, "김일", extra_key="etc")]}),
    ("추가 금액 — 빼는 금액", "오류", SMALL, {"extras": [Extra(D, "김일", amount=-1)]}),
    ("추가 금액 — 빼는 수량", "오류", SMALL, {"extras": [Extra(D, "김일", extra_key="ladder", qty=-1)]}),
    ("직접 넣은 줄", "ManualLine", SMALL,
     {"manual": [ManualLine(1, "이이", "이이", D2, 3, "붙박이장", 2.5, 30_000, 4_000)]}),
    ("세금 셋 · 지급 방식 없음", "지급 방식 없음", [od(1, it("a", 7, ("김일", "이이", "박삼", "최사")))], {}),
    ("세금 — 옛 이름 줄로 찾음", "'tax_type': 'VAT_10'", [od(1, it("a", 7))],
     {"workers": [{"name": "새이름", "aliases": ["김일"], "tax_type": " vat_10 "}, "글자", {"name": ""}]}),
    ("조정을 더함", "'adjustment': 3333", [od(1, it("a", 7, ("김일", "이이")))],
     {"adjustments": {"김일": 3_333, "이이": -999_999, "최사": 1_000}}),
    ("AS 가 여럿인 달", "'absent': True", [_as(), od(1, it("a", 6))],
     {"as_confirms": [_ok(amount=13_000), _ok("이이", absent=True)], "distances": {1: 30_000, 9: 60_000}}),
]


@pytest.mark.parametrize("sees, orders, kw", [c[1:] for c in DAY_CASES], ids=[c[0] for c in DAY_CASES])
def test_days_and_totals_same(sees, orders, kw):
    assert sees in str(same_money(orders, **kw))
