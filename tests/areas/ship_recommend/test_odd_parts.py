"""추천을 셈하는 함수나 저장해 둔 AS 묶음이 덜 준 것을 새 코드가 옛 코드와 똑같이 다루는지 본다."""

from __future__ import annotations

import copy
from types import SimpleNamespace
from typing import Any

import pytest

from foms.api.shipment import recommendations as old_code
from foms.areas.ship_recommend.routes import recommend as new_routes
from foms.areas.ship_recommend.service import targets as new_code
from tests.areas.ship_recommend.board import URL, Board
from tests.areas.ship_recommend.compare import answer_of


def _both_codes(monkeypatch: Any, name: str, change: Any) -> None:
    """두 코드가 부르는 함수 ``name`` 의 답을 ``change`` 로 바꾼다. 받은 값도 함께 넘겨준다."""
    def changed(function: Any) -> Any:
        return lambda *args, **values: change(copy.deepcopy(function(*args, **values)), values)

    for code in (old_code, new_code):
        monkeypatch.setattr(code, name, changed(getattr(code, name)))


def _show_twice(board: Board, _mode: str) -> list[tuple]:
    return [answer_of(board.client.post(URL, json=board.body())) for _ in range(2)]


def _answers(client: Any, result: dict[str, Any]) -> list[dict[str, Any]]:
    return [client.application.json.loads(answer[1]) for answer in result["answer"]]


ODD_BATCHES = {
    "줄이 없음": {"targets": None},
    "첫 줄만 옴": {"targets": 1},
    "덜 셈했음": {"partial": True, "warnings": ["가짜 경고"]},
    "덜 셈했다는 값이 숫자": {"partial": 1, "warnings": None},
    "덜 셈했다는 값이 빔": {"partial": None, "warnings": ["하나", "둘"]},
}


@pytest.mark.parametrize("name", ODD_BATCHES)
def test_odd_batches(bench, client, monkeypatch, name: str) -> None:
    """추천이 오지 않은 출고 줄은 주문에서 읽은 값과 까닭 글로 채운다."""
    changes = ODD_BATCHES[name]

    def change(batch: dict[str, Any], values: dict[str, Any]) -> dict[str, Any]:
        values["log_warning"]("가짜로 남긴 말")
        rows = [{**row, "order_id": str(row["order_id"]), "linked_as_schedules": ["지울 것"]} for row in batch["targets"]]
        left = {**changes, "targets": rows[:1]} if changes.get("targets") == 1 else changes
        return {**batch, "targets": rows, **left}

    _both_codes(monkeypatch, "recommend_nearby_schedules_for_targets", change)
    first, _again = _answers(client, bench.both(lambda: Board(client, ships=2), _show_twice))
    missing = [row for row in first["targets"] if row.get("message") == "추천 결과를 만들 수 없습니다."]
    assert len(missing) == {"줄이 없음": 2, "첫 줄만 옴": 1}.get(name, 0)
    if missing:
        assert (missing[-1]["customer_name"], missing[-1]["workers"]) == ("출고 1", ["기사1"])


def test_second_group_keeps_first_warning(bench, client, monkeypatch) -> None:
    """다섯씩 두 묶음일 때 앞 묶음이 덜 됐으면 뒤 묶음이 잘 돼도 덜 됐다고 알린다."""
    def change(batch: dict[str, Any], values: dict[str, Any]) -> dict[str, Any]:
        first = len(values["targets"]) == 5
        return {**batch, "partial": first, "warnings": ["앞 묶음"] if first else []}

    _both_codes(monkeypatch, "recommend_nearby_schedules_for_targets", change)
    first, _again = _answers(client, bench.both(lambda: Board(client, ships=6), _show_twice))
    assert (first["partial"], first["warnings"]) == (True, ["앞 묶음"])


BARE_SHIPS = {
    "이름 없음": {"customer_name": ""},
    "주소 앞뒤 빈칸": {"address": "  경기 어느 길 1  "},
    "주소 없음": {"address": ""},
    "시공일 · 기사 없음": {"structured_data": {"shipment": {}}},
}


@pytest.mark.parametrize("name", BARE_SHIPS)
def test_bare_ships_without_answer(bench, client, monkeypatch, name: str) -> None:
    """빈 칸이 있는 주문도 추천이 없을 때의 답이 같다."""
    _both_codes(monkeypatch, "recommend_nearby_schedules_for_targets", lambda batch, _values: {**batch, "targets": []})
    first, _again = _answers(client, bench.both(lambda: Board(client, ship=BARE_SHIPS[name]), _show_twice))
    assert first["targets"][0]["message"] == "추천 결과를 만들 수 없습니다."


ODD_POOLS = {
    "연결 표가 없음": lambda board: {"link_as_to_shipment": None},
    "번호가 글자": lambda board: {"link_as_to_shipment": {str(board.as_ids[0]): str(board.ships[0])}},
    "숫자가 아닌 번호": lambda board: {
        "link_as_to_shipment": {"x": 1, board.as_ids[1]: None, board.as_ids[0]: board.ships[0]}},
    "판 이름이 없음": lambda board: {"pool_version": None},
    "판 이름이 숫자": lambda board: {"pool_version": 7},
}


@pytest.mark.parametrize("name", ODD_POOLS)
def test_odd_pools(bench, client, monkeypatch, name: str) -> None:
    """AS 묶음의 연결 표가 이상하면 읽을 수 있는 줄만 쓴다."""
    boards: list[Board] = []

    def prepare() -> Board:
        boards.append(Board(client))
        return boards[-1]

    def change(found: tuple, values: dict[str, Any]) -> tuple:
        values["log_warning"]("가짜로 남긴 말")
        pool, stats = found
        return {**pool, **ODD_POOLS[name](boards[-1])}, {**stats, "candidate_pool_hit": 1, "candidate_count": "3"}

    _both_codes(monkeypatch, "get_or_compute_candidate_pool", change)
    first, _again = _answers(client, bench.both(prepare, _show_twice))
    assert (first["cache"]["candidate_pool_hit"], first["cache"]["candidate_count"]) == (True, 3)


@pytest.mark.parametrize("name", ["SHREC_SOURCE", "AS_STATUSES", "SHIPMENT_AS_ROW_STATUSES", "RULE_VERSION"])
def test_fixed_words_are_same(name: str) -> None:
    """저장해 둔 추천의 열쇠에 들어가는 말이 다르면 스위치를 켤 때 모두 새로 셈하게 된다."""
    assert getattr(new_code, name) == getattr(old_code, name)


@pytest.mark.parametrize("status", [401, 403])
def test_refusal_is_same(client, status: int) -> None:
    """주소의 권한 꾸밈이 꺼져 있을 때 안에서 거절하는 답."""
    decision = SimpleNamespace(reason="가짜 까닭", code="FAKE_CODE", status=status)
    with client.application.test_request_context():
        (old, old_status), (new, new_status) = (code._policy_denied(decision) for code in (old_code, new_routes))
        assert new.get_json() == old.get_json()
    assert new_status == old_status == status
    assert new.get_json()["code"] == "FAKE_CODE"
