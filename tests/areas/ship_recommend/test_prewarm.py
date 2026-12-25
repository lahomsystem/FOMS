"""추천을 미리 셈해 두는 일이 옛 코드와 같은지 본다."""

from __future__ import annotations

from typing import Any
from unittest import mock

import pytest
from sqlalchemy.orm import Session

from foms.services import shipment_as_recommendation_cache as asrec_cache
from tests.areas.ship_recommend.board import URL, Board, watched_locks
from tests.areas.ship_recommend.compare import answer_of


def _warm(board: Board, **body: Any) -> tuple:
    return answer_of(board.client.post(URL + "/prewarm", json=board.body(**body)))


def _numbers(client: Any, answer: tuple) -> dict[str, Any]:
    return client.application.json.loads(answer[1])


def test_all_ships_are_worked_out_and_unlocked(bench, client) -> None:
    """다섯이 넘는 줄도 모두 셈하고, 셈한 뒤에는 잠근 것을 모두 푼다."""
    def warm(board: Board, _mode: str) -> tuple:
        with watched_locks() as locks:
            return _warm(board), locks.held, len(locks), len(asrec_cache._proc_target)

    answer, held, left, stored = bench.both(lambda: Board(client, ships=7), warm)["answer"]
    numbers = _numbers(client, answer)
    assert (numbers["warmed_targets"], numbers["target_misses"], numbers["prewarmed"]) == (7, 7, True)
    assert held[-7:] == [1, 2, 3, 4, 5, 6, 7] and left == 0 and stored == 7


@pytest.mark.parametrize("busy", [(2,), (1, 3), (1, 2, 3)])
def test_ships_someone_else_is_working_on_are_skipped(bench, client, busy: tuple[int, ...]) -> None:
    """다른 요청이 셈하고 있는 줄은 건너뛰고 몇 줄인지 알린다."""
    def warm(board: Board, _mode: str) -> tuple:
        with watched_locks(*busy) as locks:
            return _warm(board), len(locks), len(asrec_cache._proc_target)

    result = bench.both(lambda: Board(client, ships=3), warm)
    answer, left, stored = result["answer"]
    assert _numbers(client, answer)["target_inflight_skips"] == len(busy)
    assert left == 0 and stored == 3 - len(busy)
    assert bool(result["calls"]) == (len(busy) < 3)


def test_view_does_not_wait_for_locks(bench, client) -> None:
    """추천 보기는 다른 요청이 셈하고 있어도 직접 셈한다."""
    def show(board: Board, _mode: str) -> tuple:
        with watched_locks(1, 2) as locks:
            return answer_of(board.client.post(URL, json=board.body())), locks.asked

    answer, asked = bench.both(lambda: Board(client), show)["answer"]
    assert asked == 0 and _numbers(client, answer)["cache"]["target_misses"] == 2


def test_warmed_ships_are_not_worked_out_again(bench, client) -> None:
    """미리 셈해 둔 것은 다시 미리 셈할 때도, 볼 때도 그대로 쓴다."""
    def warm_twice_then_show(board: Board, _mode: str) -> list:
        return [_warm(board), _warm(board), answer_of(board.client.post(URL, json=board.body()))]

    _, again, shown = bench.both(lambda: Board(client), warm_twice_then_show)["answer"]
    assert _numbers(client, again)["target_hits"] == 2
    assert _numbers(client, shown)["cache"]["target_hits"] == 2


def test_connection_is_given_back_before_asking_outside(bench, client) -> None:
    """바깥 서버에 묻기 바로 앞에서 DB 연결을 돌려준다."""
    steps = bench.both(lambda: Board(client), lambda board, _mode: _warm(board))["steps"]
    outside = next(i for i, step in enumerate(steps) if step[0] == "outside begins")
    assert steps[outside - 1][0] == "rollback"


def test_connection_that_cannot_be_given_back(bench, client) -> None:
    """돌려주지 못해도 경고만 남기고 끝까지 셈한다."""
    give_back = Session.rollback

    def warm(board: Board, _mode: str) -> tuple:
        failures = iter([RuntimeError("끊긴 연결")])

        def fail_once(session: Session) -> None:
            for error in failures:
                raise error
            give_back(session)

        with mock.patch.object(Session, "rollback", fail_once):
            return _warm(board)

    result = bench.both(lambda: Board(client), warm)
    assert result["answer"][0] == 200
    assert any(step[:2] == ("log", "WARNING") and "DB 연결" in step[2] for step in result["steps"])


def test_locks_are_released_when_work_breaks(bench, client) -> None:
    """셈한 것을 저장하다 깨져도 잠근 것은 모두 푼다."""
    class Broken(dict):
        def __setitem__(self, key: str, value: Any) -> None:
            raise RuntimeError("저장 실패")

    def warm(board: Board, _mode: str) -> tuple:
        with watched_locks() as locks, mock.patch.object(asrec_cache, "_proc_target", Broken()):
            try:
                answer = _warm(board)[0]
            except RuntimeError as error:
                answer = str(error)
            return answer, len(locks), len(locks.held)

    answer, left, held = bench.both(lambda: Board(client), warm)["answer"]
    assert answer in (500, "저장 실패") and left == 0 and held >= 2


def test_cache_switched_off(bench, client, monkeypatch) -> None:
    """저장해 두기를 끄면 볼 때마다 새로 셈한다."""
    monkeypatch.setenv(asrec_cache._ENV_DISABLE, "false")
    _, again = bench.both(lambda: Board(client), lambda board, _mode: [_warm(board), _warm(board)])["answer"]
    assert _numbers(client, again)["target_misses"] == 2
