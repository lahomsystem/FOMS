"""AS 를 여러 번 한 주문의 AS 도면 자료. 경우마다 (주문 자료, 사무실 첨부, 보여야 하는 도면)이다. 이름과 내용은 지어낸 값이다."""
from __future__ import annotations

import datetime
from types import SimpleNamespace
from typing import Any


def at(day: int) -> str:
    return f"2026-12-{day:02d}T01:00:00"


def _cycle(cid: str, opened: int, ended: int | None = None, visits: tuple[tuple[int, int | None], ...] = (), **more: Any) -> dict:
    """AS 접수 건. ``visits`` 는 (적은 날, 방문일)이고 방문일이 None 이면 방문을 푼 것이다."""
    moves = [{"command": "AS_REGISTER", "to": "RECEIVED", "at": at(opened)}]
    moves += [{"command": "AS_SCHEDULE" if day else "AS_UNSCHEDULE", "to": "RECEIVED", "at": at(made),
               "payload": {"visit_date": at(day)[:10] if day else None}} for made, day in visits]
    if ended:
        moves.append({"command": "AS_COMPLETE", "to": "COMPLETED", "at": at(ended)})
    return {"cycle_id": cid, "opened_at": at(opened), "transitions": moves, **more}


def _log(lid: str, day: int, cid: str | None, no: int = 1, **more: Any) -> dict:
    return {"id": lid, "type": "reception", "ts": at(day), "round": no, **({"cycle_id": cid} if cid else {}), **more}


def _set(lid: str, day: int, visit: int | None) -> dict:
    """AS 표에서 방문일을 고르거나 지운 기록 줄. 이 길은 접수 건에 아무것도 남기지 않는다."""
    return _log(lid, day, "c1", type="system", text=f"방문일 확정: {at(visit)[:10]}" if visit else "방문일 취소")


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


TWO = [_cycle("c1", 1, 10, ((1, 9),)), _cycle("c2", 15)]
LATE = [_cycle("c1", 1, 14, ((1, 9),), completed_date=at(14)[:10]), _cycle("c2", 15)]  # 9일에 다녀오고 완료는 14일에 눌렀다
TABLE = [_cycle("c1", 1, 14), _cycle("c2", 15)]
ONCE = [_cycle("c1", 1, None, ((1, 9),))]
TWO_LOG = [_log("a", 1, "c1"), _log("b", 15, "c2")]
AGAIN = [_log("a", 1, "c1"), _log("v", 10, "c1", type="verdict", verdict="unresolved"), _log("b", 11, "c1", 2)]
TWICE = [*AGAIN, _log("v2", 13, "c1", 2, type="verdict", verdict="unresolved"), _log("c", 13, "c1", 3)]  # 9일 방문 하나에 미결을 10일과 13일에 눌렀다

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
    "미결로 다시 가는 AS": (order_sd(ONCE, AGAIN, [_team("old", 3, "c1"), _team("new", 12, "c1")]),
                    [attachment("old2", 2, "a"), attachment("new2", 12, "b")], ["new2", "new"]),
    "미결 뒤 옛 기록 줄에 올린 도면": (order_sd(ONCE, AGAIN), [attachment("old", 2, "a"), attachment("new", 12, "a")], ["new"]),
    "미결 뒤 새 도면이 없으면 앞 방문 도면": (order_sd(ONCE, AGAIN, [_team("old", 3, "c1")]), [attachment("old2", 2, "a")], ["old2", "old"]),
    "끝난 AS 는 그 건의 도면": (order_sd([_cycle("c1", 1, 10)], [_log("a", 1, "c1")]), [attachment("one", 2, "a")], ["one"]),
    "기록 줄이 없는 도면은 남김": (order_sd(TWO, TWO_LOG, [_team("t", 3, None)]), [attachment("x", 2, None), attachment("y", 2, "gone"), attachment("new", 15, "b")],
                       ["x", "y", "new", "t"]),
    "AS 건이 없는 옛 주문은 모두": ({"as_drawing": {"rounds": [_team("t", 3, None)]}}, [attachment("x", None, None)], ["x", "t"]),
    "접수를 취소하고 다시 접수": (order_sd([_cycle("c2", 5)], [_log("a", 1, "gone"), _log("b", 5, "c2")], [_team("t", 3, "gone")]),
                       [attachment("off", 2, "a")], ["off", "t"]),
    "확인을 안 누른 차수를 다음 AS 가 이어 씀": (order_sd(TWO, TWO_LOG, [_shared(("old", 3), ("new", 16))]), [], ["new"]),
    "미결 뒤 같은 차수에 다시 보냄": (order_sd(ONCE, AGAIN, [_shared(("old", 3), ("new", 12))]), [], ["new"]),
    "미결 뒤 다시 접수해 옛 도면이 새 줄로 옮겨짐": (order_sd(ONCE, AGAIN), [attachment("old", 2, "b"), attachment("new", 12, "b")], ["new"]),
    "그만둔 차수": (order_sd(TWO, TWO_LOG, [_team("new", 16, "c2"), _team("no", 17, "c2", "CANCELLED")]), [], ["new"]),
    "앞 AS 완료를 늦게 누름, 그 전에 올린 다음 도면": (order_sd(LATE, TWO_LOG, [_team("next2", 12, "c1")]),
                                  [attachment("next", 11, "a"), attachment("old", 2, "a")], ["next", "next2"]),
    "완료일은 다녀온 날로 고르고 늦게 누름": (order_sd([_cycle("c1", 1, 14, completed_date=at(9)[:10]), _cycle("c2", 15)], TWO_LOG),
                            [attachment("next", 11, "a"), attachment("old", 2, "a")], ["next"]),
    "미결을 두 번 누름, 그 사이에 올린 도면": (order_sd(ONCE, TWICE, [_team("next2", 12, "c1"), _team("old2", 3, "c1")]),
                              [attachment("old", 2, "a"), attachment("next", 11, "b"), attachment("more", 14, "b")], ["next", "more", "next2"]),
    "미결을 두 번 누르고 다음 방문까지 잡음": (order_sd([_cycle("c1", 1, None, ((1, 9), (10, 20)))], TWICE),
                             [attachment("old", 2, "a"), attachment("next", 11, "b")], ["next"]),
    "두 번 다녀온 미결": (order_sd([_cycle("c1", 1, None, ((1, 9), (10, 12)))], TWICE),
                  [attachment("old", 2, "a"), attachment("mid", 11, "b"), attachment("new", 14, "b")], ["new"]),
    "방문한 날에 올린 도면은 남김": (order_sd(TWO, TWO_LOG), [attachment("same", 9, "a"), attachment("old", 8, "a")], ["same"]),
    "다녀온 기록이 없으면 남김": (order_sd([_cycle("c1", 1, 10), _cycle("c2", 15)], TWO_LOG), [attachment("maybe", 2, "a"), attachment("new", 15, "b")],
                      ["maybe", "new"]),
    "방문일 없이 생산 완료와 기사 완료만 누름": (order_sd([_cycle("c1", 1, 14), _cycle("c2", 15)], [*TWO_LOG, _log("p", 9, "c1", type="production", done=True),
                                                                                _log("d", 9, "c1", type="completion")]),
                               [attachment("maybe", 2, "a")], ["maybe"]),
    "AS 표에서 잡은 방문일": (order_sd(TABLE, [*TWO_LOG, _set("s", 1, 9)]), [attachment("new", 15, "b"), attachment("old", 2, "a")], ["new"]),
    "AS 표에서 잡은 방문일, 완료를 늦게 누름": (order_sd(TABLE, [*TWO_LOG, _set("s", 1, 9)]), [attachment("next", 11, "a"), attachment("old", 2, "a")], ["next"]),
    "AS 표에서 잡은 방문일, 미결을 두 번 누름": (order_sd([_cycle("c1", 1)], [_set("s", 1, 9), *TWICE]),
                                 [attachment("old", 2, "a"), attachment("next", 11, "b")], ["next"]),
    "추천으로 잡은 날을 AS 표에서 당김": (order_sd([_cycle("c1", 1, 14, ((1, 12),)), _cycle("c2", 15)], [*TWO_LOG, _set("s", 2, 9)]),
                           [attachment("next", 11, "a"), attachment("old", 2, "a")], ["next"]),
    "AS 표에서 방문일을 지움": (order_sd(TABLE, [*TWO_LOG, _set("s", 1, 9), _set("u", 8, None)]), [attachment("maybe", 2, "a")], ["maybe"]),
    "완료일을 방문일보다 늦게 고름": (order_sd([_cycle("c1", 1, 14, ((1, 9),), completed_date=at(12)[:10]), _cycle("c2", 15)], TWO_LOG),
                        [attachment("next", 11, "a"), attachment("old", 2, "a")], ["next"]),
    "방문일보다 먼저 다녀옴": (order_sd([_cycle("c1", 1, 14, ((1, 10),), completed_date=at(7)[:10]), _cycle("c2", 15)], TWO_LOG),
                    [attachment("next", 8, "a"), attachment("old", 2, "a")], ["next"]),
    "다시 접수할 때 지난 도면이 새 줄로 옮겨짐": (order_sd(TWO, TWO_LOG), [attachment("old", 2, "b"), attachment("new", 15, "b")], ["new"]),
    "방문일을 미루고 아직 안 감": (order_sd([_cycle("c1", 1, 10, ((1, 9), (8, 20))), _cycle("c2", 15)], TWO_LOG), [attachment("maybe", 2, "a")], ["maybe"]),
    "방문을 푼 뒤 닫음": (order_sd([_cycle("c1", 1, 10, ((1, 9), (8, None))), _cycle("c2", 15)], TWO_LOG), [attachment("maybe", 2, "a")], ["maybe"]),
    "방문 없이 종료한 건": (order_sd([_cycle("c1", 1, 10, ((1, 9),), no_visit={"reason": "x"}), _cycle("c2", 15)], TWO_LOG),
                   [attachment("maybe", 2, "a")], ["maybe"]),
}
