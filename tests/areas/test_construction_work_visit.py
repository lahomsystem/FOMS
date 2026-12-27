"""제품별로 나눠 시공하는 주문의 [시공 완료]와 제품 목록이 옛 코드와 새 코드에서 똑같다.

같은 자료에 같은 요청을 보내 답, 모든 표의 줄, 저장과 알림의 차례를 견준다.
"""
from __future__ import annotations

import os
import uuid
from functools import partial
from typing import Any

import pytest

from db import db_session
from foms.core.order_doc import RevisionError
from foms.services.orders.order_transition_service import StageConflictError
from models import User
from tests.domains.test_item_construction_done_api import visit_history  # noqa: F401 - 준비물
from tests.support.construction_work_compare import (
    AREA,
    Ask,
    Both,
    ask_about_order,
    installer,
    make_order,
    split_items,
    today,
)
from tests.support.construction_work_paths import patch_target
from tests.support.order_test_helpers import make_construction_attachment
from tests.support.users import make_user

pytestmark = pytest.mark.usefixtures("visit_history")

KEY = "11111111-2222-4333-8444-555555555555"
FORCE = {"admin_override": True, "override_reason": "현장에서 확인함"}
READY = {"construction": {"evidence": {"before": [9000], "after": [9001, 9002], "signature_att_id": 9003}}}
FIRST, SECOND = str(uuid.uuid4()), str(uuid.uuid4())
SPLIT = {**READY, **split_items(FIRST, SECOND)}
HELD = {"workflow": {"stage": "CONSTRUCTION", "hold": {"active": True, "reason": "자재 없음"}}}
OPEN_AS = {"as_lifecycle": {"current_cycle_id": "c1", "cycles": [{"cycle_id": "c1", "transitions": []}]}}
NO_PHOTO_CHECK = "FOMS_CONSTRUCTION_GATE_ENABLED"
NOTICES = ["visit_notify_partner", "visit_notify_done"]


@pytest.fixture
def ask(app: Any, monkeypatch: Any) -> Any:
    """나눠 시공을 켜고, 주문을 만들어 두 코드에 묻고 똑같은지 확인한다."""
    monkeypatch.setenv("FOMS_ITEM_CONSTRUCTION_DONE_ENABLED", "1")
    return partial(ask_about_order, app, monkeypatch, **{"doc": SPLIT})


def _done(*refs: Any, key: str | None = None, **body: Any) -> Ask:
    return Ask("complete", {"done_item_uids": list(refs), **body}, key)


def _admin() -> User:
    return make_user("boss", role="ADMIN", team="CS")


def _no_photo_check(patch: Any) -> None:
    patch.setenv(NO_PHOTO_CHECK, "0")


def _statuses(both: Both) -> list[int]:
    return [status for status, _body in both.old.replies]


def _codes(both: Both) -> list[Any]:
    return [body.get("code") for _status, body in both.old.replies]


def _modes(both: Both) -> list[str]:
    return [body["data"]["mode"] for _status, body in both.old.replies]


def _events(both: Both) -> list[str]:
    return [row["event_type"] for row in both.old.rows["order_events"]]


def _notices(both: Both) -> list[str]:
    return [step[0] for step in both.old.steps if isinstance(step, list)]


def _attempts(both: Both) -> list[dict[str, Any]]:
    return both.old.rows["order_construction_attempts"]


def _order(both: Both) -> dict[str, Any]:
    return both.old.rows["orders"][0]


# ── 일부만 끝냄 ────────────────────────────────────────────
@pytest.mark.parametrize("note", ["", " 문짝은 다음에 " * 20], ids=["말 없음", "긴 말"])
@pytest.mark.parametrize("stage", ["CONSTRUCTION", "PRODUCTION"])
def test_part_of_the_items(ask: Any, stage: str, note: str) -> None:
    both = ask([_done(FIRST, completion_note=note)], stage=stage)
    assert _modes(both) == ["visit"]
    assert _notices(both) == []  # 주문이 끝난 것은 아니라서 알리지 않는다
    assert _order(both)["erp_stage_code"] == stage
    assert {"ITEM_CONSTRUCTION_DONE", "CONSTRUCTION_VISIT_DONE"} <= set(_events(both))
    [attempt] = _attempts(both)  # [시공 시작]을 안 눌렀어도 방문 기록이 남는다
    assert (attempt["status"], attempt["evidence"]["visit"]["item_uids"]) == ("VISITED", [FIRST])
    assert _order(both)["structured_data"]["construction"]["evidence"] == {"before": [], "after": []}


def test_part_of_the_items_after_start(ask: Any) -> None:
    both = ask([Ask("start"), _done(FIRST), Ask("start"), _done(SECOND)], arrange=_no_photo_check)
    assert _statuses(both) == [200] * 4
    assert [row["status"] for row in _attempts(both)] == ["VISITED", "COMPLETED"]
    assert _notices(both) == NOTICES


def test_items_without_a_number(ask: Any) -> None:
    """이름표가 없는 제품은 차례(`idx:N`)로 고른다. 같은 것을 두 번 고르거나 이상한 값이 섞여도 한 번만 센다."""
    items = [{**item, "uid": ""} for item in SPLIT["items"]]
    both = ask([_done(" idx:0 ", "idx:0", None, True, ["목록"])], doc={**SPLIT, "items": items})
    assert _statuses(both) == [200]


# ── 마지막 방문 ────────────────────────────────────────────
@pytest.mark.parametrize("note", ["", " 다 끝냄 "])
def test_last_visit(ask: Any, note: str) -> None:
    both = ask([_done(FIRST, SECOND, completion_note=note)])
    assert _modes(both) == ["complete"]
    assert _notices(both) == NOTICES
    assert _order(both)["erp_stage_code"] == "COMPLETED"
    assert both.old.steps.index("저장") < both.old.steps.index(next(s for s in both.old.steps if isinstance(s, list)))


def test_no_items_left(ask: Any) -> None:
    """제품을 다 끝낸 주문이 아직 시공중이면 고르지 않고 완료한다."""
    done = {uid: {"date": today()} for uid in (FIRST, SECOND)}
    both = ask([Ask("complete")], doc={**SPLIT, "item_construction_done": done})
    assert _statuses(both) == [200]
    assert "ITEM_CONSTRUCTION_DONE" not in _events(both)


# ── 막는 길 ────────────────────────────────────────────────
@pytest.mark.parametrize("user", [installer, _admin])
def test_last_visit_while_in_production(ask: Any, user: Any) -> None:
    """제작이 안 끝났으면 관리자가 넘기려 해도 완료하지 못한다."""
    body = FORCE if user is _admin else {}
    assert _codes(ask([_done(FIRST, SECOND, **body)], stage="PRODUCTION", user=user())) == ["PRODUCTION_NOT_DONE"]


@pytest.mark.parametrize("refs", [(), ([],), (None, True, "  ")])
def test_nothing_chosen(ask: Any, refs: tuple[Any, ...]) -> None:
    both = ask([_done(*refs), Ask("complete"), Ask("complete", {"done_item_uids": FIRST})])
    assert _codes(both) == ["DONE_ITEMS_REQUIRED"] * 3


def test_old_list(ask: Any) -> None:
    both = ask([_done(FIRST), _done(FIRST, SECOND), _done("없는 제품", SECOND)])
    assert _codes(both) == [None, "VISIT_ITEMS_STALE", "VISIT_ITEMS_STALE"]


@pytest.mark.parametrize(("day", "passes"), [
    (0, True), (-13, True), (-14, False), (1, False), ("2026-13-40", False), ("어제", False), ("", True), (None, True),
])
def test_day_of_the_visit(ask: Any, day: Any, passes: bool) -> None:
    both = ask([_done(FIRST, visit_date=today(day) if isinstance(day, int) else day)])
    assert _codes(both) == [None if passes else "VISIT_DATE_OUT_OF_RANGE"]


@pytest.mark.parametrize("refs", [(FIRST,), (FIRST, SECOND)], ids=["일부", "마지막"])
def test_photos_missing(ask: Any, refs: tuple[str, ...]) -> None:
    doc = split_items(FIRST, SECOND)
    both = ask([_done(*refs), _done(*refs, **FORCE)], doc=doc, user=_admin())
    assert _statuses(both) == [400, 200]
    assert _gates(both) == [["EVIDENCE_MISSING"]]


@pytest.mark.parametrize(("doc", "code"), [(HELD, "HOLD_ACTIVE"), (OPEN_AS, "AS_ACTIVE")])
def test_held_order(ask: Any, doc: dict[str, Any], code: str) -> None:
    """보류나 열린 AS 는 주문을 완료할 때만 막는다."""
    asks = [_done(FIRST, SECOND), _done(FIRST), _done(SECOND, **FORCE)]
    both = ask(asks, doc={**SPLIT, **doc}, user=_admin())
    assert _codes(both) == [code, None, None]
    assert _gates(both) == [["EVIDENCE_MISSING", code]]


@pytest.mark.parametrize("refs", [(FIRST,), (FIRST, SECOND)], ids=["일부", "마지막"])
def test_not_under_construction(ask: Any, refs: tuple[str, ...]) -> None:
    both = ask([_done(*refs), _done(*refs, **FORCE)], stage="MEASURE", user=_admin())
    assert _codes(both)[0] == "INVALID_STAGE"
    assert _statuses(both) == [409, 200]
    assert _gates(both) == [["INVALID_STAGE"]]


def _gates(both: Both) -> list[Any]:
    return [row["payload"].get("gates") for row in both.old.rows["order_events"] if "OVERRIDE" in row["event_type"]]


def test_not_allowed(ask: Any) -> None:
    asks = [_done(FIRST), Ask("visit-items", method="GET")]
    assert _statuses(ask(asks, user=make_user("maker", role="STAFF", team="PRODUCTION"))) == [403, 403]
    assert _statuses(ask([_done(FIRST, **FORCE)], user=installer())) == [403]


# ── 되풀이 · 어긋남 · 오류 ─────────────────────────────────
@pytest.mark.parametrize("refs", [(FIRST,), (FIRST, SECOND)], ids=["일부", "마지막"])
def test_same_key_twice(ask: Any, refs: tuple[str, ...]) -> None:
    one = _done(*refs, key=KEY)
    both = ask([one, one, one._replace(body={**one.body, "completion_note": "다름"})])
    assert _statuses(both) == [200, 200, 409]
    assert both.old.replies[0] == both.old.replies[1]
    assert _notices(both) == ([] if len(refs) == 1 else NOTICES)


def test_admin_presses_the_last_visit_twice(ask: Any) -> None:
    both = ask([_done(FIRST, SECOND, key=KEY, **FORCE)] * 2, user=_admin())
    assert _statuses(both) == [200, 200]
    assert both.old.replies[0] == both.old.replies[1]
    assert _notices(both) == NOTICES


@pytest.mark.parametrize("error", [RevisionError("그사이 주문이 바뀌었습니다"), StageConflictError("MAIN", "CONSTRUCTION", "CS")])
@pytest.mark.parametrize(("refs", "place"), [((FIRST,), "visit_save"), ((FIRST, SECOND), "visit_complete_save")])
def test_order_changed_by_someone_else(ask: Any, refs: tuple[str, ...], place: str, error: Exception) -> None:
    def stale(*_args: Any, **_named: Any) -> None:
        raise error

    both = ask([_done(*refs)], arrange=lambda patch: patch.setattr(*patch_target(place), stale))
    assert _statuses(both)[0] in (409, 500)
    assert _events(both) == []
    assert _notices(both) == []


@pytest.mark.parametrize("refs", [(FIRST,), (FIRST, SECOND)], ids=["일부", "마지막"])
def test_save_error(ask: Any, refs: tuple[str, ...]) -> None:
    both = ask([_done(*refs), _done(*refs)], fail_commit=1)
    assert _statuses(both) == [500, 200]  # 되돌렸으니 다시 누르면 된다
    assert both.old.steps[:3] == ["complete", "저장 오류", "되돌림"]


# ── 지난 방문의 사진 ───────────────────────────────────────
def test_photo_of_a_closed_visit(ask: Any) -> None:
    """닫힌 방문의 사진은 다음 방문의 증빙으로 다시 쓰지 못한다."""
    order = make_order("CONSTRUCTION", "CONSTRUCTION", split_items(FIRST, SECOND))
    photos = [make_construction_attachment(order.id, f"{name}.jpg") for name in ("after1", "after2", "sign", "new")]
    asks = [Ask("evidence", {"kind": kind, "attachment_id": photo})
            for kind, photo in zip(("after", "after", "signature"), photos)]
    again = [Ask("evidence", {"kind": "after", "attachment_id": photo}) for photo in (photos[0], photos[2], photos[3])]
    both = ask([*asks, _done(FIRST), *again], order=order)
    assert [status == 200 for status in _statuses(both)] == [True] * 4 + [False, False, True]


# ── 제품 목록 ──────────────────────────────────────────────
@pytest.mark.parametrize("query", ["", "?date=2030-01-05", "?date=2026-1-1", "?date=어제"])
def test_item_list(ask: Any, query: str) -> None:
    both = ask([Ask("visit-items" + query, method="GET"), _done(FIRST), Ask("visit-items" + query, method="GET")])
    assert _statuses(both)[0] == (400 if "어제" in query else both.old.replies[0][0])


def test_item_list_when_switched_off(ask: Any) -> None:
    both = ask([Ask("visit-items", method="GET"), _done(FIRST)],
               arrange=lambda patch: patch.setenv("FOMS_ITEM_CONSTRUCTION_DONE_ENABLED", "0"))
    assert _statuses(both) == [200, 200]


@pytest.mark.parametrize("gone", [{"order_id": 987654}, {"deleted": True}])
def test_no_order(ask: Any, gone: dict[str, Any]) -> None:
    assert _statuses(ask([Ask("visit-items", method="GET"), _done(FIRST)], **gone)) == [404, 404]


def test_only_my_items(ask: Any) -> None:
    """시공자를 제품마다 나눈 주문이면 시공팀에게는 자기 제품만 보인다."""
    me = installer()
    items = [{**SPLIT["items"][0], "construction_date": today(), "construction_workers": [me.name]},
             {**SPLIT["items"][1], "construction_workers": ["김철수"]}]
    both = ask([Ask("visit-items", method="GET")], doc={**SPLIT, "items": items}, user=me)
    assert _statuses(both) == [200]


# ── 새 주소는 새 코드만 쓴다 ───────────────────────────────
def test_new_address_does_not_run_old_code(ask: Any) -> None:
    from foms.api.construction import item_done, orders, visit_fail
    from foms.services.construction import undo

    old_code = [(undo, "capture"), (undo, "record"), (item_done, "split_complete_response"), (item_done, "_partial_visit"),
                (item_done, "_full_complete"), (orders, "_apply_fail_side_effects"), (visit_fail, "visit_fail_response")]

    def block_old_code(patch: Any) -> None:
        def called(*_args: Any, **_named: Any) -> None:
            raise AssertionError("옛 코드를 불렀다")

        if os.environ.get("FOMS_NEW_AREAS") == AREA:
            for module, name in old_code:
                patch.setattr(module, name, called)

    asks = [_done(FIRST), Ask("start"), Ask("fail", {"reason": "site_issue"}), _done(SECOND, **FORCE)]
    both = ask(asks, arrange=block_old_code, user=_admin())
    assert _statuses(both) == [200] * 4
    db_session.remove()
