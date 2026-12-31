"""프리랜서 달력 '남은 자수 · 남은 시공자' 같이 쓰기 캐시(설계서 docs/specs/2026-12-19-order-read-lighter_SPEC.md 4.1 (라)).

회사 전체 값이라 열쇠에 사람이 없다 — 프리랜서 둘이 같은 달을 봐도 계산은 한 번. 시험 견본은 출고 화면 시험 견본 그대로
(이름 · 주소는 지어낸 것). 사전 Redis 로 캐시를 켜 본다(``_cache_on``).
"""
from __future__ import annotations

import datetime

from db import db_session
from foms.services.common import dashboard_cache as dc
from foms.services.datetime_kst import get_today_kst
from foms.services.orders import calendar_company_load as ccl
from foms.services.orders import dashboard_control_tower as tower
from tests.domains.test_separate_install_calendars_1203 import _empty_separate_box
from tests.domains.test_shipment_separate_install_counts import _cache_on, _d, _item, _order, _seed
from tests.security.test_freelancer_lists import _designate, _named_user
from tests.support.dashboard_cache_reset import reset_dashboard_cache as _reset_cache  # noqa: F401 — autouse fixture

SLICE = ":orders:company_remaining_units:"


def _range() -> tuple[datetime.date, datetime.date]:
    first = get_today_kst()
    return first, first + datetime.timedelta(days=3)


def _slice_keys(fake) -> list[str]:
    return [k for k in fake.store if SLICE in k and not k.endswith(":sf")]


def test_cache_on_and_off_give_same_numbers(app, monkeypatch) -> None:
    """캐시를 켠 결과(처음 · 두 번째) = 끈 결과. 열쇠는 family ``orders`` 아래 하나."""
    _seed()
    first, last = _range()
    off = ccl.remaining_units_by_day(db_session, first, last)
    off_load = ccl.company_load(db_session, {}, first, last, first)
    assert off and off[_d(1)]["left"] == 10  # 견본: 40 − (9 + 7 + 9 + 5) = 10
    fake = _cache_on(monkeypatch)
    cold = ccl.shared_remaining_units_by_day(db_session, first, last)
    warm = ccl.shared_remaining_units_by_day(db_session, first, last)
    assert cold == warm == off
    assert len(_slice_keys(fake)) == 1 and _slice_keys(fake)[0].startswith("foms:dashcache:v1:orders:")
    assert ccl.company_load(db_session, {}, first, last, first) == off_load  # 달력 칸 길도 같다


def test_order_save_gives_new_numbers_next_request(app, monkeypatch) -> None:
    """주문을 저장하면(저장 길이 family ``orders`` 를 비움) 다음 요청에서 새 숫자.

    대조군: 비우기를 막고 저장하면 캐시의 옛 숫자가 남는다(캐시가 실제로 걸려 있다는 증거). 그 뒤 손으로
    ``invalidate_dashboard_family("orders")`` 를 부르면 새 숫자.
    """
    _seed()
    first, last = _range()
    fake = _cache_on(monkeypatch)
    before = ccl.shared_remaining_units_by_day(db_session, first, last)
    assert before[_d(1)]["left"] == 10 and len(_slice_keys(fake)) == 1
    with monkeypatch.context() as no_clear:
        no_clear.setattr(dc, "invalidate_dashboard_family", lambda *_a, **_k: 0)
        _order("가짜새주문", workers=["가짜우리A"], items=[_item("2700")])
    assert ccl.shared_remaining_units_by_day(db_session, first, last) == before  # 대조군: 옛 숫자
    assert dc.invalidate_dashboard_family("orders") >= 1 and not _slice_keys(fake)
    after = ccl.shared_remaining_units_by_day(db_session, first, last)
    assert after[_d(1)]["left"] == 1
    assert after == ccl.remaining_units_by_day(db_session, first, last)
    _order("가짜또주문", workers=["가짜우리B"], items=[_item("1500")])  # 평소 저장 길 — 비우기를 막지 않는다
    assert ccl.shared_remaining_units_by_day(db_session, first, last) == ccl.remaining_units_by_day(db_session, first, last)


def test_settings_change_gives_new_numbers_without_clearing(app, monkeypatch) -> None:
    """별도 상자(시공팀 설정)를 바꾸면 비우지 않아도 새 열쇠 — 옛 숫자를 300초 동안 보여 주지 않는다."""
    _seed()
    first, last = _range()
    fake = _cache_on(monkeypatch)
    before = ccl.shared_remaining_units_by_day(db_session, first, last)
    _empty_separate_box()
    after = ccl.shared_remaining_units_by_day(db_session, first, last)
    assert after != before and len(_slice_keys(fake)) == 2
    assert after == ccl.remaining_units_by_day(db_session, first, last)


def _calendar_for(app, user, month: str) -> dict:
    with app.test_request_context("/"):
        return tower.build_month_calendar(db_session, user, month, today=get_today_kst())


def test_two_freelancers_same_month_compute_once(app, monkeypatch) -> None:
    """프리랜서 둘이 같은 달을 보면 계산 함수는 한 번. 대조군: 다른 달은 한 번 더, 캐시를 끄면 사람 수만큼."""
    _seed()
    calls: list[tuple] = []
    real = ccl.remaining_units_by_day

    def _counting(db, first, last, settings=None):
        calls.append((first, last))
        return real(db, first, last, settings)

    monkeypatch.setattr(ccl, "remaining_units_by_day", _counting)
    users = []
    for name, match in (("가짜프리하나", "가짜맞춤하나"), ("가짜프리둘", "가짜맞춤둘")):
        user = _named_user("STAFF", "SALES", name)
        _designate(user, match)
        users.append(user)
    month = _d(1)[:7]
    fake = _cache_on(monkeypatch)
    one = _calendar_for(app, users[0], month)
    two = _calendar_for(app, users[1], month)
    assert len(calls) == 1 and len(_slice_keys(fake)) == 1
    assert one["company"] is True and two["company"] is True
    assert [c["units_left"] for w in one["weeks"] for c in w] == [c["units_left"] for w in two["weeks"] for c in w]
    next_month = (datetime.date.fromisoformat(month + "-01") + datetime.timedelta(days=40)).strftime("%Y-%m")
    _calendar_for(app, users[0], next_month)
    assert len(calls) == 2  # 대조군: 다른 달은 다른 열쇠
    monkeypatch.setenv("FOMS_DASHBOARD_MICRO_CACHE_ENABLED", "no")
    _calendar_for(app, users[0], month)
    _calendar_for(app, users[1], month)
    assert len(calls) == 4  # 대조군: 캐시를 끄면 사람마다 계산


def test_nested_slice_does_not_tangle_locks(app, monkeypatch) -> None:
    """타워 조각 안에서 이 조각을 불러도 잠금이 엉키지 않는다 — 둘 다 저장되고 잠금 열쇠는 남지 않는다."""
    _seed()
    user = _named_user("STAFF", "SALES", "가짜프리셋")
    _designate(user, "가짜맞춤셋")
    fake = _cache_on(monkeypatch)
    outer = dc.build_dashboard_cache_key("orders", "mobile_month_calendar", {"t": "nested"})
    out = dc.get_or_compute_dashboard_slice(
        outer, dc.TTL_SUMMARY_COUNTS, lambda: _calendar_for(app, user, _d(1)[:7]),
        page="orders", slice_name="mobile_month_calendar")
    assert out["company"] is True
    assert outer in fake.store and len(_slice_keys(fake)) == 1
    assert not [k for k in fake.store if k.endswith(":sf")]
