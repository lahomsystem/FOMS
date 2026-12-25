"""시공비 — 옛 코드와 새 코드에 같은 준비물을 넣고 답 · 저장된 줄 · 밖으로 나간 일을 글자 그대로 견준다.

긴 함수를 나눌 때 쓰는 안전 그물이다. 새 코드의 안쪽 함수 이름은 바뀔 수 있어서 공개 함수와 주소로만 부른다.
이름 · 주소 · 단가는 모두 꾸민 값이다.
"""
from __future__ import annotations

import copy
import dataclasses
import importlib
import io
import json
import re
import sys
import zipfile
from collections.abc import Mapping
from contextlib import contextmanager
from datetime import date, datetime
from decimal import Decimal
from fractions import Fraction
from functools import cache
from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy import event
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from foms.services.installer_pay.days import DayOverride, Extra, KIND_FILL, KIND_FREIGHT
from foms.services.installer_pay.item_picks import CategoryPick, WorkerPick
from foms.services.installer_pay.line_types import (
    AsCase, AsConfirm, Dismissal, LineOverride, RemakeVisit,
)
from foms.services.installer_pay.manual_lines import ManualLine
from models import (
    InstallationWorker, InstallerPayDistance, InstallerPayEntry, InstallerPayInquiry, InstallerPayStatement, Notification,
    Order,
    OrderScheduleDate, PartnerOrg, SecurityLog, SystemSetting, User,
)
from tests.conftest import _reset_database_to_fresh, _reset_db_derived_process_caches
from tests.domains._installer_pay_support import AS_DAY, CONFIG, D, M, ROSTER, it, od
from tests.support.crew_pay_paths import patch_target
from tests.support.session_login import login_user

OLD = "foms.services.installer_pay."
NEW = "foms.areas.crew_pay.service."
MOVES = Path(__file__).resolve().parents[2] / "tools/qa/moves/crew-pay/R6-crew_pay.json"
NEW_TYPES = "foms.areas.crew_pay.schemas.line_types"


# --------------------------------------------------------------------------
# 견주는 도구
# --------------------------------------------------------------------------
def old(name: str):
    return importlib.import_module(OLD + name)


class _Moved:
    """옛 모듈 하나가 옮겨 간 새 자리들. 이름을 다른 파일로 나눠 옮겼으면 옮김표에서 자리를 찾는다."""

    def __init__(self, name: str) -> None:
        self.__dict__.update(_name=name, _home=importlib.import_module(NEW + name))

    def _spot(self, attribute: str):
        if hasattr(self._home, attribute):
            return self._home, attribute
        module, new_name = _moved_names().get((self._name, attribute), (None, attribute))
        if module is None:
            raise AttributeError(f"{self._name} 의 {attribute} 이(가) 옮김표에 없습니다")
        return importlib.import_module(module), new_name

    def __getattr__(self, attribute: str):
        return getattr(*self._spot(attribute))

    def __setattr__(self, attribute: str, value) -> None:
        setattr(*self._spot(attribute), value)


@cache
def _moved_names() -> dict[tuple[str, str], tuple[str, str]]:
    """(옛 모듈, 옛 이름) → (새 모듈, 새 이름)."""
    out = {}
    for path, row in json.loads(MOVES.read_text(encoding="utf-8"))["moves"].items():
        for source in row["from"]:
            place, _, named = source.partition(":")
            old_name, _, new_name = named.partition(" as ")
            out[(Path(place).stem, old_name)] = (path.removesuffix(".py").replace("/", "."), new_name or old_name)
    return out


def new(name: str) -> _Moved:
    return _Moved(name)


def plain(value):
    """클래스가 어느 모듈 것인지 지우고 순수한 자료로 푼다(셈으로 만든 칸까지 함께)."""
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        out = {"_": type(value).__name__}
        out.update({f.name: plain(getattr(value, f.name)) for f in dataclasses.fields(value)})
        out.update({k: plain(getattr(value, k)) for k, v in vars(type(value)).items() if isinstance(v, property)})
        return out
    if isinstance(value, Mapping):
        return {str(plain(k)): plain(v) for k, v in value.items()}
    if isinstance(value, (set, frozenset)):
        return sorted((plain(v) for v in value), key=str)
    if isinstance(value, (list, tuple)):
        return [plain(v) for v in value]
    if isinstance(value, (Fraction, Decimal, date, datetime)):
        return f"{type(value).__name__}:{value}"
    return value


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


def answer(fn, *args, **kw):
    """답을 순수한 자료로. 오류도 이름 · 글 · 상태 번호까지 답이다."""
    try:
        return plain(fn(*args, **kw))
    except Exception as exc:  # noqa: BLE001 - 어떤 오류든 옛것과 같아야 한다
        return {"오류": type(exc).__name__, "글": str(exc), "번호": getattr(exc, "status_code", getattr(exc, "status", None))}


# --------------------------------------------------------------------------
# 1. 줄 · 하루 · 사람 합계(순수 셈)
# --------------------------------------------------------------------------
SIZED = [{"key": "gongtle_1500", "label": "공틀", "unit_price": 31_000},
         {"key": "gongtle_extra", "label": "공틀 더", "unit_price": 3_300},
         {"key": "fridge_reform_2300", "label": "리폼", "unit_price": 41_000},
         {"key": "fridge_reform_2600", "label": "리폼", "unit_price": 43_000},
         {"key": "move_8", "label": "이전", "unit_price": 51_000},
         {"key": "homebar_small", "label": "홈바", "unit_price": 21_000}]


def config(**version) -> dict:
    """꾸민 설정 — 크기별 값 · 운임 규칙까지 든 것. ``version`` 은 단가표 판의 칸을 바꾼다."""
    out = copy.deepcopy(CONFIG)
    out["category_rules"] += [{"contains": "공틀", "category": "공틀도어"},
                              {"contains": "리폼", "category": "냉장고장 리폼"},
                              {"contains": "이전", "category": "이전 시공"},
                              {"contains": "단가없음", "category": "아일랜드"},
                              {"contains": "홈바", "category": "주문가구"}]
    out["price_versions"][0]["extras"] += copy.deepcopy(SIZED)
    out["price_versions"][0]["rates"] = {"붙박이장": 10_001, "하프장": 12_003, "주문가구": 9_007, "공틀도어": 1}
    out["price_versions"][0]["freight"] = {"free_km": 20, "base": 7_000, "step_km": 7, "step_pay": 1_100,
                                           "round_up_km": 4}
    out["price_versions"][0].update(version)
    return out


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
    ("지역 운임 — 표에 없는 곳", "표에", SMALL, {"cfg": _regions(("가짜시", 1_000)), "addresses": {1: "먼도 1"}}),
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


# --------------------------------------------------------------------------
# 2. DB 를 쓰는 일 — 비우기 → 심기 → 하기 → 저장된 줄 찍기를 옛것 · 새것으로 한 번씩
# --------------------------------------------------------------------------
NOW = datetime(2027, 2, 10, 1, 2, 3)
TODAY = date(2027, 2, 10)
SHIPMENT = {"construction_workers": ["김일", "이이", "박삼", "최사", "정당번"], "as_technicians": ["최에이"],
            "separate_installers": [{"name": "외주팀", "kind": "outsource"}, {"name": "협력사", "kind": "partner"}]}
#: 고객 이름마다 거리(m). 여기 없는 주문은 5km.
FAR = {"먼집": 61_000, "못잰집": None}
_STORED = (InstallerPayEntry, InstallerPayStatement, InstallerPayDistance, InstallerPayInquiry, SystemSetting,
           SecurityLog, Notification)
#: 돌릴 때마다 달라지는 칸(시계 · 요청 번호). 돈 · 사람 · 글이 아니다.
_CLOCK = {"timestamp", "created_at", "updated_at", "request_id"}


def freeze(monkeypatch, today: date = TODAY, now: datetime = NOW) -> None:
    """옛 · 새 모듈이 이름으로 들고 있는 시계까지 모두 멈춘다."""
    clock = {"now_utc_naive": lambda: now, "now_kst": lambda: now, "get_today_kst": lambda: today}
    for name, module in list(sys.modules.items()):
        if module is None or not name.startswith(("foms.areas.c", "foms.services.installer_pay", "foms.services.datetime",
                                                  "foms.services.sales_commission", "foms.web.", "foms.api.")):
            continue
        for key, fn in clock.items():
            if key in vars(module):
                monkeypatch.setattr(module, key, fn)


class Reading:
    def __init__(self, meters):
        self.meters, self.source, self.reason, self.previous_m = meters, "MEMORY", "" if meters else "아직 재지 않음", None


@pytest.fixture
def quiet(app, monkeypatch):
    """바깥(출고 설정 · 지도 · 푸시)을 막고 시계를 멈춘다. 밖으로 나가려던 푸시는 목록에 담아 답으로 견준다."""
    from foms.services.notifications import installer_notices

    sent: list = []
    for home in (old, new):
        for name in ("month_view", "distance", "closing", "entries", "inquiries", "settings", "live_cache", "phone_view",
                     "manual_entries", "line_ticks", "year_view", "home_card", "co_install", "advances"):
            home(name)
        monkeypatch.setattr(home("month_view"), "_default_shipment_settings", lambda: copy.deepcopy(SHIPMENT))
        monkeypatch.setattr(home("month_view"), "_default_distance_reader",
                            lambda db, orders, key: {o.id: Reading(FAR.get(o.customer_name, 5_000)) for o in orders})
    monkeypatch.setattr(installer_notices.push_sender, "enqueue_push_for_notification",
                        lambda number, **kw: sent.append(["푸시", number]))
    monkeypatch.setattr(installer_notices, "emit_erp_notification_to_users",
                        lambda ids, body: sent.append(["실시간", sorted(ids), body]))
    monkeypatch.setenv("FOMS_REMAKE_ENABLED", "1")
    freeze(monkeypatch)
    return sent


def forget() -> None:
    """프로세스 안에 담아 둔 셈을 버린다."""
    old("live_cache").drop()
    new("live_cache").drop()


def stored(models=_STORED) -> dict:
    db_session.rollback()
    db_session.expire_all()
    return {m.__tablename__: [{c.name: plain(getattr(row, c.name)) for c in m.__table__.columns if c.name not in _CLOCK}
                              for row in db_session.query(m).order_by(*m.__table__.primary_key.columns)] for m in models}


def gaps(want, got, path="") -> list[str]:
    """두 답이 어디서 어긋나는지 자리와 값으로 적는다."""
    if isinstance(want, dict) and isinstance(got, dict):
        return [g for k in [*want, *(k for k in got if k not in want)] for g in gaps(want.get(k), got.get(k), f"{path}/{k}")]
    if isinstance(want, (list, tuple)) and isinstance(got, (list, tuple)) and len(want) == len(got):
        return [g for n, (a, b) in enumerate(zip(want, got)) for g in gaps(a, b, f"{path}/{n}")]
    return [] if want == got else [f"{path}: 옛 {want!r:.200} · 새 {got!r:.200}"]


def twice(monkeypatch, story, *, sent=None, area="crew_pay") -> dict:
    """``story(service)`` 를 빈 DB 에서 옛것 · 새것으로 한 번씩 돌려 답 · 저장된 줄 · 밖으로 나간 일을 견준다."""
    seen = []
    for service, switch in ((old, ""), (new, area)):
        _reset_database_to_fresh()
        _reset_db_derived_process_caches()
        forget()
        monkeypatch.setenv("FOMS_NEW_AREAS", switch)
        if sent is not None:
            sent.clear()
        said = story(service)
        seen.append({"답": said, "저장": stored(), "밖으로": list(sent or ())})
    want, got = seen
    assert not gaps(want, got)[:8]
    assert got == want
    return want


def step(fn, *args, **kw):
    """한 번 하고 커밋한다. 거절되면 되돌리고 거절을 답으로 삼는다."""
    said = answer(fn, *args, **kw)
    if isinstance(said, dict) and "오류" in said:
        db_session.rollback()
    else:
        db_session.commit()
    return said


def boom(error):
    """부르면 ``error`` 를 던지는 가짜 함수."""
    def fake(*_args, **_kw):
        raise error
    return fake


def user(name="회계", role="ADMIN", team=None, **kw) -> int:
    row = User(username=f"u-{name}", password="x", role=role, team=team, name=name, is_active=True, **kw)
    db_session.add(row)
    db_session.commit()
    return int(row.id)


def partner_user(name="협력사", team="CONSTRUCTION") -> int:
    org = PartnerOrg(name=f"꾸민 협력사 {name}")
    db_session.add(org)
    db_session.flush()
    return user(name, "PARTNER", team, partner_org_id=org.id)


def item(name="붙박이장", width="3000", **kw) -> dict:
    return {"product_name": name, "spec_width": width, **kw}


def order(name="손님", *items, day=D, workers=("김일",), status="COMPLETED", sd=None, **kw) -> int:
    body = {"items": list(items) or [item()], "schedule": {"construction": {"date": day}},
            "shipment": {"construction_workers": list(workers)}}
    for key, value in (sd or {}).items():
        body[key] = {**body[key], **value} if isinstance(body.get(key), dict) else value
    row = Order(**{"received_date": "2026-11-01", "customer_name": name, "phone": "010-0000-0000",
                   "address": "가짜시 어딘가 1", "product": "붙박이장", "status": status, "is_erp_order": True,
                   "structured_data": body, **kw})
    db_session.add(row)
    db_session.commit()
    return int(row.id)


def as_order(name="에이에스", day=AS_DAY, workers=("김일",), status="AS_RECEIVED", **sd) -> int:
    return order(name, item(), day="2026-05-02", workers=workers, status=status,
                 sd={"schedule": {"as_visit": {"date": day}, "construction": {"date": "2026-05-02"}}, **sd})


def as_case(cid, visit=AS_DAY, **kw) -> dict:
    return {"cycle_id": cid, "transitions": [{"command": "AS_SCHEDULE", "payload": {"visit_date": visit}}], **kw}


def save_settings(service, actor=1, **over):
    cfg = {**config(), "origin": {"lat": 37.5, "lng": 127.0, "address": "가짜시 본사 1"}, **over}
    version = service("settings").load_settings(db_session)[0]
    said = step(service("settings").save_settings, db_session, cfg, base_version=version, actor_user_id=actor)
    assert "오류" not in said, said
    return said


SNAP = {"item_name": "붙박이장", "item_units": "10"}


def plant_month(service) -> SimpleNamespace:
    """한 달에 있을 수 있는 줄을 한 벌씩 심는다(시공 · 나누기 · 지방 · AS · 재시공 · 직접 넣은 줄 · 입력 행 여덟 가지)."""
    user()
    save_settings(service)
    ids = SimpleNamespace()
    ids.two = order("둘이", item(), item("하프장", "1500"), workers=("김일", "이이"))
    ids.small = order("작은집", item(width="600"), workers=("김일",), day="2026-12-04")
    ids.far = order("먼집", item(), workers=("이이",), day="2026-12-05")
    ids.blind = order("못잰집", item(), workers=("박삼",), day="2026-12-05")
    ids.none = order("이름없는집", item(), item("이름모를것"), workers=())
    ids.odd = order("모르는분", item(), workers=("없는분", "외주팀"))
    ids.gone = order("취소", item(), status="CANCELLED")
    ids.draft = order("초안", item(), status="DRAFT")
    ids.trash = order("휴지통", item(), deleted_at=datetime(2026, 12, 2))
    ids.wait = order("아직", item(), status="CONSTRUCTION", day="2026-12-28", workers=("최사",))
    ids.region = order("지방", item(), day="2026-12-11", workers=("이이",), is_regional=True,
                       shipping_scheduled_date="2026-12-10")
    ids.fix = order("고칠집", item(), item("하프장", "1500"), item("리폼", "2400"), day="2026-12-07", workers=("김일",))
    ids.sized = order("크기", item("공틀", "1500"), item("홈바", "600"), item("이전", "2400"), day="2026-12-08",
                      workers=("박삼",))
    ids.remake = order("다시", item(), item("하프장", "1500"), day="2026-12-09", workers=("김일",), sd={"remake": {"cycles": [
        {"cycle_id": "r1", "no": 1, "status": "DONE", "items": [{"ref": "idx:0", "name": "붙박이장"}], "reason": "흠집",
         "visit": {"date": "2026-12-15", "workers": ["김하나", "이이"]}, "pay": {"amount": 33_333}},
        {"cycle_id": "r2", "no": 2, "status": "OPEN", "items": [{"ref": "idx:1", "name": "하프장"}],
         "first": {"day": "2026-12-09", "workers": ["김일"]}, "visit": {"date": "2026-12-16", "workers": ["박삼"]}},
        {"cycle_id": "r3", "no": 3, "status": "RECEIVED", "items": [{"uid": "u9", "name": "장"}, "이상한 값"]},
        {"cycle_id": "r4", "no": 4, "status": "CANCELLED", "visit": {"date": "2026-12-17", "workers": ["김일"]}},
        "이상한 값"]}})
    ids.a_free = as_order("무상", shipment={"as_billing": {"type": "free"}, "as_content": "<p>문  닫힘</p>"})
    ids.a_paid = as_order("유상", workers=("최에이", "이이"), shipment={"as_billing": {"type": "paid", "amount": 44_000}})
    ids.a_none = as_order("빈칸", workers=(), day="2026-12-12")
    ids.a_many = as_order("여러번", workers=("김일", "박삼"), shipment={"main_installers": ["김일"]}, as_lifecycle={
        "current_cycle_id": "c2", "cycles": [as_case("c1", "2026-11-02", billing_snapshot={"type": "undecided"}),
                                             as_case("c2", installer_fault={"value": True}), "이상한 값"]})
    ids.a_quit = as_order("헛걸음", day="2026-12-13", as_lifecycle={"current_cycle_id": "c1", "cycles": [
        as_case("c1", "2026-12-13", no_visit={"at": "x"})]})
    ids.acts = []
    put = service("entries").create_entry
    first = {"work_date": D, "worker_name": "김일"}
    fix = {"work_date": "2026-12-07", "worker_name": "김일", "order_id": ids.fix, "snapshot": SNAP, "reason": "협의"}
    for payload in (
        {**first, "kind": "EXTRA", "extra_key": "ladder", "qty": "1.5", "unit_price": "3,333", "reason": "사다리"},
        {**first, "kind": "EXTRA", "extra_key": "etc", "amount": 700, "order_id": ids.two, "item_ref": "idx:0"},
        {**fix, "kind": "OVERRIDE", "override_target": "ITEM", "item_ref": "idx:0", "amount": 77_777, "auto_amount": 100_010},
        {**fix, "kind": "OVERRIDE", "override_target": "ITEM", "item_ref": "idx:1", "override_mode": "RATE_UNITS",
         "override_units": "3.33", "override_rate": 1_001, "snapshot": {"item_name": "하프장", "item_units": "5"}},
        {**fix, "kind": "OVERRIDE", "override_target": "ITEM", "item_ref": "idx:9", "amount": 5},
        {**first, "work_date": "2026-12-04", "kind": "OVERRIDE", "override_target": "FILL", "amount": 4_321, "reason": "협의"},
        {**first, "work_date": "2026-12-05", "worker_name": "이이", "kind": "OVERRIDE", "override_target": "FREIGHT",
         "amount": 12_345, "reason": "협의"},
        {"work_date": D, "kind": "DISMISS", "issue_kind": "NO_WORKER", "order_id": ids.none, "item_ref": "idx:0",
         "snapshot": SNAP, "reason": "고객이 함"},
        {"work_date": D, "kind": "WORKER", "order_id": ids.odd, "item_ref": "idx:0", "workers": ["김하나", "박삼"], "snapshot": SNAP},
        {"work_date": "2026-12-08", "kind": "WORKER", "order_id": ids.sized, "item_ref": "idx:1", "cleared": True,
         "snapshot": {"item_name": "홈바", "item_units": "2"}},
        {"work_date": D, "kind": "CATEGORY", "order_id": ids.none, "item_ref": "idx:1", "category": "하프장",
         "snapshot": {"item_name": "이름모를것", "item_units": "10"}},
        {"work_date": AS_DAY, "worker_name": "이이", "kind": "AS_VISIT", "order_id": ids.a_paid, "as_item_key": "as_basic"},
        {"work_date": AS_DAY, "worker_name": "박삼", "kind": "AS_VISIT", "order_id": ids.a_many, "absent": True},
        {"work_date": "2026-12-12", "worker_name": "이이", "slot_worker": "", "kind": "AS_VISIT", "order_id": ids.a_none,
         "amount": 8_888},
        {**first, "kind": "ADVANCE", "amount": 50_000, "reason": "가불"},
        # 거절되는 것들 — 거절 글도 같아야 한다
        {**first, "kind": "EXTRA", "extra_key": "etc", "amount": 700, "order_id": ids.two, "item_ref": "idx:0"},
        {**first, "kind": "EXTRA", "item_ref": "idx:0", "amount": 1},
        {**first, "kind": "EXTRA"},
        {**first, "kind": "OVERRIDE", "override_target": "FILL", "amount": 1},
        {**first, "kind": "OVERRIDE", "override_target": "FILL", "override_mode": "RATE_UNITS", "amount": 1, "reason": "가"},
        {"work_date": D, "kind": "WORKER", "order_id": ids.odd, "item_ref": "idx:0", "workers": ["외주팀"], "snapshot": SNAP},
        {"work_date": D, "kind": "WORKER", "order_id": ids.odd, "item_ref": "idx:0", "workers": ["처음보는분"], "snapshot": SNAP},
        {"work_date": D, "kind": "CATEGORY", "order_id": ids.none, "item_ref": "idx:1", "category": "없는분류", "snapshot": SNAP},
        {"work_date": "2026-13-01", "kind": "ADVANCE", "worker_name": "김일", "amount": 1},
        {**first, "kind": "ADVANCE", "amount": 0},
        {**first, "kind": "EXTRA", "order_id": 9_999, "amount": 1},
        {**first, "kind": "모름"}, None,
    ):
        ids.acts.append(step(lambda p=payload: [None if e is None else service("entries").entry_dict(e)
                                                for e in put(db_session, p, actor_user_id=1)]))
    manual = {"work_date": D, "worker_name": "박삼", "order_id": ids.two, "work_amount": 9_999, "item_name": "직접 넣은 것",
              "units": "1.25", "freight_amount": 2_001}
    for payload in (manual, manual, {**manual, "work_date": "2026-12-20", "units": 0, "freight_amount": 0},
                    {**manual, "order_id": 9_999}, {**manual, "work_amount": -1}):
        ids.acts.append(step(lambda p=payload: service("manual_entries").manual_dict(
            service("manual_entries").create_manual(db_session, p, actor_user_id=1)[0])))
    tick = {"work_date": D, "worker_name": "이이", "order_id": ids.two, "item_ref": "idx:0",
            "snapshot": {"item_name": "붙박이장", "units": 5, "amount": 1}}
    for payload in (tick, tick, {**tick, "order_id": True}, {**tick, "replaces": 9_999}):
        ids.acts.append(step(lambda p=payload: plain(service("line_ticks").create_tick(db_session, p, actor_user_id=1)[0].snapshot)))
    return ids


def see(service, month=M, **kw):
    return answer(service("month_view").month_view, db_session, month, today=TODAY, **kw)


def test_month_same(quiet, monkeypatch):
    """한 달 전체 · 거르기마다 · 확인 필요 묶음."""
    def story(service):
        ids = plant_month(service)
        out = {"입력": ids.acts, "달": see(service, with_basis=True), "묶음": answer(
            service("month_view").month_issues, db_session, M, today=TODAY)}
        for kw in ({"worker": "김하나"}, {"worker": "없는분"}, {"day": D}, {"worker": "이이", "day": "2026-12-05"},
                   {"status": "all"}, {"status": "done"}, {"status": "notdone"}, {"status": "모름"}):
            out[str(kw)] = see(service, **kw)
        out["빈 달"] = see(service, "2026-07")
        out["한 해"] = answer(service("year_view").year_view, db_session, 2026, today=TODAY)
        return out

    said = twice(monkeypatch, story)["답"]
    month = said["달"]
    names = {p["worker"]: p for p in month["people"]}
    assert {"김일", "이이", "박삼"} <= set(names)
    assert all(p["total"] > 0 for name, p in names.items() if name in ("김일", "이이", "박삼"))
    text = repr(month)
    for part in ("remake_open", "33333", "77777", "'fill_overridden': True", "12345", "'freight': 2001", "50000",
                 "'fault_own': True", "'salaried': True", "'absent': True", "8888", "'regional': True"):
        assert part in text, part
    assert len([a for a in said["입력"] if isinstance(a, dict) and "오류" in a]) >= 14
    assert said[str({"status": "모름"})]["오류"] == "ValueError"
    assert len(said[str({"worker": "김하나"})]["people"]) == 1
    assert said[str({"status": "done"})]["people"] != said[str({"status": "notdone"})]["people"]


def sheet_text(data: bytes) -> dict:
    """엑셀 바이트 → 속 파일마다 글(만든 시각이 든 파일은 뺀다)."""
    with zipfile.ZipFile(io.BytesIO(data)) as box:
        return {n: box.read(n).decode("utf-8") for n in sorted(box.namelist()) if not n.startswith("docProps")}


def check_all(service, month) -> list:
    closing = service("closing")
    out = []
    for person in see(service, month)["people"]:
        out.append(step(closing.set_check, db_session, {"month": month, "worker_key": person["worker_key"], "checked": True,
                                                        "fingerprint": person["fingerprint"]}, actor_user_id=1, today=TODAY))
    return out


def widen(order_id: int, width: str) -> None:
    row = db_session.get(Order, order_id)
    sd = copy.deepcopy(row.structured_data)
    sd["items"][0]["spec_width"] = width
    row.structured_data = sd
    flag_modified(row, "structured_data")
    db_session.commit()


JAN, FEB = "2027-01", "2027-02"


def test_closing_and_carry_same(quiet, monkeypatch):
    """확인 끝 → 마감 → 지급 → 뒤늦은 고침 → 다음 달 조정 · 가불 · 모자란 돈 넘김 → 마감 풀기 · 엑셀."""
    def story(service):
        me = user()
        crew = user("김일", "STAFF", "CONSTRUCTION")
        save_settings(service, workers=[{"name": "김일", "aliases": ["김하나"], "tax_type": "WITHHOLD_3_3", "user_id": crew},
                                        {"name": "이이", "aliases": [], "tax_type": "VAT_10"},
                                        {"name": "박삼", "aliases": [], "tax_type": "NONE"}])
        closing, put = service("closing"), service("entries").create_entry
        def do(name, *args, **kw):
            return step(getattr(closing, name), db_session, *args, actor_user_id=me, **kw)

        dec = [order(f"손님{n}", item(width=w), workers=(who,)) for n, (who, w) in enumerate(
            (("김일", "3000"), ("김일", "1050"), ("이이", "2130"), ("박삼", "300")))]
        held = order("이름없음", workers=(), day="2026-12-22")
        jan = [order(f"새해{who}", item(width="900"), workers=(who,), day="2027-01-06") for who in ("김일", "이이", "박삼")]
        out = {}
        for n, body in enumerate(({"month": "2026-13"}, {"month": M}, {"month": M, "worker_key": "김일"}, None,
                                  {"month": M, "worker_key": "없는분", "checked": True},
                                  {"month": M, "worker_key": "김일", "checked": True, "fingerprint": "낡은 것"},
                                  {"month": M, "worker_key": "김일", "checked": False})):
            out[f"확인 {n}"] = do("set_check", body, today=TODAY)
        out["막힌 미리보기"] = answer(closing.closing_preview, db_session, M, today=TODAY)
        out["막힌 마감"] = do("close_month", M, today=TODAY)
        db_session.query(Order).filter(Order.id == held).delete()
        db_session.commit()
        out["확인"] = check_all(service, M)
        out["끄기"] = do("set_check", {"month": M, "worker_key": "이이", "checked": False}, today=TODAY)
        out["덜 확인한 마감"] = do("close_month", M, today=TODAY)
        check_all(service, M)
        out["아직 안 지난 달"] = do("close_month", FEB, today=TODAY)
        out["빈 달"] = do("close_month", "2026-06", today=TODAY)
        out["미리보기"] = answer(closing.closing_preview, db_session, M, today=TODAY)
        out["마감"] = do("close_month", M, today=TODAY)
        out["또 마감"] = do("close_month", M, today=TODAY)
        out["마감 뒤 확인"] = do("set_check", {"month": M, "worker_key": "이이", "checked": False}, today=TODAY)
        out["마감 뒤 입력"] = step(put, db_session, {"kind": "EXTRA", "work_date": D, "worker_name": "김일", "amount": 1},
                              actor_user_id=me)
        out["마감한 달"] = [see(service), see(service, worker="김하나"), see(service, day=D), see(service, status="done")]
        out["엑셀"] = sheet_text(service("export").build_export(see(service)))
        rows = {r.worker_key: int(r.id) for r in db_session.query(InstallerPayStatement).filter_by(month=M)}
        out["지급"] = [do("mark_paid", rows["김일"]), do("mark_paid", rows["김일"]), do("mark_paid", 9_999),
                     do("undo_paid", rows["김일"], reason=""), do("undo_paid", rows["김일"], reason="잘못 누름"),
                     do("undo_paid", rows["김일"], reason="또"), do("mark_paid", rows["김일"]), do("mark_paid", rows["박삼"])]
        widen(dec[0], "1200")     # 드린 달이 뒤늦게 줄었다 → 다음 달에서 뺀다
        widen(dec[2], "3000")     # 아직 안 드린 달이 늘었다 → 알림
        widen(dec[3], "2400")     # 드린 달이 늘었다 → 다음 달에 더한다
        out["다음 달"] = see(service, JAN, with_basis=True)
        out["가불"] = [step(lambda p=p: plain(put(db_session, p, actor_user_id=me)[0].amount)) for p in (
            {"kind": "ADVANCE", "work_date": "2027-01-10", "worker_name": "박삼", "amount": 900_000},
            {"kind": "ADVANCE", "work_date": "2027-01-11", "worker_name": "이이", "amount": 1_000},
            {"kind": "ADVANCE", "work_date": D, "worker_name": "이이", "amount": 1_000})]
        out["가불 넣은 달"] = see(service, JAN)
        out["1월 엑셀"] = sheet_text(service("export").build_export(see(service, JAN)))
        out["1월 확인"] = check_all(service, JAN)
        out["1월 마감"] = do("close_month", JAN, today=TODAY)
        out["2월"] = see(service, FEB)
        out["못 푸는 달"] = do("reopen_month", M, reason="다시")
        out["까닭 없음"] = do("reopen_month", JAN, reason=" ")
        out["풀기"] = do("reopen_month", JAN, reason="다시 셈")
        out["또 풀기"] = do("reopen_month", JAN, reason="다시 셈")
        out["푼 뒤"] = see(service, JAN)
        widen(jan[0], "300")
        out["한 해"] = answer(service("year_view").year_view, db_session, 2027, today=TODAY)
        out["이름"] = [service("export").export_file_names(M), service("export").export_file_names(M, "김일")]
        return out

    said = twice(monkeypatch, story)
    out = said["답"]
    assert out["마감"].get("오류") is None and out["1월 마감"].get("오류") is None and out["풀기"].get("오류") is None
    moved = {p["worker"]: p for p in out["다음 달"]["people"]}
    assert moved["김일"]["adjustment"] < 0 < moved["박삼"]["adjustment"] and moved["이이"]["adjustment"] == 0
    assert out["다음 달"]["closing"]["notices"]
    assert out["못 푸는 달"]["번호"] == 409
    left = {p["worker"]: p["advance_carry_in"] for p in out["2월"]["people"]}
    assert 0 < left["박삼"] < 900_000, "못 뺀 가불이 다음 달로 넘어가지 않았다"
    frozen = {(r["month"], r["worker_key"]): r for r in said["저장"]["installer_pay_statements"]}
    assert frozen[(M, "김일")]["net"] == frozen[(M, "김일")]["gross"] - frozen[(M, "김일")]["tax_income"] - frozen[
        (M, "김일")]["tax_local"] > 0
    assert frozen[(M, "이이")]["vat"] > 0 and frozen[(M, "이이")]["status"] == "CLOSED"


def test_as_only_people_left_out_same(quiet, monkeypatch):
    """AS 만 하는 기사님은 한 달 셈 · 확인 필요에서 빠진다(계정이 붙은 이름 · 꺼진 계정까지)."""
    def story(service):
        user()
        ids = [user("정당번", "STAFF", "CONSTRUCTION", as_installer=True), user("김일", "STAFF", "CONSTRUCTION"),
               user("이이", "STAFF", "CONSTRUCTION", as_installer=True), user("박삼", "STAFF", "CONSTRUCTION")]
        order("한집", item(), workers=("정당번", "김일"))
        order("두집", item(), item("이름모를것"), workers=("이이", "박삼"), day="2026-12-04")
        out = []
        for crew in ([], [_w("박삼", user_id=ids[2]), _w("이이", user_id=ids[3])]):
            save_settings(service, **({"workers": crew} if crew else {}))
            out += [see(service), see(service, worker="정당번")]
        db_session.get(User, ids[0]).is_active = False
        db_session.commit()
        return [*out, see(service)]

    said = twice(monkeypatch, story)["답"]
    names = [[p["worker"] for p in one["people"]] for one in said]
    assert "정당번" not in names[0] and "김일" in names[0] and "박삼" in names[0] and names[2] != names[0], names


def test_remembered_month_same(quiet, monkeypatch):
    """기억해 둔 달 — 5분 안에는 앞 답, 지나거나 지우거나 설정이 바뀌면 다시 센다. 마감한 달은 기억하지 않는다."""
    def story(service):
        user()
        save_settings(service)
        order("한집", item())
        cache, clock = service("live_cache"), [100.0]
        monkeypatch.setattr(*patch_target("live_clock"), lambda: clock[0])
        cache.drop()
        out = [cache.month(db_session, M)["people"]]
        out[0].clear()   # 받아 간 쪽이 고쳐도 기억은 그대로다
        order("두집", item(), day="2026-12-04")
        out.append(cache.month(db_session, M))
        for change in (lambda: clock.__setitem__(0, 401.0), lambda: order("세집", item(), day="2026-12-05"), cache.drop,
                       lambda: order("네집", item(), day="2026-12-07"), cache.drop,
                       lambda: save_settings(service, pay_day=3), lambda: check_all(service, M),
                       lambda: step(service("closing").close_month, db_session, M, actor_user_id=1)):
            change()
            out.append(cache.month(db_session, M))
        cache.drop()
        return out

    totals = [one["people"][0]["total"] for one in twice(monkeypatch, story)["답"][1:]]
    assert totals[0] < totals[1] == totals[2] < totals[3] == totals[4] < totals[5], totals


def test_negative_month_carries_same(quiet, monkeypatch):
    """조정이 번 돈보다 커서 합계가 0원 밑인 달 — 모자란 돈이 다음 달로 넘어간다. 오래전에 안 드린 달은 알림."""
    def story(service):
        me = user()
        save_settings(service)
        closing = service("closing")
        big = order("큰집", item(width="9000"), day="2026-12-03")
        order("작은집", item(width="300"), day="2027-01-06")
        order("옛집", item(), day="2026-08-06", workers=("이이",))
        out = []
        for month in ("2026-08", M):
            check_all(service, month)
            out.append(step(closing.close_month, db_session, month, actor_user_id=me, today=TODAY))
        row = db_session.query(InstallerPayStatement).filter_by(month=M).one()
        out.append(step(closing.mark_paid, db_session, int(row.id), actor_user_id=me))
        widen(big, "300")
        out.append(see(service, JAN))
        check_all(service, JAN)
        out.append(step(closing.close_month, db_session, JAN, actor_user_id=me, today=TODAY))
        order("이월", item(), day="2027-02-03")
        out += [see(service, FEB), sheet_text(service("export").build_export(see(service, JAN)))]
        return out

    said = twice(monkeypatch, story)["답"]
    assert "NEGATIVE_TOTAL" in repr(said[3]) and said[3]["people"][0]["total"] < 0
    assert said[5]["people"][0]["adjustments"], "모자란 돈이 다음 달로 넘어오지 않았다"
    assert "2026-08" in repr(said[5]["closing"]["notices"])


def test_adjustment_rules_same():
    """앞 달 사본과 지금 셈을 견주는 규칙 — 줄마다 차액 · 모르는 금액 · 이미 넘어간 조정 · 돈 드림 앞뒤 · 모자란 돈."""
    def day(at=D, **kw):
        return {"day": at, "lines": [], "as_lines": [], "manuals": [], "fill": 0, "freight": 0, "extras_total": 0, **kw}

    def line(amount, ref="idx:0", **kw):
        return {"order_id": 1, "item_ref": ref, "item_name": f"장 {ref}", "amount": amount, **kw}

    def stmt(month, status="PAID", *days, name="김일", gross=0, basis=True, adjustments=()):
        basis = {"basis": {"pay": {}, "shipment": {}}} if basis else {}
        return SimpleNamespace(month=month, status=status, worker_name=name, gross=gross,
                               lines={"days": list(days), "adjustments": list(adjustments), **basis})

    before = day(lines=[line(10_001), line(20_003, "idx:1"), line(7, "idx:2")], fill=500, freight=40, extras_total=-3,
                 as_lines=[{"order_id": 2, "worker": "김일", "amount": 3_333}, {"order_id": 3, "worker": "김일", "amount": 9, "absent": True}],
                 manuals=[{"order_id": 4, "item_name": "직접", "work": 100, "freight": 11}])
    after = day(lines=[line(10_002), line(10_002), line(None, "idx:1"), line(7, "idx:2", checks=["거리"]), line(30_000, "idx:3")],
                fill=501, extras_total=-3, as_lines=[{"order_id": 2, "worker": "김일", "checks": ["금액"]}, {"order_id": 5, "worker": "", "amount": 5},
                                                     {"order_id": 6, "worker": "김일", "amount": 6}],
                manuals=[{"order_id": 4, "item_name": "직접", "work": 90, "freight": 12}, {"order_id": None, "work": 5}])
    held = day("2026-12-04", fill_held=True, freight_held=True, fill=700)
    moved = {"source_month": M, "kind": "item", "day": D, "order_id": 1, "item_ref": "idx:0", "amount": 4_000}
    carried = {"source_month": M, "kind": "carry", "amount": -900}
    now = [{"worker": "김일", "days": [after, held]}, {"worker": "새분", "days": [day(lines=[line(77)])]}]
    months = [
        {M: [stmt(M, "PAID", before)]}, {M: [stmt(M, "CLOSED", before)]}, {M: [stmt(M, "OPEN", before)]}, {}, {M: [stmt(M, "PAID", before, basis=False)]},
        {M: [stmt(M, "CLOSED", before), stmt(M, "PAID", name="이이")]}, {M: [SimpleNamespace(month=M, status="PAID", worker_name="김일", gross=0, lines=None)]},
        {M: [stmt(M, "PAID", before)], JAN: [stmt(JAN, "PAID", adjustments=[moved, moved, carried, {**moved, "source_month": "2026-11"}])]},
        {M: [stmt(M, "CLOSED", before)], JAN: [stmt(JAN, "CLOSED", adjustments=[moved])]}, {M: [stmt(M, "CLOSED", before)], JAN: [stmt(JAN, "OPEN", adjustments=[moved])]},
        {M: [stmt(M, "PAID", before, gross=-900)]}, {M: [stmt(M, "PAID", before, gross=-900)], JAN: [stmt(JAN, "PAID", adjustments=[carried])]},
        {M: [stmt(M, "OPEN", before, gross=-900)], JAN: [stmt(JAN, "PAID", gross=-1)]}]
    said = []
    for home in (old, new):
        adjust = home("adjust")
        out = [answer(adjust.amount_keys, one) for one in (None, {}, {"days": [before]}, {"days": [after, held, after]})]
        out.append([adjust.shift_month(M, n) for n in (-12, -1, 0, 1, 13)])
        for rows in months:
            has = all(isinstance(row.lines, dict) and "basis" in row.lines for row in rows.get(M, []))
            for target in (JAN, FEB):
                out.append(answer(
                    adjust.month_adjustments, target, statements_by_month=rows, canon_key=lambda n: "".join(n.split()),
                    recompute=lambda source, has=has: (now if source == M else []) if has else None,
                    latest_rows=[stmt("2026-05", "PAID", gross=-55, name="박삼"), stmt("2026-05", "PAID", gross=55, name="최사")],
                    old_unpaid=[stmt("2026-06", "CLOSED", name="최사"), stmt("2026-05", "CLOSED", name="최사")]))
        said.append(out)
    assert not gaps(*said)[:8]
    assert "오류" not in repr(said[0]), said[0]
    text = repr(said[0])
    assert all(word in text for word in ("마감을 풀고", "돈을 드린 것으로", "금액을 몰라", "남아 있지 않아", "석 달이", "-900"))


#: 줄 입력에서 거절하는 값. 앞의 넷은 받는다.
ENTRY = {"work_date": D, "worker_name": "김일", "kind": "EXTRA", "extra_key": "etc", "amount": 7}
FIX = {"work_date": D, "worker_name": "이이", "kind": "OVERRIDE", "override_target": "ITEM", "order_id": 1, "item_ref": "idx:0", "reason": "협의",
       "amount": "12,345", "auto_amount": 5, "snapshot": SNAP}
ENTRY_BODIES = [
    {**FIX, "override_mode": "RATE_UNITS", "override_units": "2.345", "override_rate": 1_001}, {**ENTRY, "amount": "1,000"}, {**FIX, "work_date": "2026-12-04"},
    {**ENTRY, "kind": "AS_VISIT", "order_id": 2, "as_item_key": "x", "amount": ""}, *({**ENTRY, "amount": v} for v in (None, True, "", "글", "1.5", "inf", -1, 10**12)),
    *({**ENTRY, "work_date": v} for v in (None, "2026-13-01", "12-03", 5)), *({**ENTRY, "worker_name": v} for v in ("", "가" * 200)),
    *({**ENTRY, "kind": v} for v in (None, "없음")), *({**FIX, k: v} for k, v in (
        ("reason", ""), ("reason", "가" * 600), ("override_target", "x"), ("override_mode", "x"), ("order_id", ""), ("order_id", "글"), ("order_id", True), ("order_id", 999),
        ("item_ref", ""), ("item_ref", "가" * 300), ("snapshot", None), ("snapshot", {"item_name": "장"}), ("snapshot", {"item_name": "장", "item_units": "글"}))),
    {**FIX, "override_target": "FREIGHT", "override_mode": "RATE_UNITS"}, {**FIX, "override_target": "FREIGHT", "work_date": "2026-12-05"},
    *({**FIX, "override_mode": "RATE_UNITS", "override_units": u, "override_rate": m} for u, m in ((None, 1), (True, 1), ("글", 1), (-1, 1), (10**9, 1), (1, None))),
    *({**FIX, "kind": "DISMISS", "issue_kind": k, "reason": why} for k, why in (("NO_WORKER", "까닭"), ("x", "까닭"), ("NO_WORKER", ""))),
    *({**ENTRY, "kind": "AS_VISIT", **kw} for kw in ({"order_id": None}, {"order_id": 1, "absent": True}, {"order_id": 1, "slot_worker": "", "amount": 9}, {"order_id": 1, "amount": None})),
    *({**FIX, "kind": "WORKER", "workers": w, "cleared": c} for w, c in (
        ([], False), ("글", False), (["김일", "김일", "이이"], False), (list("가나다라마바사"), False), (["김일"], True), ([], True), (["모르는분"], False))),
    *({**FIX, "kind": "CATEGORY", "category": c} for c in ("", "없는 분류", "몸통", None)),
    *({**ENTRY, "kind": "ADVANCE", "work_date": at} for at in (D, "2027-02-20", "2027-03-20"))]


def test_line_entries_by_address_same(app, quiet, monkeypatch):
    """줄 넣기 · 체크 · 바꿔 넣기 · 지우기가 받는 값과 거절하는 값, 겹쳤을 때와 끊겼을 때."""
    def story(service):
        freeze(monkeypatch)
        user()
        save_settings(service)
        order("한집", item(), item("하프장", "1500"), workers=("김일", "이이"))
        order("두집", item(), day="2026-12-04")
        ask = web(app, 1)
        out = {"넣기": [ask("/entries", b) for b in ENTRY_BODIES], "달": ask(f"/month?month={M}")}
        first = {"work_date": D, "worker_name": "김일", "order_id": 1, "item_ref": "idx:0", "snapshot": {"item_name": "붙박이장", "units": "5", "amount": "글"}}
        made = ask("/ticks", first)
        number = made[1]["data"]["tick"]["id"] if made[0] == 201 else 0
        out["체크"] = [made, *(ask("/ticks", {**first, **kw}) for kw in (
            {"replaces": "글"}, {"replaces": True}, {"replaces": 999}, {"replaces": 1}, {"item_ref": "idx:1", "replaces": number}, {"replaces": number, "snapshot": "글"},
            {"replaces": number}, {"worker_name": ""}, {"order_id": "글"}, {"order_id": 999}, {"work_date": "x"}, {"item_ref": "idx:1"})), ask("/ticks", [1])]
        out["체크 풀기"] = [ask(f"/ticks/{n}/void", {}) for n in (number, number + 1, number + 1, 1, 999)]
        with broken_commit(IntegrityError("겹침", {}, Exception("겹침"))):
            out["겹침"] = [ask(p, b) for p, b in (("/entries", ENTRY), ("/ticks", first), ("/manual-lines", {
                "work_date": D, "worker_name": "김일", "item_name": "직접", "work_amount": 9, "units": 1}), ("/ticks/999/void", {}))]
        with broken_commit(SQLAlchemyError("끊김")):
            out["끊김"] = [ask(f"/ticks/{number + 2}/void", {}), ask("/manual-lines/999/void", {})]
        with monkeypatch.context() as broken:
            for home in (old, new):
                for where in ("month_view", "year_view"):
                    broken.setattr(home(where), "load_settings", boom(SQLAlchemyError("끊김")))
            out["읽다 끊김"] = [ask(p) for p in ("/month?month=2026-11", "/issues?month=2026-11", "/year?year=2025", "/export?month=2026-11",
                                            "/closings/preview?month=2026-11")]
        return out

    said = twice(monkeypatch, story)["답"]
    codes = [one[0] for one in said["넣기"]]
    assert codes[:3] == [201] * 3 and {400, 404} <= set(codes) and codes.count(400) > 25, codes
    assert [one[0] for one in said["체크"]][:7] == [201, 400, 400, 404, 404, 409, 201], said["체크"]


def test_closing_addresses_same(app, quiet, monkeypatch):
    """확인 끝 · 마감 · 돈 드림 · 되돌리기 · 마감 풀기 주소의 답과 남긴 기록."""
    def story(service):
        freeze(monkeypatch)
        user()
        clerk = user("회계둘", "STAFF", "ACCOUNTING")
        save_settings(service)
        order("한집", item(), workers=("김일", "이이"))
        boss, staff = web(app, 1), web(app, clerk)
        people = {p["worker"]: p for p in boss(f"/month?month={M}")[1]["data"]["people"]}
        def mark(name, **kw):
            return {"month": M, "worker_key": people[name]["worker_key"], "checked": True, "fingerprint": people[name]["fingerprint"], **kw}
        out = {"표시": [staff("/checks", b, "PUT") for b in (
            mark("김일"), mark("김일", checked=False), mark("김일"), mark("이이", fingerprint="낡은것"), mark("이이", worker_key="없는분"), {}, [1])]}
        out["마감"] = [staff("/closings/preview?month=" + M), staff("/closings", {"month": M}), staff("/checks", mark("이이"), "PUT"), staff("/closings", {"month": M}),
                     staff("/closings", {"month": M}), staff("/closings", {}), staff("/checks", mark("이이"), "PUT")]
        rows = [r.id for r in db_session.query(InstallerPayStatement).order_by(InstallerPayStatement.id)]
        out["돈 드림"] = [staff(f"/statements/{n}/paid", {}) for n in (rows[0], rows[0], 999)]
        out["되돌림"] = [who(f"/statements/{rows[0]}/paid/undo", b) for who, b in ((staff, {"reason": "잘못"}), (boss, {}), (boss, {"reason": "잘못"}), (boss, {"reason": "또"}))]
        staff(f"/statements/{rows[0]}/paid", {})
        out["못 풂"] = boss(f"/closings/{M}/reopen", {"reason": "고침"})
        boss(f"/statements/{rows[0]}/paid/undo", {"reason": "잘못"})
        with broken_commit(SQLAlchemyError("끊김")):
            out["끊김"] = [boss(f"/closings/{M}/reopen", {"reason": "고침"}), boss(f"/statements/{rows[1]}/paid", {})]
        with broken_commit(IntegrityError("겹침", {}, Exception("겹침"))):
            out["겹침"] = boss(f"/statements/{rows[1]}/paid", {})
        out["풀기"] = [who(f"/closings/{at}/reopen", b) for who, at, b in (
            (staff, M, {"reason": "고침"}), (boss, M, {}), (boss, M, {"reason": "고침"}), (boss, M, {"reason": "또"}), (boss, "x", {"reason": "고침"}))]
        out["뒤"] = boss(f"/month?month={M}")
        return out

    said = twice(monkeypatch, story)["답"]
    codes = {k: [one[0] for one in v] for k, v in said.items() if isinstance(v, list)}
    assert codes["마감"][3] == 201 and codes["마감"][1] == 409 and codes["돈 드림"] == [200, 409, 404], codes
    assert codes["되돌림"][:3] == [403, 400, 200] and codes["풀기"][:3] == [403, 400, 200] and said["못 풂"][0] == 409, codes


def test_together_and_void_same(quiet, monkeypatch):
    """같이 시공한 분 함께 고치기 · 바꿔 넣기 · 무효 · 거리 직접 적기."""
    def story(service):
        me = user()
        save_settings(service)
        both = order("둘이", item(), item("하프장", "1500"), workers=("김일", "이이"))
        order("무상", item(), day=D)
        body = {"kind": "OVERRIDE", "override_target": "ITEM", "override_mode": "AMOUNT", "work_date": D, "worker_name": "김일",
                "order_id": both, "item_ref": "idx:0", "snapshot": SNAP, "reason": "협의", "amount": 30_001,
                "auto_amount": 50_005}
        def group(payload):
            return step(lambda: [[service("entries").entry_dict(x) if x is not None else None for x in pair] for pair in
                                 service("co_install").create_entries(db_session, payload, actor_user_id=me)])

        out = [group(p) for p in (
            {**body, "together": "FIRST"}, {**body, "together": "FIRST"}, {**body, "together": "ALL", "amount": 20_002},
            {**body, "together": "ONE", "item_ref": "idx:1", "snapshot": {"item_name": "하프장", "item_units": "5"}},
            {**body, "together": "모름"}, {**body, "together": "ALL", "worker_name": "박삼"}, body, None)]
        entries = service("entries")
        void = [int(r.id) for r in db_session.query(InstallerPayEntry).filter(InstallerPayEntry.voided_at.is_(None))]
        for number, reason in ((void[0], ""), (void[0], "잘못"), (void[0], "또"), (9_999, "없음")):
            out.append(step(lambda n=number, r=reason: entries.entry_dict(
                entries.void_entry(db_session, n, reason=r, actor_user_id=me))))
        extra = {"kind": "EXTRA", "work_date": D, "worker_name": "김일", "amount": 5}
        out.append(step(lambda: entries.create_entry(db_session, extra, actor_user_id=me)[0].id))
        last = int(db_session.query(InstallerPayEntry).order_by(InstallerPayEntry.id.desc()).first().id)
        for swap in (last, last, 9_999, "글자"):
            out.append(step(lambda r=swap: plain([x.amount for x in entries.create_entry(
                db_session, {**extra, "amount": 7, "replaces": r}, actor_user_id=me)])))
        out.append(see(service))
        return out

    said = twice(monkeypatch, story)["답"]
    assert len(said[0]) == 2, "같이 시공한 분 줄이 함께 고쳐지지 않았다"
    assert "20002" in repr(said[-1])


# ── 거리 ─────────────────────────────────────────────────────────────────────


class Road:
    """길 찾기 대신 쓰는 것. 좌표(위도)마다 정한 답을 주고 부른 것을 적어 둔다."""

    def __init__(self, answers):
        self.answers, self.calls = answers, []

    def calculate_route(self, *points, **kw):
        self.calls.append([*points, kw])
        said = self.answers.get(points[2], {"status": "success", "distance_m": 85_460})
        if isinstance(said, Exception):
            raise said
        return said


ROADS = {36.01: {"status": "success", "distance_m": 0}, 36.02: {"status": "success", "distance_m": None},
         36.03: {"status": "success", "distance_m": True}, 36.04: {"status": "success", "distance_m": -1},
         36.05: {"status": "error", "failure_kind": "NO_ROUTE", "message": "길 없음" * 200},
         36.06: {"status": "error", "failure_kind": "TRANSIENT", "message": "바쁨"}, 36.07: {"status": "error"},
         36.08: ValueError("끊김"), 36.09: None}


def place(n: int, *, state="success", stored_hash=None, day="2027-02-15", **kw) -> int:
    from foms.services.geocode_helpers import compute_address_hash

    address = f"가짜시 거리로 {n}"
    number = order(f"거리손님{n}", item(), day=day, address=address, lat=36 + n / 100, lng=127.5, geocode_status=state,
                   address_hash=compute_address_hash(address) if stored_hash is None else stored_hash, **kw)
    db_session.query(OrderScheduleDate).filter_by(order_id=number).delete()
    db_session.add(OrderScheduleDate(order_id=number, kind="construction", date=day, source="test"))
    db_session.commit()
    return number


def known(number: int, status: str, origin="37.5,127", **kw) -> None:
    row = db_session.get(Order, number)
    db_session.add(InstallerPayDistance(origin_key=origin, address_hash=row.address_hash, status=status, attempts=1, **kw))
    db_session.commit()


def places(service) -> tuple:
    """처음 재는 곳 열 · 이미 아는 곳 여섯 · 잴 수 없는 곳 여섯."""
    dist = service("distance")
    key = dist.origin_key_for(37.5, 127.0)
    ids = [place(n) for n in range(1, 11)]
    for n, (status, kw) in enumerate((("OK", {"distance_m": 7_499}), ("MANUAL", {"manual_km": Decimal("12.5")}),
                                      ("ROUTE_FAIL", {"last_error": "길 없음"}), ("REFRESH", {"distance_m": 50_000}),
                                      ("RETRY", {"distance_m": 40_000, "last_error": "바쁨"}), ("MANUAL", {}), ("OK", {})), 11):
        ids.append(place(n))
        known(ids[-1], status, key, **kw)
    ids += [place(21, state="pending"), place(22, stored_hash="다른지문"), place(23, stored_hash=""),
            place(24, day="2027-01-31"), place(25, day="2027-04-01"), place(26, status="CANCELLED"), place(1)]
    return dist, key, ids


def test_distances_same(app, quiet, monkeypatch):
    """거리 읽기 · 잴 곳 고르기 · 밤 재기 · 바로 재기."""
    settings = {"origin": {"address": "가짜시 본사 1", "lat": 37.5, "lng": 127.0}}

    def clock(*ticks):
        left = list(ticks)
        return lambda: left.pop(0) if len(left) > 1 else left[0]

    def story(service):
        dist, key, ids = places(service)
        orders = db_session.query(Order).order_by(Order.id).all()
        out = {"열쇠": [answer(dist.origin_key_for, *p) for p in ((37.5, 127.0), (None, 127), ("글자", 1), (91, 1), (True, 2))],
               "본사": [answer(dist.origin_from_settings, s) for s in (settings, None, {}, {"origin": {"lat": 1}})],
               "읽기": answer(dist.read_distances, db_session, orders, key),
               "본사 없음": answer(dist.read_distances, db_session, orders, None),
               "잴 수 없는 것만": answer(dist.read_distances, db_session, orders[17:20], key),
               "달": [answer(dist.month_window, date(2027, m, 9)) for m in (1, 6, 11, 12)],
               "고르기": [answer(dist.pick_targets, db_session, key, TODAY, limit) for limit in (None, 3, 0, -1)],
               "빈 고르기": answer(dist.pick_targets, db_session, key, date(2030, 1, 1))}
        out["표"] = answer(dist.distance_dicts, dist.read_distances(db_session, orders, key))
        road = Road(ROADS)
        run = lambda **kw: answer(dist.run_nightly, db_session, settings=settings, converter=road, today=TODAY, now=NOW, **kw)  # noqa: E731
        out["밤"] = [answer(dist.run_nightly, db_session, settings={}), run(apply=False), run(max_per_night=2),
                    run(time_budget_seconds=5, clock=clock(0, 1, 6)), run(), run(), run(max_per_night=0)]
        out["부른 것"] = [plain(road.calls), stored((InstallerPayDistance,))]
        # 고른 뒤 다른 쪽이 먼저 채운 곳
        target = dist.MeasureTarget(orders[0].address_hash, 36.01, 127.5, orders[0].id, "NEW")
        out["먼저 채움"] = answer(dist.measure_target, db_session, target, origin_key=key, origin_lat=37.5, origin_lng=127.0,
                              converter=road, now=NOW)
        # 저장이 막힌 밤
        far = place(31)
        with monkeypatch.context() as broken:
            broken.setattr(db_session, "commit", boom(RuntimeError("저장 실패")))
            out["저장 실패"] = [run(), answer(dist.measure_now, db_session, [db_session.get(Order, far)], origin=(key, 37.5, 127.0),
                                      converter=road, now=NOW)]
        db_session.query(InstallerPayDistance).delete()
        db_session.commit()
        orders = db_session.query(Order).order_by(Order.id).all()
        now = lambda **kw: answer(dist.measure_now, db_session, orders, origin=(key, 37.5, 127.0), converter=Road(ROADS),  # noqa: E731
                                  now=NOW, **kw)
        out["바로"] = [now(limit=2), now(time_budget_seconds=5, clock=clock(0, 1, 1, 9)), now(), now(limit=0)]
        return out

    said = twice(monkeypatch, story)["답"]
    night = said["밤"][4]
    assert night["status"] == "done" and min(night["ok"], night["retry"], night["route_fail"]) > 0
    assert said["밤"][3]["status"] == "time_budget" and said["저장 실패"][0]["skipped"] > 0
    assert said["먼저 채움"] == "SKIPPED"
    assert {r["prev_distance_m"] for r in said["부른 것"][1]["installer_pay_distances"]} >= {50_000, 40_000}


def test_distance_race_same(quiet, monkeypatch):
    """재는 사이에 다른 일꾼이 같은 행을 먼저 넣으면 그쪽 값을 둔다."""
    def story(service):
        dist = service("distance")
        place(5)
        place(12)
        target = dist.MeasureTarget("지문", 36.5, 127.5, 1, "NEW")
        with monkeypatch.context() as raced:
            raced.setattr(dist, "FOMSAddressConverter", lambda: Road(ROADS))
            raced.setattr(db_session, "begin_nested", boom(IntegrityError("같은 행", {}, Exception())))
            said = answer(dist.measure_target, db_session, target, origin_key="k", origin_lat=37.5, origin_lng=127.0,
                          converter=Road({}), now=NOW)
            night = answer(dist.run_nightly, db_session, today=TODAY, now=NOW,
                           settings={"origin": {"address": "가짜시 본사 1", "lat": 37.5, "lng": 127.0}})
        db_session.rollback()
        return [said, night]

    said = twice(monkeypatch, story)["답"]
    assert said[0] == "SKIPPED" and said[1]["skipped"] == 2 and said[1]["measured"] == 0, said


# ── 기사님 폰 · 옛 명세서 글 ─────────────────────────────────────────────────


def _ln(name="붙박이장", amount=30_001, **kw) -> dict:
    return {"item_name": name, "amount": amount, "units": 3, "unit_price": 10_001, "order_id": 1, **kw}


#: 폰 화면이 그릴 수 있는 줄을 한 벌씩 담은 날들.
FULL_DAYS = [
    {"day": "2027-01-05", "units": 6, "units_filled": 5.5, "fill": 0, "lines": [
        _ln(co_workers=[{"worker": "이이"}, {"worker": ""}, "이상한 값"], item_units="6"), _ln("하프장", item_units=""),
        _ln("고친 것", overridden=True), _ln("자수 고친 것", units_overridden=True, item_units="7", co_workers=[{"worker": "박삼"}]),
        _ln("", units=None, order_id=None), _ln("절반", remake_half=True, unit_price=None), _ln("보류", None, order_id=None),
        _ln("확인", checks=["NO_WORKER"]), _ln("시공비 아님", None, counts_for_day=False), "이상한 값"]},
    # 채움: 한 집 · 여러 집 · 단가가 둘 · 하루 단위 · 채운 자수 없음 · 고친 채움
    {"day": "2027-01-06", "units": 3, "units_filled": 5, "units_floor": 5, "min_units": 5, "fill": 20_002, "lines": [_ln()]},
    {"day": "2027-01-07", "units": 6, "units_filled": 10, "units_floor": 10, "min_units": 5, "fill": 40_004,
     "lines": [_ln(), _ln(order_id=2)]},
    {"day": "2027-01-08", "units": 3, "units_filled": 5, "units_floor": 5, "fill": 20_002,
     "lines": [_ln(units=1), _ln(units=2, unit_price=9_999)]},
    {"day": "2027-01-09", "units": 3, "units_filled": 4.5, "min_units": 4.5, "fill": 15_001, "lines": [_ln()]},
    {"day": "2027-01-11", "units": 5, "units_filled": 5, "min_units": 5, "fill": 7, "lines": [_ln(units=5)]},
    {"day": "2027-01-12", "units": 3, "units_filled": 5, "units_floor": 5, "min_units": 5, "fill": 4_321,
     "fill_overridden": True, "lines": [_ln()]},
    {"day": "2027-01-13", "units": 0, "lines": [], "as_lines": [
        {"worker": "김일", "amount": 7_001, "order_id": 9, "as_content": " 문 닫힘 "}, {"worker": "김일", "amount": 7_001, "absent": True},
        {"worker": "", "amount": 7_001}, {"worker": "김일", "amount": None, "order_id": 10},
        {"worker": "김일", "amount": 7_001, "checks": ["AS_BILLING"]}, "이상한 값"],
     "remake_lines": [{"decided": True, "amount": 33_333, "items": ["붙박이장", "", "하프장"], "order_id": 4},
                      {"decided": True, "amount": 0, "items": []}, {"decided": False, "amount": 5, "order_id": 4}, "이상한 값"]},
    {"day": "2027-01-14", "units": 0, "lines": [], "freight": 12_345, "far_km": 61, "extras": [
        {"amount": 700, "order_id": 2}, {"amount": 0}, {"amount": -300}, "이상한 값"],
     "manuals": [{"item_name": "직접 넣은 것", "work": 9_999, "units": "1.25", "order_id": 5, "freight": 2_001},
                      {"item_name": "", "work": 1, "units": 0}]},
    {"day": "2027-01-15", "units": 0, "lines": [], "freight": 5_005, "units_filled": "글자"},
    {"day": "2027-01-16", "lines": []}, {"lines": [_ln()]}, "이상한 값", {"day": "언젠가", "lines": [_ln(amount="글자")]},
]


def person(**kw) -> dict:
    return {"worker": "김일", "worker_key": "김일", "construction": 300_003, "extras": 400, "freight": 17_350,
            "adjustment": -5_000, "total": 312_753, "units_filled": 41.25, "tax_type": "WITHHOLD_3_3", "pay": 302_433,
            "tax": {"gross": 312_753, "tax_income": 9_382, "tax_local": 938, "vat": 31_275, "net": 302_433}, "days": FULL_DAYS,
            "adjustments": [
                {"amount": -9_000, "source_month": "2026-12", "order_id": 3, "before": 10, "after": 5, "kind": "item",
                 "item_name": "붙박이장"},
                {"amount": 4_000, "source_month": "", "kind": "as"}, {"amount": 0}, "이상한 값", {"amount": 1, "kind": "모름"},
                {"amount": -1_000, "source_month": "2026-12", "kind": "carry"}, {"amount": -2, "kind": "carry", "source_month": "x"},
                {"amount": 3, "source_month": "2026-13", "kind": "day", "before": 1}], **kw}


ADVANCED = {"advances": [{"date": "2027-01-08", "amount": 50_000, "memo": "비밀 메모"}, {"date": "언제", "amount": 1},
                         {"amount": 0}, "이상한 값"], "advance_carry_in": 7_000, "advance_carry_out": 3_000,
            "pay_after_advance": 245_432}
ONE_FLOOR = {"days": [FULL_DAYS[1], FULL_DAYS[2]]}
PEOPLE = {
    "3.3%": person(), "부가세": person(tax_type="VAT_10", **ADVANCED), "세금 없음": person(tax_type="NONE", pay=None),
    "모르는 세금": person(tax_type="모름", tax=None), "가불": person(**ADVANCED, checked=True), "낡은 확인": person(
        checked=True, check_stale=True, **{**ADVANCED, "pay_after_advance": None}),
    "0원": person(total=0, pay=0, tax={}), "빼기": person(total=-5_000, pay=-5_000), "한 가지 채움": person(**ONE_FLOOR),
    "빈 달": person(days=[], units_filled=None, adjustments=None, construction=0, freight=0, extras=0, adjustment=0),
    "이름 열쇠": person(worker_key="다른 열쇠", worker="김하나"), "남": person(worker_key="이이", worker="이이")}


def live(one: dict) -> dict:
    """마감 전 셈에는 이상한 날이 섞이지 않는다(굳은 사본만 걸러 읽는다)."""
    return {**copy.deepcopy(one), "days": [copy.deepcopy(d) for d in one.get("days") or [] if isinstance(d, dict)]}


def phone(service, user_id, month, *, name="김일", ask=None, today=TODAY, **kw):
    """폰 화면이 부르는 차례 그대로 화면 자료 한 벌을 만든다."""
    view = service("phone_view")
    keys = view.linked_keys(db_session, name)
    row = view.my_statement(db_session, user_id, month, keys)
    closed = row is not None or service("statements").is_month_closed(db_session, month)
    return answer(view.build, db_session, user_id=user_id, keys=keys, month=month, this_month=today.strftime("%Y-%m"),
                  months=view.my_months(db_session, user_id, keys), row=row, month_closed=closed, ask=ask, today=today,
                  link=lambda m: f"/달/{m}", **kw)


def asked(user_id, month="2027-01", at=datetime(2027, 2, 9, 5, 2), **kw) -> int:
    row = InstallerPayInquiry(**{"month": month, "worker_key": "김일", "user_id": user_id, "line_ref": {}, "reason": "OTHER",
                                 "message": "확인해 주세요", "status": "OPEN", "created_at": at, **kw})
    db_session.add(row)
    db_session.commit()
    return int(row.id)


def statement(user_id, month="2027-01", name="김일", lines=None, **kw) -> int:
    row = InstallerPayStatement(**{"month": month, "worker_key": name, "worker_name": name, "user_id": user_id, "status": "CLOSED",
                                   "closed_at": datetime(2027, 1, 31, 16), "gross": 312_753, "tax_income": 9_382,
                                   "tax_local": 938, "vat": 0, "net": 302_433, "tax_type": "WITHHOLD_3_3",
                                   "lines": person() if lines is None else lines, **kw})
    db_session.add(row)
    db_session.commit()
    return int(row.id)


def test_phone_live_month_same(quiet, monkeypatch):
    """마감 전 달의 폰 화면 — 줄 종류 · 세금 · 가불 · 문의 · 공개 수준마다."""
    def story(service):
        me, other = user("김일", "STAFF", "CONSTRUCTION"), user("이이", "STAFF", "CONSTRUCTION")
        crew = [{"name": "김일", "aliases": ["김하나"], "tax_type": "WITHHOLD_3_3", "user_id": me},
                {"name": "이이", "aliases": [], "tax_type": "NONE", "user_id": other}]
        ref = {"day": "2027-01-05", "kind": "item", "order_id": 1, "item_name": "붙박이장"}
        asks = [asked(me, line_ref=ref), asked(me, line_ref=ref, status="DONE", answer="고쳤습니다", at=datetime(2027, 2, 10, 0, 30),
                                              answered_at=datetime(2027, 2, 10, 1)),
                asked(me, reason="MISSING_DAY"), asked(me, line_ref={**ref, "order_id": ""}), asked(other, line_ref=ref),
                asked(me, line_ref={"day": "2027-01-28", "kind": "item"}, reason="UNITS")]
        out = {}
        for level, extra in (("all", {"office_phone": "02-000-0000", "pay_day": 10}), ("basic", {}), ("hidden", {})):
            save_settings(service, workers=crew, phone_level=level, **extra)
            for label, one in (*PEOPLE.items(), ("다시", PEOPLE["3.3%"])):   # 끝에 남는 것은 줄이 있는 사람
                for home in (old, new):
                    monkeypatch.setattr(home("live_cache"), "month",
                                        lambda _db, _m, p=one: {"people": [live(p), {"worker": "이이", "worker_key": "이이"}]})
                out[level, label] = phone(service, me, "2027-01")
            for number in (*asks, 999, "글자", ""):
                out[level, "문의", number] = phone(service, me, "2027-01", ask=str(number))
        out["이번 달"] = phone(service, me, "2027-02")
        out["남의 눈"] = phone(service, other, "2027-01", name="이이")
        out["안 붙음"] = [phone(service, me, "2027-01", name=None), phone(service, me, "2027-01", unlinked=True)]
        out["막음"] = answer(service("phone_view").hidden_view)
        out["옛 이름"] = sorted(service("phone_view").linked_keys(db_session, "김일"))
        return out

    said = twice(monkeypatch, story)["답"]
    full = repr(said["all", "3.3%"])
    for word in ("÷ 2명", "재시공이라 절반", "2집이", "한 집 5자가 안 돼서", "하루 4.5자가 안 돼서", "모자란 만큼",
                 "문 닫힘", "재시공 · 붙박이장, 하프장", "직접 넣은 것", "가장 먼 곳 61km", "소득세 3%", "확인 중"):
        assert word in full, word
    assert said["all", "3.3%"]["state"] == "live" and said["all", "남"]["state"] == "empty"
    assert said["all", "가불"]["hero"]["badge"]["kind"] == "check" and said["all", "낡은 확인"]["hero"]["badge"]["kind"] == "wait"
    assert "비밀 메모" not in repr(said) and "소득세" not in repr(said["basic", "3.3%"])
    assert said["all", "문의", 5]["focus_ask"] is None and said["all", "문의", 1]["days"][0]["key"] == "2027-01-05"
    assert said["안 붙음"][1]["state"] == "unlinked"


def test_phone_closed_month_same(quiet, monkeypatch):
    """마감한 달의 폰 화면과 옛 명세서 글 — 굳은 값 그대로 · 지난 달 목록 · 이름을 바꾼 기사님."""
    def story(service):
        me, other = user("김일", "STAFF", "CONSTRUCTION"), user("이이", "STAFF", "CONSTRUCTION")
        save_settings(service, phone_level="all", workers=[{"name": "김일", "aliases": ["김하나"], "tax_type": "NONE", "user_id": me}])
        paid = {"status": "PAID", "paid_at": datetime(2027, 2, 5, 16)}
        statement(me)
        statement(me, "2026-12", "김하나", **paid, tax_type="VAT_10", vat=31_275, lines=person(**ADVANCED))
        statement(me, "2026-11", tax_type="NONE", lines=person(**ONE_FLOOR), closed_at=None)
        statement(me, "2026-10", tax_type="모름", gross=0, net=0, lines="이상한 값")
        statement(me, "2026-09", gross=-5_000, net=-5_000, lines={"days": ["이상한 값", {"lines": []}, FULL_DAYS[5]]}, **paid)
        statement(me, "2026-08", status="PAID", lines={})
        statement(me, "2026-07")
        statement(me, "2026-06", "다른분")
        statement(me, "2026-05", status="OPEN")
        statement(other, "2026-04", "이이")
        months = [f"2026-{m:02d}" for m in range(3, 13)] + ["2027-01", "2027-02"]
        out = {m: [phone(service, me, m), phone(service, me, m, name=None), phone(service, other, m, name="이이")] for m in months}
        out["달들"] = [answer(service("phone_view").my_months, db_session, u, k) for u in (me, other) for k in (
            None, frozenset({"김일"}))]
        words = importlib.import_module("foms.web.installer_pay") if service is old else service("statement_words")
        rows = db_session.query(InstallerPayStatement).order_by(InstallerPayStatement.id).all()
        out["옛 명세서"] = [answer(words._statement_view, r) for r in rows]
        return out

    said = twice(monkeypatch, story)["답"]
    assert said["2027-01"][0]["state"] == "closed" and said["2026-12"][0]["hero"]["badge"]["kind"] == "paid"
    assert said["2026-06"][0]["state"] == "empty" and said["2026-04"][0]["state"] == "empty"
    assert len(said["달들"][0]) == 6 and "모자란 5,000원" in repr(said["옛 명세서"])


# ── 설정 ─────────────────────────────────────────────────────────────────────


def _w(name="김일", **kw) -> dict:
    return {"name": name, "aliases": [], "tax_type": "NONE", **kw}


SETTINGS_CASES = {
    "목록 아님": {"workers": "김일"}, "칸 없음": {"workers": None}, "줄이 글": {"workers": ["김일"]}, "이름 없음": {"workers": [_w(" ")]},
    "긴 이름": {"workers": [_w("가" * 200)]}, "별명이 글": {"workers": [_w(aliases="하나")]},
    "별명 거르기": {"workers": [_w(aliases=["김일", "하나", " 하나 ", "", None])]},
    "긴 별명": {"workers": [_w(aliases=["나" * 200])]},
    "다른 분과 같은 별명": {"workers": [_w(), _w("이이", aliases=["김일"])]},
    "뒤에 온 같은 이름": {"workers": [_w(aliases=["이이"]), _w("이이")]}, "두 번": {"workers": [_w(), _w("김 일")]},
    "세금 소문자": {"workers": [_w(tax_type="vat_10")]}, "세금 빈칸": {"workers": [_w(tax_type=None)]},
    "세금 모름": {"workers": [_w(tax_type="모름")]}, "계정 글자": {"workers": [_w(user_id="글자")]},
    "계정 숫자 글": {"workers": [_w(user_id="2")]}, "계정 빈칸": {"workers": [_w(user_id="")]}, "계정 참": {"workers": [_w(user_id=True)]},
    "없는 계정": {"workers": [_w(user_id=999)]}, "계정 두 번": {"workers": [_w(user_id=2), _w("이이", user_id=2)]},
    "시공팀 아님": {"workers": [_w(user_id=3)]}, "전부터 붙은 계정": {"workers": [_w("전부터", user_id=3)]},
    "꺼진 계정": {"workers": [_w(user_id=4)]}, "협력사 계정": {"workers": [_w(user_id=5)]},
    "본사 글": {"origin": "글"}, "본사 틀림": {"origin": {"lat": "x", "lng": 1, "address": "가"}},
    "본사 비움": {"origin": None}, "지급일": {"pay_day": 40}, "전화": {"office_phone": "글자"}, "수준": {"phone_level": "모름"}}
#: 단가표 판 하나를 바꿔 넣는 것들.
VERSION_CASES = [
    {"effective_date": "2026-13-01"}, {"min_day_units": "4.5"}, {"min_day_units": 0}, {"min_day_units": True}, {"min_day_units": "글"},
    {"min_day_units": ""}, {"min_day_units": 21}, {"min_day_units": 1.3}, {"rates": "글"}, {"rates": None}, {"rates": {"장": "1,000"}},
    {"rates": {"장": 1.5}}, {"rates": {"장": 2.0}}, {"rates": {"장": -1}}, {"rates": {"장": True}}, {"rates": {"장": [1]}},
    {"rates": {"장": 10**12}}, {"rates": {"장": 1, " 장 ": 2}}, {"extras": "글"}, {"extras": None}, {"extras": ["글"]},
    {"extras": [{"key": "a", "label": "가", "free_amount": True}, {"key": "a", "label": "나", "unit_price": 1}]},
    {"extras": [{"key": "a", "label": "가", "unit_price": 1, "unit": "나" * 99}]}, {"as_items": "글"}, {"as_items": None}, {"as_items": [5]},
    {"as_items": [{"key": "a", "label": "가", "amount": 1}, {"key": "a", "label": "나", "amount": 1}]}, {"freight": "글"},
    {"freight": {"free_km": "글"}}, {"freight": {"base": -5}}, {"freight": None}, {}]
RULE_CASES = {
    "판이 글": {"price_versions": "글"}, "판 줄이 글": {"price_versions": ["글"]}, "판 없음": {"price_versions": None},
    "같은 날 판": {"price_versions": [CONFIG["price_versions"][0]] * 2}, "규칙이 글": {"category_rules": "글"},
    "규칙 줄이 글": {"category_rules": ["글"]}, "규칙 두 번": {"category_rules": [{"contains": "장", "category": "가"}] * 2},
    "규칙 빈칸": {"category_rules": [{"contains": "-", "category": "가"}]}, "높이가 글": {"height_rules": "글"},
    "높이 줄이 글": {"height_rules": ["글"]}, **{f"높이 {n}": {"height_rules": rows} for n, rows in enumerate((
        [{"from": "가", "to": "나", "max_height": "900"}], [{"from": "가", "to": "나", "max_height": 0}],
        [{"from": "가", "to": "가", "max_height": 9}], [{"from": "가", "to": "나", "max_height": 9}] * 2))}}
REGION_CASES = [None, "글", ["글"], [{"region": ""}], [{"region": "가짜도", "amount": 1_000}, {"region": "가짜도", "amount": 2_000}],
                [{"region": f"가짜{n}", "amount": n} for n in range(60)], [{"region": "가짜시", "amount": "1,500"}],
                [{"region": "가짜시", "amount": -1}], [{"region": "가짜시", "amount": "글"}], [{"name": "가짜시", "amount": 5}]]


def test_settings_same(quiet, monkeypatch):
    """설정 저장 — 기사님 줄 · 지방 운임 줄 · 거절 글 · 낡은 창."""
    def story(service):
        user()
        user("시공", "STAFF", "CONSTRUCTION")
        user("영업", "STAFF", "SALES")
        gone = user("꺼짐", "STAFF", "CONSTRUCTION")
        db_session.get(User, gone).is_active = False
        db_session.commit()
        partner_user()
        settings = service("settings")
        db_session.add(SystemSetting(setting_key="installer_pay_settings", setting_value={"version": 3, "workers": [
            _w("전부터", user_id=3)]}))
        db_session.commit()
        out = {"처음": answer(settings.load_settings, db_session)}
        base = config()
        cases = {**SETTINGS_CASES, **{f"지방 {n}": {"workers": [_w(freight_regions=rows)]} for n, rows in enumerate(REGION_CASES)},
                 **RULE_CASES, **{f"판 {n}": {"price_versions": [{**base["price_versions"][0], **over}]}
                                  for n, over in enumerate(VERSION_CASES)}}
        version = settings.load_settings(db_session)[0]
        for label, over in cases.items():
            body = {**base, **over}
            out[label] = [answer(settings.normalize_settings, db_session, copy.deepcopy(body)),
                          step(settings.save_settings, db_session, body, base_version=version, actor_user_id=1)]
            if not (isinstance(out[label][1], dict) and "오류" in out[label][1]):
                version = settings.load_settings(db_session)[0]
        for old_version in (0, 1, None, "글", True):
            out["낡은 창", str(old_version)] = step(settings.save_settings, db_session, base, base_version=old_version, actor_user_id=1)
        for body in (None, "글", {}):
            out["본문", str(body)] = step(settings.save_settings, db_session, body, base_version=version, actor_user_id=1)
        out["끝"] = answer(settings.load_settings, db_session)
        return out

    said = twice(monkeypatch, story)["답"]
    good = [k for k, v in said.items() if isinstance(v, list) and "오류" not in repr(v[1])]
    bad = [k for k, v in said.items() if isinstance(v, list) and "오류" in repr(v[1])]
    assert len(good) > 8 and len(bad) > 12, (good, bad)


# ── 문의 ─────────────────────────────────────────────────────────────────────


REFS = (None, "글", {}, {"day": 5}, {"day": "2027-1-5"}, {"day": "2026-12-05"}, {"day": "", "kind": ""}, {"day": "2027-01-05"},
        {"kind": "모름"}, {"kind": "item"}, {"order_id": True}, {"order_id": [1]}, {"order_id": "7", "amount": 1.9}, {"order_id": "글"},
        {"amount": ""}, {"amount": "1,000"}, {"item_ref": " " + "가" * 200, "item_name": "나" * 200}, {"item_ref": "", "item_name": 5},
        {"day": "2027-01-05", "kind": "item", "order_id": 3, "item_ref": "idx:0", "item_name": "장", "amount": 5, "몰래": "x"})


def test_inquiries_same(quiet, monkeypatch):
    """문의 받기 · 거르기 · 답하기 · 목록과 알림."""
    from foms.services.notifications import installer_pay_inquiry_notice as old_notice

    def story(service):
        desk = user()
        user("회계둘", "STAFF", "ACCOUNTING")
        me, other = user("김일", "STAFF", "CONSTRUCTION"), user("이이", "STAFF", "CONSTRUCTION")
        loose = user("안붙음", "STAFF", "CONSTRUCTION")
        crew = [_w(user_id=me), _w("이이", user_id=other)]
        save_settings(service, workers=crew, phone_level="all")
        api = service("inquiries")
        out = {"거르기": [answer(api.clean_line_ref, raw, "2027-01") for raw in REFS]}
        def make(who, **kw):
            return step(lambda: api.inquiry_view(api.create_inquiry(db_session, **{
                "user": db_session.get(User, who), "month": "2027-01", "line_ref": REFS[-1], "reason": "UNITS",
                "message": " 자수요 ", **kw})))
        out["만들기"] = [make(me), make(me, reason="MISSING_DAY", line_ref={}, message=""), make(other), make(loose), make(me, month="2027-1"),
                      make(me, reason="없음"), make(me, message="가" * 501), make(me, line_ref=None), make(me, line_ref=REFS[7])]
        def reply(number, text):
            return step(lambda: api.inquiry_view(api.answer_inquiry(
                db_session, inquiry_id=number, actor=db_session.get(User, desk), answer=text), for_accounting=True))
        out["답"] = [reply(1, " "), reply(1, "가" * 1001), reply(99, "답"), reply(1, " 고쳤습니다 "), reply(1, "또")]
        out["목록"] = [answer(api.list_mine, db_session, user_id=u, month=m) for u in (me, other, loose) for m in ("2027-01", M)]
        out["달"] = [answer(api.list_month, db_session, month="2027-01", worker=w) for w in (None, "김일", "없는분")]
        out["이름"] = [answer(api.linked_worker_name, db_session, u) for u in (me, loose)]
        notice = old_notice if service is old else service("inquiry_notice")
        rows = db_session.query(InstallerPayInquiry).order_by(InstallerPayInquiry.id).all()
        out["알림"] = [notice.notify_inquiry_created(db_session, r) for r in rows]
        out["답 알림"] = [
            notice.notify_inquiry_answered(db_session, rows[0]), notice.notify_inquiry_answered(db_session, rows[0], desk),
            notice.notify_inquiry_created(db_session, rows[0], other),
            notice.notify_inquiry_answered(db_session, SimpleNamespace(id=1, user_id=None)),
            notice.notify_inquiry_created(db_session, SimpleNamespace(id=1)), notice.notify_inquiry_answered(
                db_session, SimpleNamespace(id=1, user_id=me)),
            notice.notify_inquiry_created(db_session, SimpleNamespace(id=5, user_id=None, worker_key="떠난분", line_ref={}, reason="없음",
                                                                      message="", month="2027-01"))]
        save_settings(service, workers=crew, phone_level="hidden")
        out["막은 뒤"] = notice.notify_inquiry_answered(db_session, rows[0], desk)
        db_session.query(User).filter(User.id.in_([desk, 2])).update({"is_active": False})
        db_session.commit()
        out["받을 사람 없음"] = notice.notify_inquiry_created(db_session, rows[0])
        return out

    seen = twice(monkeypatch, story, sent=quiet)
    said = seen["답"]
    assert said["알림"][0] > 0 and said["답 알림"][0] > 0 and said["막은 뒤"] == 0 and said["받을 사람 없음"] == 0
    assert seen["밖으로"] and seen["저장"]["notifications"]
    assert said["답"][3]["status"] == "DONE" and said["답"][4]["번호"] == 409


# ── 작은 셈 ──────────────────────────────────────────────────────────────────


def test_small_rules_same():
    """규격 읽기 · 시공자가 바뀌었나 · 기억한 거리 쓰기 · 하루 최소 자수 · 모르는 지급 방식."""
    prior = {"before": ["김일"]}
    items = [None, {}, {"spec_height": "2,300"}, {"spec_height": True}, {"spec_width": 1200.4}, {"spec_width": "글"}] + [
        {f"spec_{side}": 5, "spec_rows": rows} for side in ("height", "width") for rows in (
            "글", [], ["글"], [{f"spec_{side}": "2300"}, {side[0]: 2400}], [{f"spec_{side}": ""}, {side[0]: "1710 + 4060"}],
            [{side[0]: 900}, {side[0]: "900"}], [{f"spec_{side}": -3}], [{f"spec_{side}": float("inf")}])]
    changes = [None, {}, {"as_lifecycle": "글"}, {"as_lifecycle": {"cycles": "글"}}] + [
        {"items": [{"uid": "u1", "product_name": "장"}],
         "shipment": {"construction_workers": now, "item_workers": {"u1": ["김일"]}}, "as_lifecycle": {"cycles": cycles}}
        for now in (["김일"], [" 김일 "], ["이이"], []) for cycles in (
            ["글", {}, {"pre_register": {}}], [{"pre_register": {"construction_workers": {"before": []}}}],
            [{"pre_register": {"construction_workers": prior}}],
            [{"pre_register": {"construction_workers": prior, "item_workers": {"before": {}}}}],
            [{"pre_register": {"construction_workers": prior, "item_workers": {"before": {"u1": ["김일"]}}}}],
            [{"pre_register": {"construction_workers": prior, "item_workers": {"before": {"u1": ["박삼"]}}}}])]
    said = []
    for home in (old, new):
        read, days = home("order_input"), home("days")
        said.append([
            [answer(read.item_height_mm, one) for one in items], [answer(read.item_width_mm, one) for one in items],
            [answer(read.as_workers_changed, one) for one in changes],
            [answer(days.usable_distance_m, current_hash=a, stored_hash=b, geocode_status=c, remembered_m=d)
             for a, b, c, d in (("가", "가", "success", 5), ("가", "나", "success", 5), ("", "", "success", 5),
                                ("가", "가", "pending", 5), ("가", "가", None, 5), ("가", "가", "success", None))],
            [answer(days.day_min_units, {"price_versions": [{"effective_date": "2026-01-01", "min_day_units": v}]}, D)
             for v in (None, "", True, "4.5", 4.5, 0, -1, "글", "1/0")], answer(days.day_min_units, None, D),
            answer(days.tax_breakdown, 1_000, "모름"),
            [answer(days.tax_breakdown, gross, tax) for gross in (0, -5, 9, 333, 3_334, 12_345, 100_009, 7_777_777)
             for tax in ("WITHHOLD_3_3", "VAT_10", "NONE")]])
    assert not gaps(*said)[:8]
    assert set(said[0][2]) == {True, False} and "오류" in repr(said[0][6]), said[0][2]


# ── 주소 ─────────────────────────────────────────────────────────────────────


@contextmanager
def broken_commit(error):
    """저장하는 순간에 ``error`` 가 나게 한다."""
    fail = boom(error)
    event.listen(Session, "before_commit", fail)
    try:
        yield
    finally:
        event.remove(Session, "before_commit", fail)


def web(app, who=None):
    """``who`` 로 로그인한 창. 부르면 (번호, 답)을 준다 — 화면은 글, 파일은 속 글까지."""
    client = app.test_client()
    if who:
        login_user(client, db_session.get(User, who))

    def ask(path, body=None, method=None, base="/api/installer-pay", **kw):
        said = client.open(base + path, method=method or ("GET" if body is None else "POST"), json=body, **kw)
        if said.is_json:
            data = said.get_json()
            if isinstance(data.get("error"), dict):
                data["error"].pop("request_id", None)
            return said.status_code, data
        if said.mimetype.endswith("sheet"):
            return said.status_code, said.headers["Content-Disposition"], said.headers["Cache-Control"], sheet_text(said.data)
        return said.status_code, said.get_data(as_text=True)
    return ask


#: 회계 쪽 읽기 주소와, 거절되는 물음.
READS = ("/month?month=2026-12", "/month?month=2026-12&worker=김일", "/month?month=2026-12&day=2026-12-03", "/month", "/month?month=2026-13",
         "/month?month=2026-12&status=done", "/month?month=2026-12&status=notdone", "/month?month=2026-12&status=x", "/month?day=2026-12-03",
         "/month?day=12-03", "/issues?month=2026-12", "/issues", "/issues?month=x", "/year?year=2026", "/year", "/year?year=26",
         "/closings/preview?month=2026-12", "/closings/preview?month=x", "/export?month=2026-12", "/export?month=2026-12&worker=김일",
         "/export?month=2026-12&worker=없는분", "/export?month=x", "/settings", "/inquiries?month=2026-12", "/inquiries?month=x", "/inquiries",
         "/manual-lines/order/1", "/manual-lines/order/999")


def test_accounting_addresses_same(app, quiet, monkeypatch):
    """회계가 부르는 읽기 주소의 답과, 줄 하나를 넣고 지우는 주소의 답 · 남긴 기록."""
    def story(service):
        ids = plant_month(service)
        for n, name in enumerate(("김일", "이이", "김하나", "빈번호")):
            db_session.add(InstallationWorker(
                external_worker_id=f"w{n}", display_name=name, phone="" if name == "빈번호" else f"010-0000-000{n}",
                is_active=name != "이이"))
        db_session.commit()
        ask = web(app, 1)
        out = {path: ask(path) for path in READS}
        out["운임 미리"] = [ask("/settings/freight-preview", body) for body in (
            {}, {"km": "글"}, {"km": -1}, {"km": 10_001}, {"km": "84.5"}, {"km": 84.4, "rule": None}, {"km": 5, "rule": "글"},
            {"km": 85, "rule": CONFIG.get("freight") or {}}, {"km": 85, "rule": {"base": "글"}}, {"km": 85, "rule": {"base": -1}}, [1])]
        entry = {"work_date": D, "worker_name": "김일", "kind": "EXTRA", "extra_key": "etc", "amount": 1_234}
        out["입력"] = [ask("/entries", b) for b in (entry, {}, [1], {**entry, "amount": "글"}, {**entry, "replaces": 1})]
        out["입력 지움"] = [ask(f"/entries/{n}/void", b) for n, b in ((2, {"reason": "잘못 넣음"}), (2, {"reason": "또"}), (3, {}), (999, {"reason": "없음"}))]
        manual = {"work_date": D, "worker_name": "김일", "item_name": "직접 넣은 것", "work_amount": 9_999, "units": "1.25",
                  "freight_amount": 501, "order_id": ids.two}
        out["직접"] = [ask("/manual-lines", b) for b in (manual, {}, {**manual, "work_amount": -1}, {**manual, "work_amount": "글"}, manual)]
        made = out["직접"][0][1]["data"]["line"]["id"]
        out["직접 고침"] = [ask("/manual-lines", {**manual, "work_amount": 8_888, "replaces": n}) for n in (made, made, 999)]
        out["직접 지움"] = [ask(f"/manual-lines/{n}/void", {}) for n in (made + 1, made + 1, 999)]
        tick = {"work_date": D, "worker_name": "김일", "order_id": ids.two, "item_ref": "idx:0", "kind": "item"}
        out["체크"] = [ask("/ticks", b) for b in (tick, {}, {**tick, "item_ref": "idx:9"}, tick)]
        out["체크 든 달"] = ask("/month?month=2026-12")
        out["체크 풀기"] = [ask(f"/ticks/{n}/void", {}) for n in range(made, made + 6)]
        with broken_commit(SQLAlchemyError("끊김")):
            out["끊김"] = [ask(p, b) for p, b in (
                ("/entries", {**entry, "amount": 4_321}), ("/manual-lines", {**manual, "units": 3}), ("/ticks", tick),
                (f"/entries/{out['입력'][0][1]['data']['entry']['id']}/void", {"reason": "잘못"}))]
        out["표시"] = [ask("/checks", b, "PUT") for b in ({}, {"month": M, "worker": "김일", "checked": True},
                                                       {"month": M, "worker": "없는분", "checked": True})]
        out["마감"] = [ask("/closings", {"month": M}), ask("/closings", {"month": "x"})]
        return out

    said = twice(monkeypatch, story)["답"]
    assert said[READS[0]][1]["data"]["people"] and said[READS[18]][0] == 200 and "김일" in repr(said[READS[18]][3])
    assert said["입력"][0][0] == 201 and said["직접"][0][0] == 201 and said["직접 고침"][0][0] == 201 and said["직접 지움"][0][0] == 200
    assert said["체크"][0][0] == 201, said["체크"]
    assert [one[0] for one in said["끊김"]] == [500] * 4


def test_distance_addresses_same(app, quiet, monkeypatch):
    """거리 다시 재기 · 직접 적기 · 설정 저장(본사 좌표 찾기까지)."""
    roads: list[Road] = []

    def story(service):
        page = service.page
        user()
        roads.append(Road(ROADS))
        monkeypatch.setattr(page, "_route_converter", lambda: roads[-1])
        ask = web(app, 1)
        out = {"거절": [ask("/distances/refresh", {"order_ids": x}) for x in (None, [], "1", [True], ["글"], [1] * 201, [-1])]}
        out["본사 없음"] = [ask("/distances/refresh", {"order_ids": [1]}), ask("/distances/manual", {"order_id": 1, "km": 3, "reason": "실측"})]
        finds = iter([(37.5, 127.0), (None, None), (37.5, None), RuntimeError("열쇠 없음"), (37.5, 127.0)])

        def geocode(address):
            said = next(finds)
            if isinstance(said, Exception):
                raise said
            return said
        monkeypatch.setattr(page, "_geocode", geocode)
        bodies = [{"origin": {"address": " 가짜시 본사 1 ", "lat": None, "lng": ""}}] * 4 + [
            {"origin": {"address": "가짜시 본사 2", "lat": 37.5, "lng": 127.0}}, {"origin": {"address": " "}}, {"origin": "글"}]
        out["설정"] = [ask("/settings", {"base_version": v, "settings": {**config(), **b}}, "PUT") for v, b in zip((0, 1, 1, 1, 1, 0, 0), bodies)]
        out["설정 거절"] = [ask("/settings", b, "PUT") for b in ([1], {}, {"settings": "글"}, {"version": 2, "settings": {**config(), "workers": "글"}})]
        with broken_commit(SQLAlchemyError("끊김")):
            out["설정 끊김"] = ask("/settings", {"base_version": 2, "settings": config()}, "PUT")
        with broken_commit(IntegrityError("겹침", {}, Exception("겹침"))):
            out["설정 겹침"] = ask("/settings", {"base_version": 2, "settings": config()}, "PUT")
        _dist, _key, ids = places(service)
        out["다시"] = [ask("/distances/refresh", {"order_ids": x}) for x in ([*ids, 999, str(ids[0])], [999], [ids[11]], ids[10:14], [ids[0]] * 200)]
        with broken_commit(SQLAlchemyError("끊김")):
            out["다시 끊김"] = ask("/distances/refresh", {"order_ids": ids[:2]})
        monkeypatch.setattr(page, "_route_converter", boom(RuntimeError("열쇠 없음")))
        out["다시 재지 못함"] = ask("/distances/refresh", {"order_ids": ids[:3]})
        good = {"order_id": ids[0], "km": "12.34", "reason": " 실측 "}
        out["직접"] = [ask("/distances/manual", b) for b in (good, {**good, "km": 20}, {**good, "km": -1}, {**good, "km": "글"}, {**good, "reason": ""},
                                                           {**good, "order_id": 999}, {**good, "order_id": None}, {**good, "order_id": ids[18]}, [1])]
        with broken_commit(SQLAlchemyError("끊김")):
            out["직접 끊김"] = ask("/distances/manual", good)
        out["부른 길"] = roads[-1].calls
        return out

    from foms.api.installer_pay import settings_api
    from foms.areas.crew_pay.routes import settings as new_page
    old.page, new.page = settings_api, new_page
    said = twice(monkeypatch, story)["답"]
    assert {one[0] for one in said["거절"]} == {400} and [one[0] for one in said["설정"]][:2] == [200, 400]
    first = said["다시"][0][1]["data"]
    assert first["refreshed"] and first["not_measured_yet"] and first["skipped"] and all(first["measured"].values()), first
    assert said["다시 재지 못함"][1]["data"]["measured"]["ok"] == [] and said["부른 길"]
    assert said["직접"][0][0] == 200 and said["직접"][1][1]["data"]["previous_km"] is not None


def same_assets(answered):
    """화면이 싣는 스크립트와 꾸밈의 이름을 옛것으로 맞춘다. 나머지는 글자 그대로 견준다."""
    code, text = answered
    if isinstance(text, str):
        for new_name, old_name in (("dist/crew-pay-my.js", "js/installer_pay/my-statement.js"),
                                   ("dist/crew-pay-my.css", "css/contexts/installer_pay/my-statement.css")):
            text = re.sub(rf"/static/(?:{re.escape(new_name)}|{re.escape(old_name)})\?v=\w+", f"/static/{old_name}", text)
    return code, text


def test_my_addresses_same(app, quiet, monkeypatch):
    """기사님이 부르는 주소 — 내 시공비 화면 · 문의 · 시공 홈 칸, 회계의 답과 알림."""
    notices = "foms.services.notifications.installer_pay_inquiry_notice"

    def story(service):
        freeze(monkeypatch)
        plant_month(service)
        me, other, loose, boss = (user("김일", "STAFF", "CONSTRUCTION"), user("이이", "STAFF", "CONSTRUCTION"),
                                  user("안붙음", "STAFF", "CONSTRUCTION"), partner_user())
        waiting = user("에이", "STAFF", "CONSTRUCTION", as_installer=True)
        crew = [{"name": "김일", "aliases": ["김하나"], "tax_type": "WITHHOLD_3_3", "user_id": me}, _w("이이", user_id=other),
                _w("최에이", user_id=waiting)]
        save_settings(service, workers=crew, phone_level="all", pay_day=10)
        freeze(monkeypatch, date(2026, 12, 20), datetime(2026, 12, 20, 1, 2, 3))
        mine, nobody = web(app, me), web(app)
        out = {"화면": [same_assets(web(app, who)(f"/my-installer-pay{q}", base="/erp")) for who in (me, other, loose, boss) for q in (
            "", "?month=2026-12", "?month=2026-11&ask=1", "?month=x", "?month=2027-05")]}
        line = {"day": D, "kind": "item", "order_id": 1, "item_name": "붙박이장", "item_ref": "idx:0"}
        send = {"month": M, "line_ref": line, "reason": "UNITS", "message": "자수요"}
        whole = {"month": M, "line_ref": {}, "reason": "MISSING_DAY", "message": "하루가 비었어요"}
        out["문의"] = [mine("/my/inquiries", b) for b in (send, whole, {}, {**send, "month": "x"}, {**send, "reason": "없음"})]
        out["남의 문의"] = [web(app, who)("/my/inquiries", send) for who in (other, loose, boss)] + [nobody("/my/inquiries", send)]
        out["내 문의"] = [web(app, who)(f"/my/inquiries{q}") for who in (me, other, loose, boss) for q in ("?month=2026-12", "", "?month=x")]
        out["줄 확인"] = [answer(service("inquiry_lines").assert_my_line, db_session, user_id=u, name=n, month=m, ref=r)
                        for u, n in ((me, "김일"), (other, "이이")) for m in (M, "2027-01") for r in (line, {}, {**line, "item_name": "없는 것"})]
        with broken_commit(SQLAlchemyError("끊김")):
            out["문의 끊김"] = mine("/my/inquiries", {**send, "line_ref": {**line, "item_name": "하프장", "item_ref": "idx:1"}})
        desk = web(app, 1)
        out["회계"] = [desk(f"/inquiries?month={M}{q}") for q in ("", "&worker=김일")]
        out["답"] = [desk(f"/inquiries/{n}", b, "PUT") for n, b in ((1, {}), (1, {"answer": "고쳤습니다"}), (1, {"answer": "또"}), (99, {"answer": "답"}))]
        with broken_commit(SQLAlchemyError("끊김")):
            out["답 끊김"] = desk("/inquiries/2", {"answer": "답"}, "PUT")
        with monkeypatch.context() as broken:
            broken.setattr(f"{notices}.notify_inquiry_answered", boom(RuntimeError("알림 끊김")))
            broken.setattr("foms.areas.crew_pay.routes.inquiries.notify_inquiry_answered", boom(RuntimeError("알림 끊김")))
            out["알림이 깨져도"] = desk("/inquiries/2", {"answer": "답"}, "PUT")
        with monkeypatch.context() as broken:
            broken.setitem(sys.modules, notices, None)
            broken.setattr("foms.areas.crew_pay.routes.inquiries.notify_inquiry_created", boom(ImportError("알림 모듈 없음")))
            out["알림 모듈 없이"] = mine("/my/inquiries", {**whole, "month": "2026-11"})
        out["홈 칸"] = {who: answer(service("home_card").home_pay_card, db_session, db_session.get(User, who) if who else None)
                      for who in (me, other, loose, boss, waiting, 0)}
        check_all(service, M)
        step(service("closing").close_month, db_session, M, actor_user_id=1)
        forget()
        out["마감 뒤"] = [same_assets(web(app, who)("/my-installer-pay", base="/erp")) for who in (me, other)]
        out["마감 뒤 홈"] = [answer(service("home_card").home_pay_card, db_session, db_session.get(User, who)) for who in (me, other)]
        out["마감 뒤 문의"] = [mine("/my/inquiries", {**send, "line_ref": {**line, "item_name": "하프장", "item_ref": "idx:1"}}),
                            answer(service("inquiry_lines").assert_my_line, db_session, user_id=loose, name="없는분", month=M, ref=line)]
        save_settings(service, workers=crew, phone_level="hidden")
        out["막은 뒤"] = [same_assets(mine("/my-installer-pay", base="/erp")), mine("/my/inquiries"), mine("/my/inquiries", send),
                       answer(service("home_card").home_pay_card, db_session, db_session.get(User, me)),
                       answer(service("home_card").linked_worker_name, db_session, me)]
        with monkeypatch.context() as broken:
            for home in (old, new):
                broken.setattr(home("phone_view"), "settings_value", boom(RuntimeError("끊김")))
            out["홈이 깨짐"] = answer(service("home_card").home_pay_card, db_session, db_session.get(User, other))
        return out

    seen = twice(monkeypatch, story, sent=quiet)
    said = seen["답"]
    assert [one[0] for one in said["화면"][::5]] == [200, 200, 200, 302] and "받으실 돈" in said["화면"][0][1]
    assert [one[0] for one in said["문의"]] == [201, 201, 400, 400, 400] and said["알림이 깨져도"][0] == 200
    assert {one[0] for one in said["남의 문의"][1:]} == {401, 403} and seen["밖으로"]
    assert list(said["홈 칸"].values())[0]["net"] != "0" and said["홈이 깨짐"] is None


def test_line_refusals_by_address_same(app, quiet, monkeypatch):
    """내 줄이 아닌 줄 · 이미 문의한 줄은 주소에서도 400 과 까닭으로 거절한다.

    새 주소가 새 구역의 ``inquiry_lines`` 를 부르게 고치면 이 시험이 통과하니, 그때 위의 표시를 지운다.
    """
    def story(service):
        plant_month(service)
        me = user("김일", "STAFF", "CONSTRUCTION")
        save_settings(service, workers=[_w(user_id=me)], phone_level="all")
        ask = web(app, me)
        line = {"day": D, "kind": "item", "order_id": 1, "item_name": "붙박이장"}
        whole = {"month": M, "line_ref": {}, "reason": "MISSING_DAY", "message": "하루가 비었어요"}
        return [ask("/my/inquiries", b) for b in ({**whole, "line_ref": line}, {**whole, "line_ref": line}, whole, whole,
                                                 {**whole, "line_ref": {**line, "order_id": 2}})]

    said = twice(monkeypatch, story)["답"]
    assert [one[0] for one in said] == [201, 400, 201, 400, 400]
