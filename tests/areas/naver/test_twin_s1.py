"""네이버 정산을 받아 오는 새 코드가 옛것과 똑같이 저장하는지 견준다.

표에 남은 줄은 견줌 틀이 보고, 네이버에 부른 차례는 여기서 답에 함께 담아 견준다.
"""

from __future__ import annotations

from datetime import date
from typing import Any

import pytest

from foms.core.db import hold_lock
from models import NaverSettleDaily, NaverSettleSyncRun, SystemSetting
from tests.areas.naver.samples import link, order
from tests.services.integrations.test_naver_settle_sync import (
    FakeClient, _case, _commission, _daily, _vat_case, _vat_daily,
)
from tests.support.naver_twin import DB, fresh
from tests.support.naver_twin_stage import pair

TODAY = date(2026, 9, 2)
DAY, NEXT_DAY = "2026-09-01", "2026-09-02"
STATE = "naver_settle_sync_state"
SAVED = {"rev": 4, "coverage_from": "2026-01-01", "coverage_to": "2026-08-31", "vat_final_month": "2026-06"}


class _Naver(FakeClient):
    """정해 둔 정산 자료를 주고, 정한 차례의 호출에서는 실패한다."""

    def __init__(self, *, fail_at: int | None = None, daily: list | None = None, quota_after: int | None = None) -> None:
        super().__init__(
            daily=[_daily(DAY), _daily(NEXT_DAY, "-3000")] if daily is None else daily,
            cases={DAY: [_case("P-LINKED"), _case("P-UNKNOWN"), _case("P-SHIP", product_order_type="DELIVERY")],
                   NEXT_DAY: [_case("P-LINKED", pay_settle_amount="-500", settle_type="AFTER_SETTLE_CANCEL")]},
            commissions={DAY: [_commission("P-LINKED")]},
            vat_daily=[_vat_daily("2026-07-31")], vat_cases=[_vat_case("2026-07-31", "P-LINKED")],
            quota_after=quota_after)
        self.fail_at = fail_at

    def _page(self, endpoint: str, key: str, elements: list) -> dict:
        page = super()._page(endpoint, key, elements)
        if self.fail_at == len(self.calls):
            raise RuntimeError("네이버가 답하지 않음")
        return page


def _save_state(session: Any, value: Any) -> None:
    session.add(SystemSetting(setting_key=STATE, setting_value=value, version=3))
    session.commit()


@pytest.fixture
def seeded(twin):
    """주문에 이어진 네이버 줄 하나와 지난 실행의 상태를 깔아 둔다."""
    owner = order()
    twin.session.add(owner)
    twin.session.flush()
    twin.session.add(link(owner, "O-1", "P-LINKED"))
    _save_state(twin.session, SAVED)
    return twin


def _sync(twin: Any, made: dict[str, Any] | None = None, **options: Any) -> dict[str, Any]:
    options = {"today": TODAY, "trigger": "SCHEDULE", **options}

    def run(function: Any) -> Any:
        def go(session: Any) -> dict[str, Any]:
            client, naps = _Naver(**(made or {})), []
            answer = function(session, client, sleep=naps.append, **options)
            return {"답": answer, "부름": client.calls, "쉼": naps}
        return go

    old, new = pair("settle_sync:run_settle_sync")
    return twin.same((run(old), run(new)), DB).result


@pytest.mark.parametrize("made, options, status", [
    ({}, {}, "OK"),
    ({}, {"dry_run": True}, "OK"),
    ({}, {"trigger": "BACKFILL", "backfill_from": date(2026, 7, 1), "actor_user_id": 7}, "OK"),
    ({"daily": []}, {"channel": "OTHER"}, "OK"),
    ({"quota_after": 3}, {}, "ABORTED_QUOTA"),
    ({"fail_at": 1}, {}, "FAILED"),
    ({"fail_at": 40}, {}, "FAILED"),
    ({"fail_at": 40}, {"dry_run": True}, "FAILED"),
])
def test_a_run_saves_the_same(seeded, made, options, status):
    assert _sync(seeded, made, **options)["답"]["status"] == status


def test_an_unknown_trigger_is_refused_the_same(seeded):
    seeded.same("settle_sync:run_settle_sync", DB, _Naver(), today=TODAY, trigger="손으로", error="ValueError")


def test_changed_amounts_are_noticed_the_same(seeded):
    seeded.session.add(NaverSettleDaily(channel="NAVER", settle_expect_date=date(2026, 9, 1), settle_amount=5,
                                        raw_snapshot={}, sync_run_id=1))
    seeded.session.commit()
    assert _sync(seeded)["답"]["stats"]["retro_changes"]


@pytest.mark.parametrize("value", [{}, {"rolling_days": 5, "future_days": 1}, ["목록"]])
def test_odd_saved_state_is_read_the_same(twin, value):
    _save_state(twin.session, value)
    _sync(twin)
    twin.same("settle_sync:read_settle_state", DB)


def test_the_state_is_made_when_missing(twin):
    """처음 도는 서버에서는 줄을 새로 만든다. 옛 코드가 적던 설명 칸은 읽는 곳이 없어 비워 둔다."""
    write = pair("settle_sync:write_settle_state")[1]
    write(twin.session, {"rev": 1})
    row = twin.session.get(SystemSetting, STATE)
    assert (row.setting_value, row.version, row.description) == ({"rev": 1}, 1, None)


def test_old_and_new_block_each_other(twin):
    """옛 서버와 새 서버가 함께 떠 있어도 정산은 하나만 돈다."""
    with hold_lock(twin.session, "naver_settle_sync"):
        answer = pair("settle_sync:run_settle_sync")[1](twin.session, _Naver(), today=TODAY, trigger="MANUAL")
    assert answer["status"] == "SKIPPED_LOCKED"
    assert twin.session.query(NaverSettleSyncRun).count() == 0


@pytest.mark.parametrize("name, args", [
    ("default_sync_window", (TODAY, None)), ("default_sync_window", (TODAY, date(2026, 1, 1))),
    ("is_finalized", (date(2026, 8, 3), TODAY)), ("is_finalized", (date(2026, 8, 2), TODAY)),
    ("parse_settle_date", ("2026-09-01T00:00:00",)), ("parse_settle_date", ("틀림",)), ("parse_settle_date", (None,)),
    ("parse_settle_amount", ("1,234.5",)), ("parse_settle_amount", (None,)), ("parse_settle_amount", ("틀림",)),
])
def test_small_answers_are_the_same(twin, name, args):
    twin.same(f"settle_sync:{name}", *args)


@pytest.mark.parametrize("name, code", [("SETTLE_TYPES", "NORMAL_SETTLE_ORIGINAL"), ("BANK_TYPES", "없는 값"), ("BANK_TYPES", None)])
def test_code_names_are_the_same(twin, name, code):
    old, new = pair(f"settle_enums:{name}")
    assert old == new
    twin.same("settle_enums:label", fresh(lambda side: old), code)
