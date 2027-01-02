"""AS 를 여러 번 한 주문의 AS 도면 자료. 경우마다 (주문 자료, 사무실 첨부, 보여야 하는 도면)이다. 이름과 내용은 지어낸 값이다."""
from __future__ import annotations

import datetime
from types import SimpleNamespace
from typing import Any


def at(day: int) -> str:
    return f"2026-12-{day:02d}T01:00:00"


def _cycle(cid: str, opened: int, ended: int | None = None) -> dict:
    moves = [{"command": "AS_REGISTER", "to": "RECEIVED", "at": at(opened)}]
    if ended:
        moves.append({"command": "AS_COMPLETE", "to": "COMPLETED", "at": at(ended)})
    return {"cycle_id": cid, "opened_at": at(opened), "transitions": moves}


def _log(lid: str, day: int, cid: str | None, no: int = 1, **more: Any) -> dict:
    return {"id": lid, "type": "reception", "ts": at(day), "round": no, **({"cycle_id": cid} if cid else {}), **more}


def _team(key: str, day: int, cid: str | None, status: str = "CONFIRMED") -> dict:
    return {"round_id": f"asd_{key}", "status": status, "cycle_id": cid, "opened_at": at(day), "files": [{"key": f"as/{key}.png"}],
            "history": [{"action": "TRANSFER", "at": at(day)}]}


def _shared(*sent: tuple[str, int]) -> dict:
    """첫 건에서 연 차수 하나에 여러 번 보낸 것. 파일마다 보낸 때가 있다."""
    return {**_team("x", sent[-1][1], "c1", "TRANSFERRED"), "files": [{"key": f"as/{key}.png", "at": at(day)} for key, day in sent]}


def order_sd(cycles: list, log: list, teams: list | None = None) -> dict:
    return {"as_lifecycle": {"current_cycle_id": cycles[-1]["cycle_id"] if cycles else None, "cycles": cycles},
            "shipment": {"as_log": log, "as_content": "문짝 틀어짐"}, "as_drawing": {"rounds": teams or []}}


def attachment(key: str, day: int | None, lid: str | None) -> SimpleNamespace:
    return SimpleNamespace(storage_key=f"as/{key}.png", filename=f"{key}.png", thumbnail_key=None, file_type="image", as_log_id=lid,
                           created_at=datetime.datetime.fromisoformat(at(day)) if day else None)


TWO = [_cycle("c1", 1, 10), _cycle("c2", 15)]
TWO_LOG = [_log("a", 1, "c1"), _log("b", 15, "c2")]
AGAIN = [_log("a", 1, "c1"), _log("v", 10, "c1", type="verdict", verdict="unresolved"), _log("b", 11, "c1", 2)]

CASES: dict[str, tuple[dict, list, list[str]]] = {
    "지난 건의 사무실 도면": (order_sd(TWO, TWO_LOG), [attachment("new", 15, "b"), attachment("old", 2, "a")], ["new"]),
    "지난 건은 도면팀, 이번 건은 사무실": (order_sd(TWO, TWO_LOG, [_team("old", 3, "c1")]), [attachment("new", 15, "b")], ["new"]),
    "지난 건은 사무실, 이번 건은 도면팀": (order_sd(TWO, TWO_LOG, [_team("new", 16, "c2")]), [attachment("old", 2, "a")], ["new"]),
    "도면팀 차수 둘": (order_sd(TWO, TWO_LOG, [_team("old", 3, "c1"), _team("new", 16, "c2")]), [], ["new"]),
    "한 차수에 여러 장": (order_sd(TWO, TWO_LOG, [_team("n3", 16, "c2"), _team("n4", 17, "c2")]),
                   [attachment("n1", 15, "b"), attachment("n2", 15, "b"), attachment("old", 2, "a")], ["n1", "n2", "n3", "n4"]),
    "이번 건의 도면이 아직 없음": (order_sd(TWO, TWO_LOG, [_team("old", 3, "c1")]), [attachment("old2", 2, "a")], []),
    "앞 건이 끝난 뒤 접수보다 먼저 올린 도면": (order_sd(TWO, TWO_LOG), [attachment("early", 12, "a"), attachment("old", 2, "a")], ["early"]),
    "앞 건에서 부탁한 도면이 끝난 뒤에 옴": (order_sd(TWO, TWO_LOG, [_team("late", 12, "c1")]), [], ["late"]),
    "첫 접수보다 먼저 올린 지난 도면": (order_sd(TWO, [_log("p", 1, None, type="memo"), *TWO_LOG]), [attachment("old", 1, "p"), attachment("new", 15, "b")], ["new"]),
    "미결로 다시 가는 AS": (order_sd([_cycle("c1", 1)], AGAIN, [_team("old", 3, "c1"), _team("new", 12, "c1")]),
                    [attachment("old2", 2, "a"), attachment("new2", 12, "b")], ["new2", "new"]),
    "미결 뒤 옛 기록 줄에 올린 도면": (order_sd([_cycle("c1", 1)], AGAIN), [attachment("old", 2, "a"), attachment("new", 12, "a")], ["new"]),
    "미결 뒤 새 도면이 없으면 앞 방문 도면": (order_sd([_cycle("c1", 1)], AGAIN, [_team("old", 3, "c1")]), [attachment("old2", 2, "a")], ["old2", "old"]),
    "끝난 AS 는 그 건의 도면": (order_sd([_cycle("c1", 1, 10)], [_log("a", 1, "c1")]), [attachment("one", 2, "a")], ["one"]),
    "기록 줄이 없는 도면은 남김": (order_sd(TWO, TWO_LOG, [_team("t", 3, None)]), [attachment("x", 2, None), attachment("y", 2, "gone"), attachment("new", 15, "b")],
                       ["x", "y", "new", "t"]),
    "AS 건이 없는 옛 주문은 모두": ({"as_drawing": {"rounds": [_team("t", 3, None)]}}, [attachment("x", None, None)], ["x", "t"]),
    "접수를 취소하고 다시 접수": (order_sd([_cycle("c2", 5)], [_log("a", 1, "gone"), _log("b", 5, "c2")], [_team("t", 3, "gone")]),
                       [attachment("off", 2, "a")], ["off", "t"]),
    "확인을 안 누른 차수를 다음 AS 가 이어 씀": (order_sd(TWO, TWO_LOG, [_shared(("old", 3), ("new", 16))]), [], ["new"]),
    "미결 뒤 같은 차수에 다시 보냄": (order_sd([_cycle("c1", 1)], AGAIN, [_shared(("old", 3), ("new", 12))]), [], ["new"]),
    "미결 뒤 다시 접수해 옛 도면이 새 줄로 옮겨짐": (order_sd([_cycle("c1", 1)], AGAIN), [attachment("old", 2, "b"), attachment("new", 12, "b")], ["new"]),
    "그만둔 차수": (order_sd(TWO, TWO_LOG, [_team("new", 16, "c2"), _team("no", 17, "c2", "CANCELLED")]), [], ["new"]),
}
