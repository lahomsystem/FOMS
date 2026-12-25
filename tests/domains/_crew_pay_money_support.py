"""시공비 시험이 함께 쓰는 준비물: 옛 코드와 새 코드에 같은 일을 시키고 답과 저장된 줄을 견준다."""
from __future__ import annotations

import copy
import dataclasses
import importlib
import json
import sys
from collections.abc import Mapping
from datetime import date, datetime
from decimal import Decimal
from fractions import Fraction
from functools import cache
from pathlib import Path

import pytest

from db import db_session
from models import (
    InstallerPayDistance, InstallerPayEntry, InstallerPayInquiry, InstallerPayStatement, Notification,
    PartnerOrg, SecurityLog, SystemSetting, User,
)
from tests.conftest import _reset_database_to_fresh, _reset_db_derived_process_caches
from tests.domains._installer_pay_support import CONFIG


OLD = "foms.services.installer_pay."
NEW = "foms.areas.crew_pay.service."
MOVES = Path(__file__).resolve().parents[2] / "tools/qa/moves/crew-pay/R6-crew_pay.json"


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
