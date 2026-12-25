"""도면 바닥 규칙을 옛 함수와 새 함수에 똑같이 시켜 견준다(DB 를 쓰지 않는 것).

값은 씨앗을 정해 놓고 마구 지어낸다. 빈 값 · 틀린 꼴 · 겹치는 값이 자주 나오게 적은 후보에서만 고른다.
"""

from __future__ import annotations

import copy
import json
import random
import uuid
from itertools import count, product
from typing import Any, Callable

import pytest

import app as _app  # noqa: F401 — 옛 모듈끼리 서로 부르는 차례를 앱이 풀어 준다
import foms.areas.drawing_base.service.confirm_cleanup as new_cleanup
import foms.areas.drawing_base.service.confirm_drawing_gate as new_confirm_gate
import foms.areas.drawing_base.service.confirm_partial as new_partial
import foms.areas.drawing_base.service.final_drawing_gate as new_final
import foms.areas.drawing_base.service.order_change_diff as new_diff
import foms.areas.drawing_base.service.order_change_text as new_text
import foms.areas.drawing_base.service.transfer as new_transfer
import foms.areas.drawing_base.service.turn as new_turn
import foms.services.drawing_confirm_cleanup as old_cleanup
import foms.services.notifications.drawing_order_change as old_change
import foms.services.orders.drawing_confirm_partial as old_partial
import foms.services.orders.drawing_transfer as old_transfer
import foms.services.orders.final_drawing_gate as old_final
import foms.web.drawing.workbench as old_turn

ROUNDS = 3000
SCALARS = [None, "", " ", "상담", "(없음)", "1200", " 1200 ", 1200, 0, 2.5, True, False, "가", "나",
           '{"w": "1"}', '[{"spec_width": "3"}]', "[]", "{}", "[깨짐", "{깨짐}", "[1, 2]"]
SIZES = ["spec_width", "spec_depth", "spec_height", "w", "d", "h", "width", "depth", "height"]


def _answer(call: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
    """답이나 멈춘 까닭. 넣은 값을 고쳤는지도 함께 견주게 넣은 값까지 담는다."""
    try:
        out = call(*args, **kwargs)
    except Exception as exc:  # noqa: BLE001 — 멈추는 것까지 같아야 한다
        out = (type(exc).__name__, getattr(exc, "code", None), str(exc))
    return out, args, kwargs


def _same(old: Callable[..., Any], new: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
    """두 함수의 답과, 넣은 값이 어떻게 바뀌었는지가 같은지 본다. 옛 답을 돌려준다."""
    want = _answer(old, *copy.deepcopy(args), **copy.deepcopy(kwargs))
    got = _answer(new, *copy.deepcopy(args), **copy.deepcopy(kwargs))
    assert got == want, (args, kwargs)
    return want[0]


def _some(rnd: random.Random, make: dict[str, Callable[[], Any]], rate: float = 0.6) -> dict[str, Any]:
    """칸을 되는대로 골라 채운 dict."""
    return {name: build() for name, build in make.items() if rnd.random() < rate}


def _value(rnd: random.Random, depth: int = 2) -> Any:
    """글자 · 수 · 목록 · 묶음이 섞인 값."""
    kind = rnd.random()
    if depth == 0 or kind < 0.5:
        return rnd.choice(SCALARS)
    if kind < 0.7:
        return [_value(rnd, depth - 1) for _ in range(rnd.randint(0, 3))]
    names = rnd.sample([*SIZES, "color", "phone", "memo", "모르는칸", "amount"], rnd.randint(0, 4))
    return {name: _value(rnd, depth - 1) for name in names}


def test_display_text_is_the_same() -> None:
    """값을 사람 글로 적는 두 함수."""
    rnd = random.Random(1)
    seen = set()
    for _ in range(ROUNDS):
        value = _value(rnd)
        seen.add(str(_same(old_change.format_value_for_display, new_text.format_value_for_display, value)))
        _same(old_change.format_spec_rows_display, new_text.format_spec_rows_display, value)
    assert len(seen) > 200


def _order_doc(rnd: random.Random) -> dict[str, Any]:
    """주문 문서 하나. 두 문서가 자주 겹치게 후보를 적게 둔다."""
    def pick() -> Any:
        return rnd.choice(SCALARS)

    def person() -> Any:
        return rnd.choice([None, {}, {"name": pick()}, {"name": "가", "phone": pick()}])

    def item() -> Any:
        if rnd.random() < 0.1:
            return rnd.choice([None, "글자 제품", 3])
        fields = ["product_name", "color", "spec", "memo", "options", "spec_rows", "name", *SIZES]
        return {f: _value(rnd, 1) for f in rnd.sample(fields, rnd.randint(0, 6))}

    def day() -> Any:
        return rnd.choice([None, {}, {"date": pick(), "time": pick()}])

    flags = ["urgent", "urgent_reason", "factory2", "self_measure", "special_notes", "memo", "notes", "z칸", "a칸"]
    return _some(rnd, {
        "workflow": lambda: rnd.choice([{}, {"stage": "DRAWING"}, {"stage": "MEASURE"}, None]),
        "drawing_status": lambda: rnd.choice(["PENDING", "IN_PROGRESS", "CONFIRMED"]),
        "drawing_transfer_history": lambda: rnd.choice([[], [{"action": "TRANSFER"}], ["틀린 줄"]]),
        "parties": lambda: _some(rnd, dict.fromkeys(["manager", "customer", "orderer"], person)),
        "site": lambda: _some(rnd, {"address_full": pick, "address_main": pick}),
        "schedule": lambda: rnd.choice([None, "틀림", _some(rnd, dict.fromkeys(["measurement", "construction"], day))]),
        "shipment": lambda: rnd.choice([{}, {"construction_workers": rnd.choice([None, ["가"], ["가", "나"], "다"])}]),
        "items": lambda: rnd.choice([None, "틀림", [item() for _ in range(rnd.randint(0, 3))]]),
        "spec_rows": lambda: _value(rnd, 1),
        "notes": lambda: rnd.choice([None, "글", _some(rnd, dict.fromkeys(
            ["phone_note", "address_note", "measurement_note", "그 밖"], pick))]),
        "flags": lambda: rnd.choice([None, _some(rnd, dict.fromkeys(flags, pick), 0.4)]),
        "payment": lambda: rnd.choice([None, _some(rnd, dict.fromkeys(
            ["deposit", "discount", "free_input", "deposit_confirmed", "balance_confirmed"], pick))]),
    }, 0.75)


def test_order_change_rows_are_the_same() -> None:
    """주문 두 판을 견줘 적는 변경 줄. 줄의 차례도 같아야 한다."""
    rnd = random.Random(2)
    paths: set[str] = set()
    for _ in range(ROUNDS):
        old_doc, new_doc = _order_doc(rnd), _order_doc(rnd)
        if rnd.random() < 0.3:
            new_doc = {**copy.deepcopy(old_doc), **_some(rnd, {"items": lambda: new_doc.get("items")})}
        extra = {name: rnd.choice(SCALARS) for name in (
            "old_notes", "new_notes", "old_is_regional", "new_is_regional",
            "old_construction_type", "new_construction_type")}
        rows = _same(old_change.compute_drawing_relevant_changes, new_diff.compute_drawing_relevant_changes,
                     old_doc, new_doc, **extra)
        paths.update(row["path"] for row in rows if isinstance(row, dict))
    for part in ("items.0", "items.1.spec", "spec_rows", "notes.object", "notes.phone_note", "flags.a칸",
                 "payment.deposit", "schedule.construction.time", "parties.manager.name", "construction_type"):
        assert part in paths, f"{part} 줄이 한 번도 안 나와 견주지 못했다"
    for odd in (None, "글자", []):
        _same(old_change.compute_drawing_relevant_changes, new_diff.compute_drawing_relevant_changes, odd, {})


def test_spec_rows_in_another_key_order_are_not_a_change() -> None:
    """스펙 줄의 칸 차례만 바뀐 저장은 옛것도 새것도 바뀐 것으로 치지 않는다."""
    before = {"spec_rows": [{"width": "1", "height": "2"}]}
    same, other = {"spec_rows": [{"height": "2", "width": "1"}]}, {"spec_rows": [{"height": "3", "width": "1"}]}
    assert _same(old_change.compute_drawing_relevant_changes, new_diff.compute_drawing_relevant_changes, before, same) == []
    assert _same(old_change.compute_drawing_relevant_changes, new_diff.compute_drawing_relevant_changes, before, other)


def _drawing_file(rnd: random.Random) -> Any:
    """도면 파일 한 줄. 시트 신원이 없거나 틀린 것도 섞는다."""
    if rnd.random() < 0.05:
        return rnd.choice([None, "글자"])
    return _some(rnd, {
        "key": lambda: rnd.choice(["k1", "k2", "k3", "k4", " ", None]),
        "filename": lambda: "a.png",
        "sheet_id": lambda: rnd.choice(["s1", "s2", "s3", "지운 시트", "", None, 7]),
        "item_uids": lambda: rnd.choice([None, [], ["u1"], ["u1", "u2"], ["idx:2"], [" u2 ", 3], "틀림"]),
    }, 0.85)


def _drawing_files(rnd: random.Random) -> list[Any]:
    return [_drawing_file(rnd) for _ in range(rnd.randint(0, 5))]


def test_same_sheet_replacement_is_the_same() -> None:
    """같은 시트의 새 판을 옛 자리에 끼우고, 지운 시트의 옛 판을 빼는 일."""
    rnd = random.Random(3)
    dropped = 0
    for _ in range(ROUNDS):
        sheets = [{"id": s} for s in rnd.sample(["s1", "s2", "s3"], rnd.randint(0, 3))]
        doc = rnd.choice([{}, {"drawing_wizard": {"sheets": sheets}}, {"drawing_wizard": {"sheets": sheets}}])
        old_files = _drawing_files(rnd)
        out = _same(old_transfer.replace_same_sheet_files, new_transfer.replace_same_sheet_files,
                    old_files, _drawing_files(rnd), doc)
        dropped += isinstance(out[0], list) and len(out[0]) < len(old_files)
    assert dropped > 100


def test_turn_label_is_the_same() -> None:
    """지금 누구 차례인지. 나올 수 있는 경우를 모두 돈다."""
    statuses = ["PENDING", "in_progress", "TRANSFERRED", "RETURNED", "CONFIRMED", "모름", "", None]
    flags = [True, False]
    for status, assignee, send, receive, gated, handover, rounds in product(
            statuses, flags, flags, flags, flags, ["", "waiting", "ready", "모름"], [0, 2]):
        _same(old_turn._build_drawing_turn, new_turn._build_drawing_turn,
              status, assignee, send, receive, 3, rounds, gated=gated, handover=handover)


def _confirm_doc(rnd: random.Random) -> dict[str, Any]:
    """확정하려는 주문. 취소한 제품 · uid 없는 제품 · 연결 안 된 도면이 섞인다."""
    items = [rnd.choice([{"item_uid": "u1"}, {"item_uid": "u2"}, {"name": "옛 제품"},
                         {"item_uid": "u3", "cancel": {"at": "앞"}}, "글자"]) for _ in range(rnd.randint(0, 4))]
    return {
        "items": rnd.choice([items, items, items, None]),
        "drawing_current_files": _drawing_files(rnd),
        "drawing_wizard": {"sheets": [{"id": "s1", "product_index": 0}, {"id": "s2", "product_index": 9}]},
        **_some(rnd, {"drawing_excluded_files": lambda: [{"key": "옛"}], "flags": lambda: {"urgent": True}}, 0.3),
    }


def _cancels(rnd: random.Random) -> Any:
    if rnd.random() < 0.05:
        return rnd.choice(["틀림", ["틀림"], [{}]])
    return rnd.choice([None, [], [_cancel(rnd) for _ in range(rnd.randint(1, 2))]])


def _cancel(rnd: random.Random) -> dict[str, Any]:
    return {"uid": rnd.choice(["u1", "u2", "idx:0", "idx:1", "idx:2", "u3", "없는것"]),
            "reason": rnd.choice(["customer_change"] * 5 + ["other", "모름"]), "note": rnd.choice(["메모", "", None])}


def _wanted(rnd: random.Random) -> Any:
    keys = rnd.sample(["k1", "k2", "k3", "k4"], rnd.randint(0, 4))
    return rnd.choice([None, None, keys, keys, [*keys, "없는 도면"], [*keys, ""], "틀림"])


def test_partial_confirm_is_the_same(monkeypatch: pytest.MonkeyPatch) -> None:
    """제품별 확정의 계획과 적용. 거절하는 차례까지 견주게 틀린 값 여럿을 한꺼번에 넣는다."""
    rnd = random.Random(4)
    codes: set[Any] = set()
    applied = 0

    def run(module: Any, doc: Any, wanted: Any, cancels: Any) -> Any:
        numbers = count(1)
        monkeypatch.setattr(uuid, "uuid4", lambda: f"새-{next(numbers)}")
        plan = module.plan_partial_confirm(doc, wanted, cancels)
        if plan is None:
            return None
        planned = copy.deepcopy(vars(plan))
        summary = module.apply_partial_confirm(doc, plan, actor_user_id=7, at_iso="지금")
        return planned, summary, vars(plan), json.dumps(doc, ensure_ascii=False)

    for _ in range(ROUNDS * 3):
        args = (_confirm_doc(rnd), _wanted(rnd), _cancels(rnd))
        out = _same(lambda *a: run(old_partial, *a), lambda *a: run(new_partial, *a), *args)
        applied += out is not None and isinstance(out[0], dict)
        if out is not None and isinstance(out[0], str):
            codes.add(out[1])
    assert applied > 300
    assert codes >= {"INVALID_CANCEL_ITEMS", "INVALID_CANCEL_REASON", "CANCEL_NOTE_REQUIRED", "UNKNOWN_ITEM",
                     "ITEM_ALREADY_CANCELLED", "NO_ITEMS_LEFT", "INVALID_FINAL_DRAWINGS", "UNKNOWN_DRAWING",
                     "CANCELLED_ITEM_DRAWING_SELECTED", "NO_FINAL_DRAWING"}


@pytest.mark.parametrize("wanted", [[" k1 "], ["k1", " k2 "], [" ", "k1"], [" 없음 "]])
def test_spaces_around_a_chosen_drawing_are_read_the_same(wanted: list[str]) -> None:
    """고른 도면 이름 앞뒤에 빈칸이 붙어 와도 옛것과 같은 도면을 고른다."""
    doc = {"items": [{"item_uid": "u1"}], "drawing_current_files": [{"key": "k1"}, {"key": "k2"}]}

    def run(module: Any, doc: Any, wanted: Any) -> Any:
        return vars(module.plan_partial_confirm(doc, wanted, []))

    _same(lambda *a: run(old_partial, *a), lambda *a: run(new_partial, *a), doc, wanted)


def test_superseded_keys_are_the_same() -> None:
    """전달 이력에서 새 판에 밀려난 옛 도면을 고르는 일."""
    rnd = random.Random(5)
    found = 0
    for _ in range(ROUNDS):
        history = [rnd.choice(["글자", _some(rnd, {
            "action": lambda: rnd.choice(["TRANSFER", "transfer", "CONFIRM_RECEIPT", "REQUEST_REVISION", None]),
            "files": lambda: rnd.choice([None, _drawing_files(rnd)]),
            "previous_current_files": lambda: _drawing_files(rnd),
        }, 0.85)]) for _ in range(rnd.randint(0, 4))]
        doc = {"drawing_current_files": rnd.choice([None, _drawing_files(rnd)]), "drawing_transfer_history": history}
        found += bool(_same(old_cleanup.superseded_drawing_keys, new_cleanup.superseded_drawing_keys, doc))
    assert found > 500
    _same(old_cleanup.superseded_drawing_keys, new_cleanup.superseded_drawing_keys, "글자")


def test_final_gate_names_are_the_same() -> None:
    """옛 문이 거쳐 내보내던 명령 이름은 원래 자리에서 부른다. 나머지 이름은 모두 그대로 있다."""
    assert set(old_final.__all__) - set(new_final.__all__) == {"DRAWING_GATED_COMMANDS"}
    assert set(new_final.__all__) <= set(old_final.__all__)
    assert new_confirm_gate.DRAWING_GATED_COMMANDS == old_final.DRAWING_GATED_COMMANDS
