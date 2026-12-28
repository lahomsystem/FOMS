"""AS 추천 보기가 옛 코드와 같은 답 · 같은 읽기 · 같은 바깥 일을 하는지 본다."""

from __future__ import annotations

import copy
import datetime
from typing import Any

import pytest

from db import db_session
from foms.services.crew.assignments import assign_worker
from foms.services import shipment_as_recommendation_cache as asrec_cache
from foms.services.shipment.as_recommendation_commit import apply_as_recommendation_and_commit
from models import InstallationWorker, Order
from tests.areas.ship_recommend.board import URL, Board
from tests.areas.ship_recommend.compare import TODAY, answer_of


def _show(**body: Any):
    """추천을 한 번 본다."""
    return lambda board, _mode: answer_of(board.client.post(URL, json=board.body(**body)))


def _targets(client: Any, answer: tuple) -> list[dict[str, Any]]:
    return client.application.json.loads(answer[1])["targets"]


def _link(board: Board) -> None:
    """첫 출고 줄에 첫 AS 를 붙인다."""
    worker = InstallationWorker(external_worker_id="B-1", display_name="기사0", is_active=True)
    db_session.add(worker)
    db_session.commit()
    assign_worker(db_session, order_id=board.ships[0], worker_id=worker.id)
    db_session.commit()
    apply_as_recommendation_and_commit(
        db_session, shipment_order_id=board.ships[0], as_order_id=board.as_ids[0], actor_user_id=board.actor,
    )


def _linked_board(client: Any, change: Any = None) -> Board:
    board = Board(client)
    _link(board)
    if change:
        document = copy.deepcopy(db_session.get(Order, board.ships[0]).structured_data)
        change(document["shipment"])
        board.change_order(board.ships[0], structured_data=document)
    return board


def test_nearby_as_orders_are_shown(bench, client) -> None:
    """추천이 있으면 AS 이력까지 함께 나온다."""
    result = bench.both(lambda: Board(client), _show())
    first = _targets(client, result["answer"])[0]
    assert first["recommendations"] and first["recommendations"][0]["as_timeline_html"].strip()
    assert "as_content_html" not in first["recommendations"][0]


def test_every_ship_comes_back_in_order(bench, client) -> None:
    """여섯 줄이 넘어도(다섯씩 묶는다) 번호 차례로 모두 나온다. 같은 번호는 한 번만 센다."""
    result = bench.both(
        lambda: Board(client, ships=7),
        lambda board, mode: _show(order_ids=[*reversed(board.ships), str(board.ships[0])])(board, mode),
    )
    ids = [row["order_id"] for row in _targets(client, result["answer"])]
    assert len(ids) == 7 and ids == sorted(ids)


LINK_CHANGES = {
    "붙은 그대로": None,
    "작업자 번호가 없음": lambda shipment: shipment["recommendations"][0].pop("applied_crew_ids"),
    "모르는 작업자": lambda shipment: shipment["recommendations"][0].update(applied_crew_ids=[404, None, 1]),
    "AS 번호가 없는 기록": lambda shipment: shipment["recommendations"].insert(0, {"as_cycle_id": "x"}),
    "기록이 사전이 아님": lambda shipment: shipment["recommendations"].insert(0, "글자"),
    "없는 AS 를 가리킴": lambda shipment: shipment["recommendations"].append({"as_order_id": 4040}),
    "방문일이 빔": lambda shipment: shipment["recommendations"][0].update(applied_visit_date=None),
    "기록이 없음": lambda shipment: shipment.pop("recommendations"),
}


@pytest.mark.parametrize("name", LINK_CHANGES)
def test_linked_as_orders_are_listed(bench, client, name: str) -> None:
    """이미 붙은 AS 는 그 출고 줄에만 적힌다."""
    result = bench.both(lambda: _linked_board(client, LINK_CHANGES[name]), _show())
    rows = _targets(client, result["answer"])
    assert len(rows[0]["linked_as_schedules"]) == (0 if name == "기록이 없음" else 1)
    assert rows[1]["linked_as_schedules"] == []


def _notes(count: int) -> dict[str, Any]:
    rows = [{"id": f"n{number}", "type": "memo", "text": f"메모 {number}", "ts": f"2026-12-0{number + 1}T10:00:00"}
            for number in range(count)]
    return {"workflow": {"stage": "CS"}, "shipment": {"as_log": rows}}


AFTER_FIRST_LOOK = {
    "메모 여덟": {"structured_data": _notes(8)},
    "메모 아홉": {"structured_data": _notes(9)},
    "문서가 사전이 아님": {"structured_data": ["글자"]},
    "문서가 빔": {"structured_data": None},
    "지운 주문": {"status": "DELETED", "deleted_at": "2026-12-16 09:00:00"},
}


@pytest.mark.parametrize("name", AFTER_FIRST_LOOK)
def test_history_is_read_again(bench, client, name: str) -> None:
    """추천을 저장해 둔 뒤 AS 주문이 바뀌어도 이력은 지금 값으로 그린다."""
    def act(board: Board, mode: str) -> list[tuple]:
        first = _show()(board, mode)
        for as_id in board.as_ids:
            board.change_order(as_id, **AFTER_FIRST_LOOK[name])
        return [first, _show()(board, mode)]

    bench.both(lambda: Board(client), act)


def test_second_look_uses_what_was_saved(bench, client) -> None:
    """두 번째 볼 때는 바깥에 다시 묻지 않고, 이력은 새로 읽는다."""
    def twice(board: Board, mode: str) -> list:
        return [_show()(board, mode), _show()(board, mode)]

    answers = bench.both(lambda: Board(client), twice)["answer"]
    caches = [client.application.json.loads(answer[1])["cache"] for answer in answers]
    assert [(cache["target_hits"], cache["target_misses"]) for cache in caches] == [(0, 2), (2, 0)]
    assert _targets(client, answers[0]) == _targets(client, answers[1])


def test_changed_as_orders_are_worked_out_again(bench, client) -> None:
    """추천을 저장해 둔 뒤 기다리는 AS 가 바뀌면 저장한 것을 쓰지 않고 새로 셈한다."""
    def act(board: Board, mode: str) -> list:
        first = _show()(board, mode)
        board.change_order(board.as_ids[0], address="경기 새로 옮긴 길 9")
        asrec_cache._proc_candidate_expires = 0  # AS 묶음의 5분만 지난 것으로 한다. 셈한 추천은 남는다.
        return [first, _show()(board, mode)]

    answers = bench.both(lambda: Board(client), act)["answer"]
    caches = [client.application.json.loads(answer[1])["cache"] for answer in answers]
    assert [cache["target_misses"] for cache in caches] == [2, 2]


def test_only_new_ships_are_worked_out(bench, client) -> None:
    """하나만 본 뒤 모두 보면 나머지만 새로 셈한다."""
    def one_then_all(board: Board, mode: str) -> list:
        return [_show(order_ids=board.ships[1:2])(board, mode), _show()(board, mode)]

    answers = bench.both(lambda: Board(client, ships=3), one_then_all)["answer"]
    cache = client.application.json.loads(answers[1][1])["cache"]
    assert (cache["target_hits"], cache["target_misses"]) == (1, 2)


def test_route_failure_is_reported(bench, client) -> None:
    """길을 못 찾아도 답은 나간다."""
    bench.kakao.fail_route = True
    assert bench.both(lambda: Board(client), _show())["answer"][0] == 200


SHIPS = {
    "지워짐": {"status": "DELETED"},
    "AS 줄": {"status": "AS_RECEIVED"},
    "끝난 AS 줄": {"status": "AS_COMPLETED"},
    "주소를 모름": {"address": "모름"},
    "주소가 없음": {"address": ""},
    "좌표가 있음": {"lat": 37.31, "lng": 127.1, "geocode_status": "success"},
    "좌표를 못 믿음": {"lat": 37.31, "lng": 127.1, "geocode_status": "failed"},
    "경도가 없음": {"lat": 37.31, "geocode_status": "success"},
    "위도가 없음": {"lng": 127.1, "geocode_status": "success"},
    "지운 때만 적힘": {"deleted_at": datetime.datetime(2031, 3, 1)},
    "시공일에 빈칸": {"structured_data": {"schedule": {"construction": {"date": f" {TODAY} "}}}},
    "시공일이 빈 글": {
        "structured_data": {"schedule": {"construction": {"date": " "}}}, "scheduled_date": "2031-03-09",
    },
    "작업자 이름에 빈칸": {"structured_data": {"shipment": {"construction_workers": [" 기사0 ", " ", ""]}}},
    "시공일이 없음": {"structured_data": {"shipment": {}}},
    "시공일이 옛 칸에 있음": {"structured_data": {"shipment": []}, "scheduled_date": "2031-03-09"},
    "옛 주문": {"is_erp_order": False, "scheduled_date": "2031-03-09"},
    "작업자가 글자": {"structured_data": {"shipment": {"construction_workers": "기사0"}}},
    "지방 상차": {"is_regional": True, "shipping_scheduled_date": TODAY},
}


@pytest.mark.parametrize("name", SHIPS)
def test_unusual_ships(bench, client, name: str) -> None:
    """기준이 될 수 없는 줄은 빠지고, 될 수 있는 줄은 읽은 값 그대로 나온다."""
    result = bench.both(lambda: Board(client, ship=SHIPS[name]), _show())
    left_out = {"지워짐", "지운 때만 적힘", "AS 줄", "끝난 AS 줄", "지방 상차"}
    assert len(_targets(client, result["answer"])) == (0 if name in left_out else 2)


def test_no_as_orders_waiting(bench, client) -> None:
    """추천할 AS 가 없으면 빈 목록이 나온다."""
    result = bench.both(lambda: Board(client, waiting=0), _show())
    assert all(row["recommendations"] == [] for row in _targets(client, result["answer"]))


BODIES = {
    "번호가 없음": ({"order_ids": None}, 400),
    "번호가 목록이 아님": ({"order_ids": 1}, 400),
    "빈 목록": ({"order_ids": []}, 400),
    "번호가 글자": ({"order_ids": ["글자"]}, 400),
    "번호 자리에 빈 값": ({"order_ids": [None]}, 400),
    "없는 주문": ({"order_ids": [4040]}, 200),
    "날짜가 없음": ({"selected_date": None}, 200),
    "날짜에 빈칸": ({"selected_date": "  "}, 200),
    "날짜 앞뒤에 빈칸": ({"selected_date": " 2031-04-01 "}, 200),
    "날짜가 숫자": ({"selected_date": 20310401}, 200),
}


@pytest.mark.parametrize("name", BODIES)
@pytest.mark.parametrize("path", ["", "/prewarm"])
def test_request_values(bench, client, name: str, path: str) -> None:
    """보기와 미리 셈은 잘못된 요청을 같은 글로 돌려보낸다."""
    body, status = BODIES[name]
    result = bench.both(
        lambda: Board(client), lambda board, _mode: answer_of(board.client.post(URL + path, json=board.body(**body)))
    )
    assert result["answer"][0] == status


PEOPLE = {
    "시공팀": ({"team": "CONSTRUCTION", "role": "ADMIN"}, 403),
    "보기만 하는 사람": ({"role": "VIEWER"}, 403),
    "관리자": ({"role": "ADMIN", "team": "SALES"}, 200),
    "매니저": ({"role": "MANAGER"}, 200),
    "영업팀 매니저": ({"role": "MANAGER", "team": "SALES"}, 403),
    "로그인 없음": ({"login": False}, None),
}


@pytest.mark.parametrize("name", PEOPLE)
@pytest.mark.parametrize("path", ["", "/prewarm"])
def test_people(bench, client, name: str, path: str) -> None:
    """볼 수 없는 사람에게는 셈하지도 않고 거절한다."""
    who, status = PEOPLE[name]
    result = bench.both(
        lambda: Board(client, **who), lambda board, _mode: answer_of(board.client.post(URL + path, json=board.body()))
    )
    assert result["answer"][0] == status if status else result["answer"][0] in (302, 401)
    assert bool(result["calls"]) == (status == 200)
