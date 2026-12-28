"""대기열이 집는 작업 둘이 새 함수를 옳은 값으로 부르는지 본다.

워커 쪽은 스위치로 가르지 않고 옛 파일에 이름만 남겨 새 함수로 바꾼다. 여기서는 그 모습을 미리 만들어 본다.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any
from unittest.mock import ANY, create_autospec

import pytest

from foms.areas.naver.service.backfill import run_backfill
from foms.areas.naver.service.settle_sync import run_settle_sync
from foms.services.datetime_kst import get_today_kst
from foms.services.integrations.naver_commerce import backfill, client, settle_sync
from foms.services.jobs import tasks


@pytest.fixture
def new_backfill(app, monkeypatch) -> Any:
    double = create_autospec(run_backfill, return_value={"created": 2})
    monkeypatch.setattr(backfill, "run_backfill", double)
    return double


@pytest.fixture
def new_settle(app, monkeypatch) -> Any:
    double = create_autospec(run_settle_sync, return_value={"ok": True})
    monkeypatch.setattr(settle_sync, "run_settle_sync", double)
    monkeypatch.setattr(client, "NaverCommerceClient", lambda: "네이버")
    return double


def test_지난_주문_모으기는_글자로_받은_구간을_시각으로_바꿔_넘긴다(new_backfill) -> None:
    answer = tasks.run_naver_backfill_task("2026-09-01T00:00:00+09:00", "2026-09-03T00:00:00+09:00", True)
    assert answer == {"created": 2}
    new_backfill.assert_called_once_with(
        ANY, start=datetime.fromisoformat("2026-09-01T00:00:00+09:00"),
        end=datetime.fromisoformat("2026-09-03T00:00:00+09:00"), dry_run=True)


def test_지난_주문_모으기가_실패하면_그_예외가_그대로_올라온다(new_backfill) -> None:
    new_backfill.side_effect = backfill.BackfillRangeError("구간이 너무 길어요")
    with pytest.raises(backfill.BackfillRangeError, match="구간이 너무 길어요"):
        tasks.run_naver_backfill_task("2026-01-01T00:00:00+09:00", "2026-09-03T00:00:00+09:00")


@pytest.mark.parametrize(("since", "trigger", "first_day"), [
    (None, "MANUAL", None), ("2026-06-04", "BACKFILL", date(2026, 6, 4))])
def test_정산_받아_오기는_시작일이_있을_때만_지난_것까지_받는다(new_settle, since, trigger, first_day) -> None:
    assert tasks.run_naver_settle_sync_task(7, since) == {"ok": True}
    new_settle.assert_called_once_with(
        ANY, "네이버", today=get_today_kst(), trigger=trigger, actor_user_id=7, backfill_from=first_day, dry_run=False)
