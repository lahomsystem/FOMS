"""여러 주문의 단계를 한꺼번에 바꾸는 주소가 옛 코드와 같은지, 섞인 묶음을 차례를 바꿔 가며 보내 본다."""

from __future__ import annotations

import datetime
import itertools
import random
from collections import Counter
from typing import Any

import pytest
from flask import jsonify

from foms.api.orders import status as old_status
from foms.areas.order_stage.service import status_bulk as new_bulk
from foms.core.db import get_db
from foms.services.common import dashboard_cache
from foms.services.orders.status_constants import BULK_ACTION_STATUS
from tests.areas.order_stage import test_same_t1a as one
from tests.support.item_construction_seed import seed_sd
from tests.support.new_names import name_in

both = one.both
Desk, PUNCH, MISSING = one.Desk, one.PUNCH, 1_049_999
GONE = {"columns": {"deleted_at": datetime.datetime(2026, 1, 2)}}
ITEMS_LEFT = {k: v for k, v in seed_sd("CONSTRUCTION", "partial").items() if k != "workflow"}
#: 한 묶음에 섞어 넣는 주문. 목표에 따라 되기도 하고 막히기도 한다.
KINDS: dict[str, dict[str, Any]] = {
    "실측": {"stage": "MEASURE"},
    "도면": {"stage": "DRAWING"},
    "생산": {"stage": "PRODUCTION"},
    "공정 덜 끝남": {"stage": "PRODUCTION", **one.HALF_MADE},
    "제품 시공이 남음": {"stage": "CONSTRUCTION", **ITEMS_LEFT},
    "CS": {"stage": "CS"},
    "완료": {"stage": "COMPLETED"},
    "초안": {"status": "DRAFT"},
    "휴지통": GONE,
    "보류": {"workflow": one.HELD},
    "AS 열림": {"stage": "MEASURE", "status": "AS_RECEIVED", **one.OPEN_AS},
    "비 ERP": {"columns": {"is_erp_order": False, "structured_data": None}},
    "물류 표시가 남음": {"status": "SCHEDULED",
                  "workflow": {"stage": "MEASURE", "logistics_status": "SCHEDULED"}},
}


@pytest.fixture(autouse=True)
def _own_numbers(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(one, "FIRST_ORDER", 1_040_001)
    monkeypatch.setattr(one, "FIRST_USER", 940_001)
    monkeypatch.setattr(one, "_without_switch_read", _steady)


_plain_log = one._without_switch_read


def _steady(log: list[str]) -> list[str]:
    """여러 주문을 한 번에 저장할 때 잇달아 나가는 일정 읽기를 번호 차례로 놓는다.

    세션이 바뀐 주문을 집합에 담아 두어서, 이 읽기의 차례는 옛 코드끼리 돌려도 그때그때 다르다.
    """
    kept: list[str] = []
    for is_date, lines in itertools.groupby(_plain_log(log), lambda line: "FROM order_schedule_dates" in line):
        kept += sorted(lines) if is_date else lines
    return kept


def _send(d: Desk, ids: Any, to: Any, *, role: str = "ADMIN", key: str | None = None, **more: Any) -> tuple[int, dict]:
    return d.ask({"order_ids": ids, "status": to, **more}, user=d.user(role), key=key, view=one.MANY)


def _mix(d: Desk, order: int) -> list[Any]:
    """섞인 묶음. ``order`` 가 0 이면 적힌 차례, 1 이면 거꾸로, 그 밖에는 섞은 차례다."""
    ids: list[Any] = [d.order(**made) for made in KINDS.values()]
    ids += [MISSING, "글자", None, str(ids[0])]
    if order == 1:
        ids.reverse()
    elif order:
        random.Random(order).shuffle(ids)
    return ids


def _commits(log: list[str]) -> int:
    return sum(line.startswith("커밋") for line in log[log.index("보냄"):])


# ── 섞인 묶음 ─────────────────────────────────────────────────────────


@pytest.mark.parametrize("order", [0, 1, 7])
@pytest.mark.parametrize("more", [{}, {"include_as": True}, PUNCH, {**PUNCH, "include_as": True}],
                         ids=["그냥", "AS 넣기", "뚫기", "뚫고 AS 넣기"])
@pytest.mark.parametrize("target", [s for s in BULK_ACTION_STATUS if s != "DELETED"])
def test_mixed(both: one.Both, target: str, more: dict, order: int) -> None:
    (code, body), rows, log = both(lambda d: _send(d, _mix(d, order), target, **more))
    if "updated" not in body:
        assert code in (404, 409)  # 하나가 실패해 묶음 전체를 멈췄다
        return
    assert code in (200, 403, 409)
    lines = Counter("ADMIN_OVERRIDE_USED" in row for row in rows.get("order_events", []))
    assert not lines[True] or "override_reason" in more
    assert _commits(log) >= 1


def test_mixed_counts(both: one.Both) -> None:
    """바꾼 수와 못 바꾼 까닭 글이 주문마다 맞는다. 커밋은 끝에 한 번이다."""
    (code, body), rows, log = both(lambda d: _send(d, _mix(d, 0), "DRAWING"))
    first = 1_040_001
    ids = dict(zip(KINDS, range(first, first + len(KINDS)), strict=True))
    assert (code, body["success"], _commits(log)) == (200, True, 1)
    assert body["blocked_as_orders"] == [{"order_id": ids["AS 열림"], "status": "AS_RECEIVED"}]
    assert body["blocked_unpromoted_draft"] == [ids["초안"]]
    assert {ids["생산"], ids["CS"], ids["완료"]} <= set(body["blocked_override_required"])
    assert "역행/건너뛰기로 차단됨" in body["message"] and "AS 상태 1건 제외" in body["message"]
    assert body["updated"] == len(rows["security_logs"]) > 0


#: 이름 → (심을 주문, 목표, 답 번호, 주문이 담길 목록)
ALONE: dict[str, tuple[str, str, int, str | None]] = {
    "역행": ("생산", "MEASURE", 403, "blocked_override_required"),
    "초안": ("초안", "DRAWING", 409, "blocked_unpromoted_draft"),
    "AS": ("AS 열림", "DRAWING", 403, "blocked_as_orders"),
    "공정": ("공정 덜 끝남", "CONSTRUCTION", 409, "blocked_steps_incomplete"),
    "남은 제품": ("제품 시공이 남음", "CS", 409, "blocked_items_construction_open"),
    "완료에 물류 값": ("완료", "SCHEDULED", 409, "blocked_completed"),
    "완료 단추로": ("CS", "COMPLETED", 200, "blocked_use_cs_complete"),
    "없는 주문": ("", "DRAWING", 200, None),
}


@pytest.mark.parametrize("name", list(ALONE))
def test_one_reason_only(both: one.Both, name: str) -> None:
    """한 까닭으로만 막히면 그 목록 · 글 · 번호로 답한다. 완료 단추로 해야 하는 것뿐이면 성공이라 답한다."""
    kind, target, want, where = ALONE[name]
    (code, body), _, _ = both(lambda d: _send(d, [d.order(**KINDS[kind])] if kind else [MISSING], target))
    assert (code, body["updated"]) == (want, 0), body
    filled = [k for k, v in body.items() if k.startswith("blocked_") and v]
    assert filled == ([where] if where else [])
    assert bool(body.get("message")) == bool(where)


@pytest.mark.parametrize("pair", [("생산", "초안"), ("AS 열림", "초안"), ("생산", "AS 열림"), ("초안", "비 ERP")])
def test_two_reasons(both: one.Both, pair: tuple[str, str]) -> None:
    both(lambda d: _send(d, [d.order(**KINDS[k]) for k in pair], "MEASURE"))
    both(lambda d: _send(d, [d.order(**KINDS[k]) for k in reversed(pair)], "MEASURE"))


@pytest.mark.parametrize("name", ["AS 열림", "물류 표시가 남음", "보류", "비 ERP"])
@pytest.mark.parametrize("target", [
    code for code in ("DRAWING", "AS_RECEIVED", "AS_COMPLETED", "SCHEDULED", "ON_HOLD") if code in BULK_ACTION_STATUS
])
def test_marks_beside_stage(both: one.Both, name: str, target: str) -> None:
    both(lambda d: _send(d, [d.order(**KINDS[name]), d.order()], target, include_as=True))


def test_as_kept(both: one.Both) -> None:
    (code, body), _, _ = both(lambda d: _send(d, [d.order(**KINDS["AS 열림"])], "DRAWING", include_as=True))
    assert (code, body["updated"], body["as_overlay_kept"]) == (200, 1, [1_040_001])
    assert "AS 표시는 그대로 남습니다" in body["message"]


def test_kept_and_held_together(both: one.Both, monkeypatch: pytest.MonkeyPatch) -> None:
    """AS 표시를 남긴 주문과 보류한 주문이 섞여 있어도 안내 글의 차례가 같다. 보류 글이 맨 뒤다."""
    monkeypatch.setenv("FOMS_ORDER_HOLD", "1")
    kinds = ["AS 열림", "보류", "실측", "생산"]
    (code, body), _, _ = both(lambda d: _send(d, [d.order(**KINDS[k]) for k in kinds], "DRAWING", include_as=True))
    assert (code, body["updated"], body["as_overlay_kept"]) == (200, 2, [1_040_001]), body
    assert body["message"].endswith("AS 표시는 그대로 남습니다. 1건은 보류 중이라 바꾸지 않았습니다."), body["message"]


# ── 뚫기와 완료 ──────────────────────────────────────────────────────


@pytest.mark.parametrize("role", ["STAFF", "MANAGER", "ADMIN"])
@pytest.mark.parametrize("punch", [PUNCH, {"admin_override": True}, {"admin_override": "yes"}])
def test_who_may_punch(both: one.Both, role: str, punch: dict) -> None:
    (code, _), rows, _ = both(lambda d: _send(d, [d.order("PRODUCTION")], "MEASURE", role=role, **punch))
    assert ("ADMIN_OVERRIDE_DENIED" in str(rows.get("security_logs"))) == (
        punch != {"admin_override": "yes"} and code != 200 or role != "ADMIN" and punch is PUNCH)
    assert (code == 200) == (role == "ADMIN" and punch is PUNCH)


@pytest.mark.parametrize("kinds", [["CS"], ["CS", "생산"], ["생산", "CS", "실측"], ["완료", "CS"]])
def test_punched_completion(both: one.Both, kinds: list[str]) -> None:
    (code, body), rows, _ = both(lambda d: _send(d, [d.order(**KINDS[k]) for k in kinds], "COMPLETED", **PUNCH))
    assert code == 200 and "ADMIN_OVERRIDE_USED" in str(rows["order_events"]), body


def test_completion_fails_midway(both: one.Both) -> None:
    """둘째 주문의 완료가 거절되면 앞 주문까지 되감고 그 답을 준다."""
    def story(d: Desk) -> Any:
        count, real = iter(range(99)), d.status_module.complete_order_as_cs
        refusal = {"success": False, "message": "둘째는 못 끝냄"}

        def second_refused(*args: Any, **kwargs: Any) -> Any:
            if next(count) == 0:
                return real(*args, **kwargs)
            return (refusal if d.is_new else jsonify(refusal)), 409

        d.patch.setattr(d.status_module, "complete_order_as_cs", second_refused)
        ids = [d.order("CS"), d.order("CS")]
        answer = _send(d, ids, "COMPLETED", **PUNCH)
        return answer, [d.saved(i).status for i in ids]

    ((code, body), saved), _, _ = both(story)
    assert (code, saved) == (409, ["CS", "CS"]), body


# ── 휴지통으로 보내기 ─────────────────────────────────────────────────


@pytest.mark.parametrize("role", ["STAFF", "MANAGER", "ADMIN"])
def test_delete_role(both: one.Both, role: str) -> None:
    (code, _), _, _ = both(lambda d: _send(d, [d.order(), d.order("CS")], "DELETED", role=role))
    assert code == (403 if role == "STAFF" else 200)


@pytest.mark.parametrize("name", ["없는 주문 뒤", "없는 주문 앞", "휴지통에 있음", "같은 번호 둘", "초안", "AS 열림"])
def test_delete_mixed(both: one.Both, name: str) -> None:
    def story(d: Desk) -> Any:
        first = d.order()
        ids = {"없는 주문 뒤": lambda: [first, MISSING], "없는 주문 앞": lambda: [MISSING, first],
               "휴지통에 있음": lambda: [first, d.order(**GONE)], "같은 번호 둘": lambda: [first, first],
               "초안": lambda: [d.order(**KINDS["초안"]), first],
               "AS 열림": lambda: [d.order(**KINDS["AS 열림"]), first]}[name]()
        return _send(d, ids, "DELETED"), d.saved(first).status

    ((code, _), saved), _, _ = both(story)
    if "없는 주문" in name:
        assert (code, saved) == (404, "MEASURE")  # 하나도 지우지 않는다


@pytest.mark.parametrize("versions", [None, [], {}, {"글자": 1}, {"first": "글자"}, {"first": 1}, {"second": 99},
                                      {"first": 99, "second": 1}])
def test_delete_versions(both: one.Both, versions: Any) -> None:
    def story(d: Desk) -> Any:
        ids = {"first": d.order(), "second": d.order()}
        sent = ({str(ids.get(k, k)): v for k, v in versions.items()} if isinstance(versions, dict) else versions)
        answer = _send(d, list(ids.values()), "DELETED", versions=sent)
        return answer, [d.saved(i).status for i in ids.values()]

    ((code, _), saved), _, _ = both(story)
    if 99 in (versions.values() if isinstance(versions, dict) else []):
        assert (code, saved) == (409, ["MEASURE", "MEASURE"])


@pytest.mark.parametrize("missing", [False, True])
def test_delete_clears_lists_after_commit(both: one.Both, missing: bool) -> None:
    """현황 목록을 비우는 일은 커밋한 뒤에 한 번만 한다. 지우지 못했으면 비우지 않는다."""
    def story(d: Desk) -> Any:
        cleared: list[Any] = []
        d.patch.setattr(dashboard_cache, "invalidate_dashboard_caches_after_delete_transition",
                        lambda source: cleared.append((source, get_db()().in_transaction())))
        ids = [d.order(), d.order()] + ([MISSING] if missing else [])
        return _send(d, ids, "DELETED"), cleared

    (_, cleared), _, _ = both(story)
    assert cleared == ([] if missing else [("order_bulk_delete", False)])


@pytest.mark.parametrize("flag", [True, False, 1, "true", "yes", None])
def test_include_as_must_be_true(both: one.Both, flag: Any) -> None:
    """AS 주문은 ``include_as`` 가 참(true)일 때만 넣는다. 비슷한 글자나 숫자로는 안 된다."""
    (_, body), _, _ = both(
        lambda d: _send(d, [d.order(**KINDS["AS 열림"]), d.order()], "DRAWING", include_as=flag))
    assert bool(body["blocked_as_orders"]) is (flag is not True)


# ── 본문 · 열쇠 · 사람 ────────────────────────────────────────────────

BODIES: dict[str, Any] = {
    "빈 본문": {}, "번호가 글자": {"order_ids": "12", "status": "DRAWING"}, "빈 목록": {"order_ids": [], "status": "DRAWING"},
    "상태 없음": {"order_ids": [MISSING]}, "모르는 상태": {"order_ids": [MISSING], "status": "WRONG"},
    "읽히는 번호 없음": {"order_ids": ["가", None, {}], "status": "DRAWING"},
    "읽히는 번호 없이 지우기": {"order_ids": ["가"], "status": "DELETED"},
    "상태가 숫자": {"order_ids": [MISSING], "status": 3}, "목록 본문": [1], "빈칸 붙은 상태": {"order_ids": [MISSING], "status": " DRAWING "},
}


@pytest.mark.parametrize("name", list(BODIES))
def test_bodies(both: one.Both, name: str) -> None:
    (code, body), _, _ = both(lambda d: d.ask(BODIES[name], user=d.user(), view=one.MANY))
    assert code == {"상태가 숫자": 500, "목록 본문": 500, "빈칸 붙은 상태": 200}.get(name, 400), body


@pytest.mark.parametrize("raw", ["{깨짐", "", "null"])
def test_broken_body(both: one.Both, raw: str) -> None:
    both(lambda d: d.ask(user=d.user(), raw=raw, view=one.MANY))


@pytest.mark.parametrize("role", ["VIEWER", "STAFF", "MANAGER", None])
def test_who_asks(both: one.Both, role: str | None) -> None:
    both(lambda d: d.ask({"order_ids": [d.order()], "status": "DRAWING"}, user=d.user(role) if role else None,
                         view=one.MANY))


@pytest.mark.parametrize("target", ["DRAWING", "SCHEDULED", "AS_RECEIVED", "COMPLETED"])
def test_key_is_shared(both: one.Both, target: str) -> None:
    """머리글 열쇠 하나를 묶음이 나눠 쓴다. 본문의 열쇠는 보지 않고, 물류와 완료는 열쇠를 쓰지 않는다."""
    def story(d: Desk) -> Any:
        more = PUNCH if target == "COMPLETED" else {}
        ids = [d.order(), d.order()]
        return (_send(d, ids, target, key="one-key", **more), _send(d, ids, target, key="one-key", **more),
                _send(d, [d.order(), d.order()], target, idempotency_key="body-key", **more))

    ((code, _), _, last), rows, _ = both(story)
    assert (code, last[0]) == (409 if target == "DRAWING" else 200, 200)
    assert "body-key" not in str(rows.get("order_mutation_receipts"))


# ── 멈추는 때 ─────────────────────────────────────────────────────────


@pytest.mark.parametrize("name", ["_bulk_audit", "marks_by_order", "is_unpromoted_draft"])
def test_breaks_midway(both: one.Both, name: str) -> None:
    """둘째 주문에서 예외가 나면 앞 주문도 되감고 500 과 기록을 남긴다."""
    def story(d: Desk) -> Any:
        module = new_bulk if d.is_new else old_status
        here = name_in(module, name)
        count, real = iter(range(99)), getattr(module, here)
        last = 0 if name == "marks_by_order" else 1
        d.patch.setattr(module, here, lambda *a, **k: one._boom() if next(count) == last else real(*a, **k))
        ids = [d.order("PRODUCTION"), d.order("PRODUCTION")]
        return _send(d, ids, "CONSTRUCTION", **PUNCH), [d.saved(i).status for i in ids]

    ((code, _), saved), _, log = both(story)
    assert (code, saved) == (500, ["PRODUCTION", "PRODUCTION"])
    assert any("bulk_update_order_status 실패" in line for line in log)


@pytest.mark.parametrize("doc", [None, [], ["줄"], "글", 3])
@pytest.mark.parametrize("target", ["DRAWING", "AS_RECEIVED", "SCHEDULED"])
def test_document_is_not_a_dict(both: one.Both, doc: Any, target: str) -> None:
    both(lambda d: _send(d, [d.order(columns={"structured_data": doc}), d.order()], target, include_as=True))
