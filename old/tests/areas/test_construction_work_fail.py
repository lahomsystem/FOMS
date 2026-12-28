"""시공 불가가 옛 코드와 새 코드에서 똑같다. 단계를 되돌리는 것과 생산 중 방문만 닫는 것을 모두 본다."""
from __future__ import annotations

import uuid
from functools import partial
from typing import Any

import pytest

from foms.areas.construction_work.schemas.policy import REWORK_STAGE_MAP
from foms.core.order_doc import RevisionError
from foms.services.orders import remake_state
from tests.domains.test_item_construction_done_api import visit_history  # noqa: F401 - 준비물
from tests.support.construction_work_compare import Ask, Both, ask_about_order, split_items, today
from tests.support.construction_work_paths import patch_target
from tests.support.users import make_user

pytestmark = pytest.mark.usefixtures("visit_history")

KEY = "11111111-2222-4333-8444-555555555555"
FIRST, SECOND = str(uuid.uuid4()), str(uuid.uuid4())
PHOTOS = {"construction": {"note": "그대로", "evidence": {"before": [1], "after": [2, 3], "signature_att_id": 4}}}
SPLIT = {**PHOTOS, **split_items(FIRST, SECOND)}
ONE_VISIT = {"stage": "PRODUCTION", "doc": SPLIT}


@pytest.fixture
def ask(app: Any, monkeypatch: Any) -> Any:
    """나눠 시공을 켜고, 주문을 만들어 두 코드에 묻고 똑같은지 확인한다."""
    monkeypatch.setenv("FOMS_ITEM_CONSTRUCTION_DONE_ENABLED", "1")
    return partial(ask_about_order, app, monkeypatch)


def _fail(key: str | None = None, **body: Any) -> Ask:
    return Ask("fail", body, key)


def _statuses(both: Both) -> list[int]:
    return [status for status, _body in both.old.replies]


def _codes(both: Both) -> list[Any]:
    return [body.get("code") for _status, body in both.old.replies]


def _order(both: Both) -> dict[str, Any]:
    return both.old.rows["orders"][0]


def _doc(both: Both) -> dict[str, Any]:
    return _order(both)["structured_data"]


# ── 단계를 되돌린다 ────────────────────────────────────────
@pytest.mark.parametrize("started", [False, True])
@pytest.mark.parametrize("again", [False, True], ids=["까닭만", "다시 잡은 날"])
@pytest.mark.parametrize("reason", [*REWORK_STAGE_MAP, "처음 보는 까닭"])
def test_each_reason(ask: Any, reason: str, again: bool, started: bool) -> None:
    more = {"detail": "문짝이 휨", "reschedule_date": today(7)} if again else {}
    both = ask([*([Ask("start")] if started else []), _fail(reason=reason, **more)], doc=PHOTOS)
    assert set(_statuses(both)) == {200}
    assert both.old.replies[-1][1]["new_status"] == REWORK_STAGE_MAP.get(reason, "CONSTRUCTION")
    assert len(_doc(both)["construction_fail_history"]) == 1
    if more:
        assert _doc(both)["schedule"]["construction"]["date"] == today(7)
        assert _doc(both)["schedule"]["construction"]["rescheduled"] is True
    assert [row["status"] for row in both.old.rows["order_construction_attempts"]] == ["REWORKED"] * started


def test_without_a_reason(ask: Any) -> None:
    both = ask([Ask("start"), _fail(), Ask("start"), _fail(detail="비가 옴")])
    assert _statuses(both) == [200] * 4
    assert [row["reason"] for row in _doc(both)["construction_fail_history"]] == ["site_issue"] * 2


def test_split_order_moves_only_that_day(ask: Any) -> None:
    both = ask([Ask("start"), _fail(reason="site_issue", reschedule_date=today(3))], doc=SPLIT)
    assert _statuses(both) == [200, 200]


@pytest.mark.parametrize("day", ["언젠가", 20261201])
def test_strange_new_day(ask: Any, day: Any) -> None:
    ask([_fail(reschedule_date=day)])


def test_same_key_twice(ask: Any) -> None:
    one = _fail(KEY, reason="site_issue", detail="비가 옴")
    both = ask([Ask("start"), one, one, _fail(KEY, reason="site_issue", detail="다름")])
    assert _statuses(both) == [200, 200, 200, 409]
    assert len(_doc(both)["construction_fail_history"]) == 1


# ── 생산 중에 먼저 나간 방문만 닫는다 ──────────────────────
@pytest.mark.parametrize("again", [False, True], ids=["까닭만", "다시 잡은 날"])
@pytest.mark.parametrize("reason", [*REWORK_STAGE_MAP])
def test_visit_while_in_production(ask: Any, reason: str, again: bool) -> None:
    more = {"detail": "길이 막힘", "reschedule_date": today(4)} if again else {}
    both = ask([Ask("start"), _fail(reason=reason, **more)], **ONE_VISIT)
    assert _statuses(both) == [200, 200]
    assert both.old.replies[1][1]["data"]["mode"] == "visit"
    assert _order(both)["erp_stage_code"] == "PRODUCTION"  # 까닭이 무엇이든 단계는 그대로다
    assert _doc(both)["construction"]["evidence"] == {"before": [], "after": []}
    assert "rework_reason" not in _doc(both)["workflow"]


def test_visit_with_the_same_key(ask: Any) -> None:
    one = _fail(KEY, reason="site_issue", detail="길이 막힘")
    both = ask([Ask("start"), one, one, _fail(KEY, reason="drawing_error")], **ONE_VISIT)
    assert _statuses(both) == [200, 200, 200, 409]
    assert both.old.replies[1] == both.old.replies[2]


def test_visit_closed_meanwhile(ask: Any) -> None:
    """갈 길을 고른 뒤 그사이 방문이 닫혔으면 아무것도 저장하지 않는다."""
    both = ask([_fail(reason="site_issue")], **ONE_VISIT,
               arrange=lambda patch: patch.setattr(*patch_target("production_visit_fail_applies"), lambda *_: True))
    assert _codes(both) == ["VISIT_NOT_OPEN"]
    assert both.old.rows["order_events"] == []


# ── 막는 길 · 오류 ─────────────────────────────────────────
@pytest.mark.parametrize("order", [{"stage": "MEASURE"}, ONE_VISIT], ids=["실측 단계", "생산 단계인데 열린 방문이 없음"])
def test_not_under_construction(ask: Any, order: dict[str, Any]) -> None:
    assert _codes(ask([_fail(reason="site_issue")], **order)) == ["INVALID_STAGE"]


def test_not_allowed(ask: Any) -> None:
    assert _statuses(ask([_fail()], user=make_user("maker", role="STAFF", team="PRODUCTION"))) == [403]


@pytest.mark.parametrize("gone", [{"order_id": 987654}, {"deleted": True}])
def test_no_order(ask: Any, gone: dict[str, Any]) -> None:
    assert _statuses(ask([_fail()], **gone)) == [404]


def test_open_remake(ask: Any, monkeypatch: Any) -> None:
    monkeypatch.setenv(remake_state.FLAG, "true")
    cycle = {"cycle_id": "r1", "no": 1, "status": remake_state.MADE, "item_refs": [], "visit": {}}
    both = ask([_fail(reason="drawing_error")], doc={"remake": {"current_cycle_id": "r1", "cycles": [cycle]}})
    assert _codes(both) == [remake_state.REMAKE_ACTIVE_CODE]


@pytest.mark.parametrize("body", [["목록"], {"reason": ["목록"]}, {"reason": {"가": 1}}, "글"])
def test_broken_body(ask: Any, body: Any) -> None:
    assert _statuses(ask([Ask("fail", body)])) == [500]


@pytest.mark.parametrize(("place", "asks", "order"), [
    ("fail_save", [_fail()], {}),
    ("visit_fail_save", [Ask("start"), _fail()], ONE_VISIT),
])
def test_order_changed_by_someone_else(ask: Any, place: str, asks: list[Ask], order: dict[str, Any]) -> None:
    def stale(*_args: Any, **_named: Any) -> None:
        raise RevisionError("그사이 주문이 바뀌었습니다")

    both = ask(asks, **order, arrange=lambda patch: patch.setattr(*patch_target(place), stale))
    assert _statuses(both)[-1] == 409
    assert _codes(both)[-1] == "REVISION_ERROR"


@pytest.mark.parametrize("order", [{}, ONE_VISIT], ids=["단계 되돌림", "방문만"])
def test_save_error(ask: Any, order: dict[str, Any]) -> None:
    both = ask([Ask("start"), _fail(), _fail()], **order, fail_commit=2)
    assert _statuses(both) == [200, 500, 200]  # 되돌렸으니 다시 누르면 된다
