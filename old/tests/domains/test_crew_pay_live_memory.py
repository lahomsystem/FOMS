"""새 폰 시공비 화면의 5분 기억이 옛 기억과 같은 때에 지워지는지 본다."""

from __future__ import annotations

import pytest

from foms.areas.crew_pay.service import live_cache
from foms.services.installer_pay import live_cache as old_live_cache

MONTH = "2031-03"


def _kept_keys() -> list[tuple]:
    return [key for _company, key in live_cache._LIVE._kept]


@pytest.fixture
def counted(monkeypatch):
    """셈한 횟수를 세고, 설정 판과 마감 여부를 시험이 정하게 한다."""
    state = {"version": 1, "closed": False, "times": 0}

    def fake_view(_db, month):
        state["times"] += 1
        return {"month": month, "closed": state["closed"], "people": [{"key": "가나다", "pay": state["times"]}]}

    monkeypatch.setattr(live_cache, "month_view", fake_view)
    monkeypatch.setattr(live_cache, "load_settings", lambda _db: (state["version"], {}))
    live_cache.drop()
    yield state
    live_cache.drop()


def test_open_month_is_computed_once(counted):
    first = live_cache.month(None, MONTH)
    first["people"][0]["pay"] = 999   # 받은 쪽이 고쳐도 기억은 그대로여야 한다
    assert live_cache.month(None, MONTH)["people"][0]["pay"] == 1
    assert counted["times"] == 1


def test_closed_month_is_read_every_time(counted):
    counted["closed"] = True
    live_cache.month(None, MONTH)
    live_cache.month(None, MONTH)
    assert counted["times"] == 2


def test_new_settings_are_computed_again(counted):
    live_cache.month(None, MONTH)
    counted["version"] = 2
    live_cache.month(None, MONTH)
    assert counted["times"] == 2


@pytest.mark.parametrize("drop", [live_cache.drop, old_live_cache.drop], ids=["새 화면이 저장", "옛 화면이 저장"])
def test_saving_on_either_side_forgets(counted, drop):
    live_cache.month(None, MONTH)
    drop()
    assert live_cache.month(None, MONTH)["people"][0]["pay"] == 2


def test_old_drop_empties_the_new_memory(counted):
    """옛 기억이 지워지면 다시 쓰이지 않을 달들이 메모리에 남지 않는다."""
    for month in ("2031-01", "2031-02", MONTH):
        live_cache.month(None, month)
    old_live_cache.drop()
    live_cache.month(None, MONTH)
    assert [key[0] for key in _kept_keys()] == [MONTH]


def test_only_six_months_are_kept(counted):
    for number in range(1, 10):
        live_cache.month(None, f"2031-{number:02d}")
    assert len(_kept_keys()) == 6


def test_drop_while_computing_is_not_kept(counted, monkeypatch):
    def view_then_saved(_db, month):
        counted["times"] += 1
        old_live_cache.drop()   # 셈하는 사이 다른 사람이 저장했다
        return {"month": month, "closed": False, "people": []}

    monkeypatch.setattr(live_cache, "month_view", view_then_saved)
    live_cache.month(None, MONTH)
    live_cache.month(None, MONTH)
    assert counted["times"] == 2


def test_new_drop_clears_the_old_memory_too(counted):
    old_live_cache._CACHE[(MONTH, 1)] = (0.0, {})
    live_cache.drop()
    assert old_live_cache._CACHE == {}
