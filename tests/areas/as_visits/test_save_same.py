"""AS 를 저장한 뒤 목록 캐시를 비우는 새 함수와 도면 · 감사 기록을 남기는 함수가 옛 것과 같은지 본다."""

from __future__ import annotations

import copy
import datetime
from types import SimpleNamespace
from typing import Any

import pytest

from foms.api.cs import as_orders as old_save
from foms.areas.as_visits.service import save
from foms.services import shipment_as_recommendation_cache as recommendations
from foms.services.common import dashboard_cache as dashboard
from tests.support.as_visits_paths import name_in
from models import Order

EMPTIES = ("invalidate_all_dashboard_slice_caches", "invalidate_dashboard_families")


def emptied(monkeypatch: Any, caplog: Any, module: Any, name: str, fails: str, *given: Any, **named: Any) -> Any:
    """비운 캐시와 남긴 로그. ``fails`` 를 이름에 담은 함수는 오류를 낸다."""
    calls: list[Any] = []

    def fake(kind: str) -> Any:
        def empty(*args: Any, **kwargs: Any) -> None:
            calls.append((kind, args, kwargs))
            if fails and fails in kind:
                raise RuntimeError("캐시에 닿지 않음")
        return empty

    caplog.clear()
    with monkeypatch.context() as patch:
        for kind in EMPTIES:
            patch.setattr(dashboard, kind, fake(kind))
            patch.setattr(save, kind, fake(kind))
        patch.setattr(recommendations, "invalidate_shipment_as_recommendation_cache", fake("recommendation"))
        getattr(module, name_in(module, name))(*given, **named)
    return calls, [(one.name, one.levelname, one.getMessage(), bool(one.exc_info)) for one in caplog.records]


@pytest.mark.parametrize("fails", ["", "dashboard", "recommendation"])
@pytest.mark.parametrize(("given", "dashboards"), [
    ({}, "invalidate_all_dashboard_slice_caches"), ({"shipment": True}, "invalidate_all_dashboard_slice_caches"),
    ({"record_only": True}, None), ({"record_only": True, "shipment": True}, "invalidate_dashboard_families")])
def test_shipment_caches(app, monkeypatch, caplog, given, dashboards, fails):
    old, new = (emptied(monkeypatch, caplog, module, "_invalidate_shipment_asrec_caches", fails, "as_start", **given)
                for module in (old_save, save))
    assert new == old
    assert [call[0] for call in new[0]] == [*([dashboards] if dashboards else []), "recommendation"]
    assert bool(new[1]) == (fails == "recommendation" or bool(fails and dashboards))


@pytest.mark.parametrize("fails", ["", "dashboard"])
def test_drawing_caches(app, monkeypatch, caplog, fails):
    old, new = (emptied(monkeypatch, caplog, module, "_invalidate_drawing_dashboards", fails) for module in (old_save, save))
    assert new == old and len(new[0]) == 1 and len(new[1]) == bool(fails)


SPEC = {"source": "AS_REQUEST", "status": "WAITING", "memo": "문짝 새로 그리기", "registered_as": 1}
OPEN = {"as_lifecycle": {"current_cycle_id": "c1", "cycles": [
    {"cycle_id": "c1", "transitions": [{"command": "AS_REGISTER", "to_status": "RECEIVED"}]}]}}


@pytest.mark.parametrize(("sd", "spec", "user", "as_stage", "answer"), [
    (OPEN, SPEC, SimpleNamespace(id=3, name="홍길동"), True, "opened"),
    ({}, {"source": "AS_REQUEST", "status": "WAITING"}, None, True, "opened"),
    ({}, {**SPEC, "memo": None}, SimpleNamespace(id=3, name=None), True, "opened"),
    ({}, SPEC, None, False, "not_as_stage"),
    ({"as_drawing": {"current_round_id": "r", "rounds": [{"round_id": "r", "status": "WAITING"}]}}, SPEC, None, True,
     "already_open")])
def test_drawing_round(monkeypatch, sd, spec, user, as_stage, answer):
    seen = []
    for module in (old_save, save):
        mine, given = copy.deepcopy(sd), []

        def opening(target: Any, _given: list[Any] = given, **named: Any) -> None:
            _given.append(named)
            target["as_drawing"] = named

        monkeypatch.setattr(module, "open_drawing_round", opening)
        monkeypatch.setattr(module, "now_utc_naive", lambda: datetime.datetime(2026, 4, 8, 3))
        seen.append((getattr(module, name_in(module, "_open_drawing_round_on_register"))(mine, spec, user, as_stage=as_stage), mine, given))
    assert seen[0] == seen[1] and seen[1][0] == answer
    if answer == "opened":
        named = seen[1][2][0]
        assert named["now_iso"] == "2026-04-08T03:00:00" and isinstance(named["registered_as"], bool)
        assert named["cycle_id"] == ("c1" if sd else None) and named["memo"] == (spec.get("memo") or "")


@pytest.mark.parametrize("more", [{}, {"note": "사유", "extra": {"cycle_id": "c1"}}])
def test_audit(app, monkeypatch, more):
    order = Order(id=7, customer_name="홍길동", status="AS_RECEIVED")
    seen = []
    for module in (old_save, save):
        monkeypatch.setattr(module, "log_access", lambda *args, **named: seen.append((args, named)))
        getattr(module, name_in(module, "_audit_as"))(order, "AS_STARTED", 3, **more)
    assert len(seen) == 2 and seen[0] == seen[1]
