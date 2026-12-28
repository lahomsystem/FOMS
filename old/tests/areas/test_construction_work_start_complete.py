"""시공 시작과 시공 완료가 옛 코드와 새 코드에서 똑같다.

같은 자료에 같은 요청을 보내 답, 모든 표의 줄, 저장과 알림의 차례를 견준다.
"""
from __future__ import annotations

import itertools
import uuid
from functools import partial
from typing import Any

import pytest

from foms.core.order_doc import RevisionError
from foms.services.orders import remake_state
from models import User
from tests.domains.test_item_construction_done_api import visit_history  # noqa: F401 - 준비물
from tests.support.construction_work_compare import (
    Ask,
    Both,
    ask_about_order,
    installer,
    split_items,
    today,
)
from tests.support.construction_work_paths import patch_target
from tests.support.users import make_user

pytestmark = pytest.mark.usefixtures("visit_history")

KEY = "11111111-2222-4333-8444-555555555555"
FORCE = {"admin_override": True, "override_reason": "현장에서 확인함"}
HELD = {"workflow": {"stage": "CONSTRUCTION", "hold": {"active": True, "reason": "자재 없음"}}}
READY = {"construction": {"evidence": {"before": [], "after": [9001, 9002], "signature_att_id": 9003}}}
FIRST, SECOND = str(uuid.uuid4()), str(uuid.uuid4())


@pytest.fixture
def ask(app: Any, monkeypatch: Any) -> Any:
    """주문을 만들어 두 코드에 묻고 똑같은지 확인한다."""
    return partial(ask_about_order, app, monkeypatch)


def _admin() -> User:
    return make_user("boss", role="ADMIN", team="CS")


def _statuses(both: Both) -> list[int]:
    return [status for status, _body in both.old.replies]


def _codes(both: Both) -> list[Any]:
    return [body.get("code") for _status, body in both.old.replies]


def _events(both: Both) -> list[str]:
    return [row["event_type"] for row in both.old.rows["order_events"]]


def _notices(both: Both) -> list[str]:
    return [step[0] for step in both.old.steps if isinstance(step, list)]


def _attempts(both: Both) -> list[str]:
    return [row["status"] for row in both.old.rows["order_construction_attempts"]]


# ── 되는 길 ────────────────────────────────────────────────
def test_start_then_complete(ask: Any) -> None:
    both = ask([Ask("start", {"note": "시작"}), Ask("complete", {"completion_note": " 잘 끝남 "})])
    assert _statuses(both) == [200, 400]  # 새 방문은 사진 칸이 비어 완료하지 못한다
    assert _attempts(both) == ["IN_PROGRESS"]


@pytest.mark.parametrize("note", ["", " 잘 끝남 " * 30], ids=["짧은 말", "긴 말"])
def test_complete(ask: Any, note: str) -> None:
    both = ask([Ask("complete", {"completion_note": note})], doc=READY)
    assert _statuses(both) == [200]
    assert _notices(both) == ["complete_notify_partner", "complete_notify_done"]
    assert "CONSTRUCTION_COMPLETED" in _events(both)


def test_complete_closes_the_open_attempt(ask: Any) -> None:
    """시작한 방문을 완료하면 방문 기록이 사진과 함께 닫힌다. 사진 문을 꺼도 두 코드가 같다."""
    both = ask([Ask("start"), Ask("complete", {"completion_note": "끝"}), Ask("start")],
               arrange=lambda patch: patch.setenv("FOMS_CONSTRUCTION_GATE_ENABLED", "0"))
    assert _statuses(both) == [200, 200, 409]
    assert _attempts(both) == ["COMPLETED"]


# ── 막는 길 ────────────────────────────────────────────────
@pytest.mark.parametrize("path", ["start", "complete"])
def test_not_allowed(ask: Any, path: str) -> None:
    both = ask([Ask(path)], doc=READY, user=make_user("maker", role="STAFF", team="PRODUCTION"))
    assert _statuses(both) == [403]


@pytest.mark.parametrize("path", ["start", "complete"])
@pytest.mark.parametrize("gone", [{"order_id": 987654}, {"deleted": True}])
def test_no_order(ask: Any, path: str, gone: dict[str, Any]) -> None:
    assert _statuses(ask([Ask(path)], doc=READY, **gone)) == [404]


def test_start_twice_and_wrong_stage(ask: Any) -> None:
    assert _codes(ask([Ask("start"), Ask("start"), Ask("start", FORCE)], user=_admin())) == [None, "ALREADY_STARTED", "ALREADY_STARTED"]
    assert _codes(ask([Ask("start")], stage="MEASURE", user=make_user("other", role="STAFF", team="CONSTRUCTION"))) == ["INVALID_STAGE"]


@pytest.mark.parametrize(("evidence", "missing"), [
    ({}, ["after", "signature"]),
    ({"after": [1], "signature_att_id": 3}, ["after"]),
    ({"after": [1, 2]}, ["signature"]),
])
def test_complete_needs_photos_and_signature(ask: Any, evidence: dict[str, Any], missing: list[str]) -> None:
    both = ask([Ask("complete")], doc={"construction": {"evidence": evidence}})
    assert _statuses(both) == [400]
    assert both.old.replies[0][1]["data"]["missing"] == missing


@pytest.mark.parametrize(("stage", "doc", "code"), [
    ("MEASURE", {}, "INVALID_STAGE"),
    ("CONSTRUCTION", HELD, "HOLD_ACTIVE"),
    ("CONSTRUCTION", {"as_lifecycle": {"current_cycle_id": "c1", "cycles": [{"cycle_id": "c1", "transitions": []}]}},
     "AS_ACTIVE"),
])
def test_complete_gates(ask: Any, stage: str, doc: dict[str, Any], code: str) -> None:
    assert _codes(ask([Ask("complete")], stage=stage, doc={**READY, **doc})) == [code]


@pytest.mark.parametrize(("days_left", "passes"), [(None, False), (1, False), (0, True)], ids=["날짜가 없음", "내일", "오늘"])
def test_complete_waits_for_remake(ask: Any, monkeypatch: Any, days_left: Any, passes: bool) -> None:
    monkeypatch.setenv(remake_state.FLAG, "true")
    visit = {} if days_left is None else {"date": today(days_left), "workers": ["이영희"]}
    cycle = {"cycle_id": "r1", "no": 1, "status": remake_state.MADE, "item_refs": [], "visit": visit}
    both = ask([Ask("complete", FORCE)], doc={**READY, "remake": {"current_cycle_id": "r1", "cycles": [cycle]}}, user=_admin())
    assert _codes(both) == [None if passes else remake_state.REMAKE_GATE_CODE]


# ── 관리자 넘기기 ──────────────────────────────────────────
def test_admin_override(ask: Any) -> None:
    both = ask([Ask("start", FORCE), Ask("complete", FORCE)], stage="PRODUCTION", user=_admin())
    assert _statuses(both)[0] == 200
    assert "ADMIN_OVERRIDE" in " ".join(_events(both))


def test_admin_override_skips_photos_and_hold(ask: Any) -> None:
    both = ask([Ask("complete", FORCE)], doc=HELD, user=_admin())
    assert _statuses(both) == [200]
    gates = [row["payload"].get("gates") for row in both.old.rows["order_events"] if "OVERRIDE" in row["event_type"]]
    assert gates == [["EVIDENCE_MISSING", "HOLD_ACTIVE"]]


@pytest.mark.parametrize("path", ["start", "complete"])
@pytest.mark.parametrize("who", [installer, _admin])
@pytest.mark.parametrize("reason", ["현장에서 확인함", "", None, 3])
def test_override_refused_or_not(ask: Any, path: str, who: Any, reason: Any) -> None:
    both = ask([Ask(path, {"admin_override": True, "override_reason": reason})], doc=READY, user=who())
    assert (_statuses(both) == [200]) == (who is _admin and reason in ("현장에서 확인함", 3))


# ── 되풀이 · 어긋남 · 오류 ─────────────────────────────────
@pytest.mark.parametrize("in_body", [False, True])
@pytest.mark.parametrize("path", ["start", "complete"])
def test_same_key_twice(ask: Any, path: str, in_body: bool) -> None:
    one = Ask(path, {"idempotency_key": KEY}) if in_body else Ask(path, {}, KEY)
    both = ask([one, one, one._replace(body={**one.body, "note": "다름"})], doc=READY)
    # 완료는 주문이 이미 완료 단계라서, 되풀이인지 보기 전에 단계 검사에서 막힌다.
    assert _statuses(both) == ([200, 200, 409] if path == "start" else [200, 409, 409])
    assert _codes(both)[2] == ("IDEMPOTENCY_KEY_CONFLICT" if path == "start" else "INVALID_TRANSITION")
    assert _notices(both).count("complete_notify_done") == (path == "complete")
    assert len(_attempts(both)) == (path == "start")


@pytest.mark.parametrize("path", ["start", "complete"])
def test_admin_presses_twice(ask: Any, path: str) -> None:
    """관리자 넘기기는 단계 검사를 건너뛰므로 같은 열쇠로 다시 보낸 완료도 앞 결과를 그대로 받는다."""
    both = ask([Ask(path, FORCE, KEY)] * 2, doc=READY, user=_admin())
    assert _statuses(both) == [200, 200]
    assert _notices(both).count("complete_notify_done") == (path == "complete")


@pytest.mark.parametrize(("path", "place"), [("start", "start_save"), ("complete", "complete_save")])
def test_order_changed_by_someone_else(ask: Any, path: str, place: str) -> None:
    def stale(*_args: Any, **_named: Any) -> None:
        raise RevisionError("그사이 주문이 바뀌었습니다")

    both = ask([Ask(path)], doc=READY, arrange=lambda patch: patch.setattr(*patch_target(place), stale))
    assert _statuses(both) == [409]
    assert _codes(both) == ["REVISION_ERROR"]


@pytest.mark.parametrize("path", ["start", "complete"])
def test_save_error(ask: Any, path: str) -> None:
    both = ask([Ask(path), Ask(path)], doc=READY, fail_commit=1)
    assert _statuses(both) == [500, 200]  # 되돌렸으니 다시 누르면 된다
    assert both.old.steps[:3] == [path, "저장 오류", "되돌림"]


@pytest.mark.parametrize("path", ["start", "complete"])
def test_body_is_not_an_object(ask: Any, path: str) -> None:
    assert _statuses(ask([Ask(path, ["목록"])], doc=READY)) == [500]


# ── 제품별로 나눠 시공하는 주문 ────────────────────────────
def test_split_visit(ask: Any, monkeypatch: Any) -> None:
    monkeypatch.setenv("FOMS_ITEM_CONSTRUCTION_DONE_ENABLED", "1")
    both = ask([
        Ask("start"),
        Ask("complete", {"done_item_uids": [FIRST]}),
        Ask("complete", {"done_item_uids": [FIRST], "visit_date": today(), **FORCE}, KEY),
        Ask("complete", {"done_item_uids": [FIRST], "visit_date": today(), **FORCE}, KEY),
        Ask("complete", {"done_item_uids": [SECOND], "visit_date": today(), **FORCE}),
    ], doc=split_items(FIRST, SECOND), user=_admin())
    assert _statuses(both) == [200, 400, 200, 200, 200]
    assert _notices(both) == ["visit_notify_partner", "visit_notify_done"]


def test_split_start_while_in_production(ask: Any, monkeypatch: Any) -> None:
    monkeypatch.setenv("FOMS_ITEM_CONSTRUCTION_DONE_ENABLED", "1")
    both = ask([Ask("start", {}, KEY), Ask("start", {}, KEY), Ask("fail", {"reason": "site_issue"}, KEY)],
               stage="PRODUCTION", doc=split_items(FIRST, SECOND))
    assert _statuses(both) == [200, 200, 200]


# ── 새 도우미로 부르는 줄만 바꾼 주소 ──────────────────────
def test_fail_address(ask: Any) -> None:
    both = ask([Ask("start"), Ask("fail", {"reason": "product_issue", "detail": "문짝"}, KEY),
                Ask("fail", {"reason": "product_issue", "detail": "문짝"}, KEY), Ask("fail", {"reason": "site_issue"})])
    assert _statuses(both) == [200, 200, 200, 200]


def test_undo_address(ask: Any) -> None:
    seen: list[str] = []

    def last_one(doc: dict[str, Any]) -> dict[str, str]:
        """맨 뒤 처리의 번호. 이미 취소해서 없으면 앞에서 보낸 번호를 다시 보낸다."""
        seen.extend(row["id"] for row in doc["construction"]["undo"])
        return {"undo_id": seen[-1]}

    last = Ask("undo", last_one, KEY)
    def same_numbers(patch: Any) -> None:
        """새 번호가 요청 지문에 들어가므로, 두 코드가 같은 차례로 같은 번호를 받게 한다."""
        count = itertools.count(1)
        patch.setattr(uuid, "uuid4", lambda: uuid.UUID(int=next(count)))

    both = ask([Ask("complete"), last, last, Ask("undo", {})], doc=READY, arrange=same_numbers)
    assert _statuses(both) == [200, 200, 200, 400]
    assert _notices(both)[-2:] == ["undo_notify_partner", "undo_notify_done"]
