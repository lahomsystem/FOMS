"""네이버 정산 시험에 쓰는 작은 자료를 심고, 정산 탭의 답을 받아 온다."""
from __future__ import annotations

import datetime
from collections.abc import Callable
from typing import Any

import pytest

from db import db_session
from foms.services.datetime_kst import now_utc_naive
from models import (
    NaverSettleCase,
    NaverSettleCommission,
    NaverSettleDaily,
    NaverSettleSyncRun,
    NaverVatDaily,
)
from tests.domains.test_auth_finance import _login, _make_user
from tests.support import settlement_paths as paths

__all__ = [
    "MARCH", "TODAY", "add_case", "add_commission", "add_daily", "add_run", "add_vat", "ask",
    "day", "dashboard_on",
]

#: 오늘이 언제인지에 따라 답이 달라지는 시험에서 쓰는 오늘. 수요일이다.
TODAY = datetime.date(2026, 3, 11)

#: 시험에서 늘 보는 기간. 3월 1일은 일요일이다.
MARCH = {"from": "2026-03-01", "to": "2026-03-31"}

#: 조회일로 골라졌는지 드러나도록, 예정일이 있는 행의 조회일은 시험 기간에서 멀리 둔다.
_FAR_AWAY = datetime.date(2025, 1, 1)

Ask = Callable[..., dict[str, Any]]


def day(text: str) -> datetime.date:
    """`"03-05"` 를 2026년 3월 5일로 읽는다."""
    return datetime.date.fromisoformat(f"2026-{text}")


def _add(model: Any, **values: Any) -> Any:
    row = model(**{"channel": "NAVER", "raw_snapshot": {}, **values})
    db_session.add(row)
    db_session.commit()
    return row


def add_daily(when: str, amount: Any = 0, **values: Any) -> Any:
    """일별 정산 한 줄. 적지 않은 금액은 비워 둔다."""
    return _add(NaverSettleDaily, settle_expect_date=day(when), settle_amount=amount, **values)


def _dates(when: str | None, search: str | None) -> dict[str, Any]:
    return {
        "settle_expect_date": day(when) if when else None,
        "search_date": day(search) if search else _FAR_AWAY,
        "period_type": "SETTLE_CASEBYCASE_SETTLE_SCHEDULE_DATE",
    }


def add_case(when: str | None, paid: Any = None, *, search: str | None = None, **values: Any) -> Any:
    """건별 정산 한 줄. `paid` 는 결제 정산액이다."""
    return _add(NaverSettleCase, pay_settle_amount=paid, **_dates(when, search), **values)


def add_commission(
    when: str | None, amount: Any, *, search: str | None = None, **values: Any
) -> Any:
    """수수료 상세 한 줄."""
    return _add(NaverSettleCommission, commission_amount=amount, **_dates(when, search), **values)


def add_vat(when: str, sales: Any, *, is_final: bool = True, shop: str = "가게가") -> Any:
    """부가세 일별 한 줄. 매출 합계만 채운다."""
    return _add(
        NaverVatDaily, settle_basis_date=day(when), total_sales_amount=sales,
        is_final=is_final, merchant_id=shop,
    )


def add_run(status: str, *, hours_ago: int = 1, **values: Any) -> Any:
    """동기화 실행 한 번."""
    started = now_utc_naive() - datetime.timedelta(hours=hours_ago)
    run = NaverSettleSyncRun(
        channel="NAVER", status=status, trigger="SCHEDULE", scope={}, started_at=started, **values
    )
    db_session.add(run)
    db_session.commit()
    return run


def dashboard_on(today: datetime.date, first: str, last: str) -> dict[str, Any]:
    """오늘을 정해 놓고 정산 탭의 답을 만든다."""
    return paths.build_channel_dashboard(
        db_session, date_from=day(first), date_to=day(last), today=today
    )


@pytest.fixture
def ask(client: Any, app: Any) -> Ask:
    """관리자로 들어가 정산 탭 주소를 부르고 `data` 를 돌려주는 함수. 기간을 안 적으면 3월이다."""
    _login(client, _make_user(role="ADMIN", team=None))

    def _ask(**params: Any) -> dict[str, Any]:
        response = client.get("/api/settlement/channel", query_string={**MARCH, **params})
        assert response.status_code == 200, response.get_data(as_text=True)
        return response.get_json()["data"]

    return _ask
