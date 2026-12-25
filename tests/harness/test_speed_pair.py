"""빠르기를 재는 도구가 느려진 것과 어쩌다 느린 것을 가리는지."""
from __future__ import annotations

from typing import Any

import pytest

from tools.qa import speed_pair
from tools.qa.before_after import Visit
from tools.qa.speed_pair import Side, measure, slow_points, wrong_points

VISIT = Visit.parse("/erp/dashboard")


def side(ms: list[float], sql: int = 3, status: int = 200) -> Side:
    return Side(ms=ms, sql=[sql] * len(ms), statuses={status})


@pytest.mark.parametrize(("new", "found"), [
    ([110.0] * 25, []), ([111.0] * 25, ["가운데 값 +11%"]), ([50.0] * 25, []),
    ([100.0] * 23 + [115.0] * 2, []), ([100.0] * 22 + [130.0] * 3, ["p95 +30%"]),
])
def test_only_what_passes_the_limit_is_slow(new: list[float], found: list[str]) -> None:
    assert slow_points(side([100.0] * 25), side(new)) == found


def test_more_sql_and_other_status_are_wrong_but_less_sql_is_not() -> None:
    old = side([1.0, 1.0])
    assert wrong_points(VISIT, old, side([1.0, 1.0], sql=2)) == []
    assert wrong_points(VISIT, old, side([1.0, 1.0], sql=4)) == ["SQL 3번 -> 4번"]
    assert wrong_points(VISIT, old, side([1.0, 1.0], status=500)) == ["번호 [200] -> [500]"]
    assert wrong_points(VISIT, side([1.0], status=500), side([1.0], status=500)) == ["번호 [500] -> [500]"]


def fake_calls(monkeypatch: pytest.MonkeyPatch, new_ms: Any) -> list[str]:
    """서버 대신 정해 둔 시간을 적는다. 부른 차례를 돌려준다."""
    asked: list[str] = []

    def call(client: str, _visit: Visit, kept: Side | None) -> None:
        asked.append(client)
        if kept is not None:
            kept.ms.append(100.0 if client == "old" else new_ms(len(kept.ms)))
            kept.sql.append(1)
            kept.statuses.add(200)

    monkeypatch.setattr(speed_pair, "call", call)
    return asked


def test_thirty_calls_drop_five_and_take_turns(monkeypatch: pytest.MonkeyPatch) -> None:
    asked = fake_calls(monkeypatch, lambda _: 100.0)
    old, new = measure(VISIT, ["old", "new"], calls=30, most=200)  # type: ignore[list-item]
    assert (len(old.ms), len(new.ms), asked.count("old"), asked.count("new")) == (25, 25, 30, 30)
    assert {tuple(asked[i:i + 2]) for i in range(10, 60, 2)} == {("old", "new"), ("new", "old")}


def test_a_passing_hiccup_is_measured_again(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_calls(monkeypatch, lambda n: 200.0 if n < 20 else 100.0)
    old, new = measure(VISIT, ["old", "new"], calls=30, most=800)  # type: ignore[list-item]
    assert len(new.ms) > 25 and slow_points(old, new) == []


def test_really_slow_code_stays_slow(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_calls(monkeypatch, lambda _: 120.0)
    old, new = measure(VISIT, ["old", "new"], calls=30, most=200)  # type: ignore[list-item]
    assert len(new.ms) == 200 and slow_points(old, new)


def test_saving_requests_are_refused(capsys: pytest.CaptureFixture[str]) -> None:
    assert speed_pair.main(["--old", ".", "--new", ".", "POST /erp/dashboard/calendar-colors {}"]) == 2
    assert "저장하는 요청" in capsys.readouterr().out
