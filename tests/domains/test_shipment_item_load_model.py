"""제품별 상차지 — 읽기 규칙 · 저장(만든 공장과 다를 때만) · 도장 · 하루치 요약(출고 탭 상차지 정하기, 2026-12-07).

순수 함수(``foms/services/shipment/item_load.py``)만 본다 — DB 없음. 이름 · uid 는 지어낸 값이다.
되돌리면 실패: 만든 공장이 기본 상차지가 아님 · 같아졌는데 열쇠가 남음 · 도장이 안 지워짐 · 취소 제품이 셈에 듦 ·
모르는 참조가 조용히 지나감 · AS 주문에 상차지가 생김.
"""
from __future__ import annotations

import copy
from types import SimpleNamespace

import pytest

from foms.services.orders.structured_diff import diff_structured
from tests.support.ship_assign_paths import (
    UnknownItemError,
    apply_item_load,
    day_load_summary,
    item_load_lines,
    load_chain_age_seconds,
    load_chain_moves,
    load_places,
    resolve_item_load,
    today_load_plan,
)
from tests.support.ship_assign_paths import ALLOWED_SETTINGS_KEYS

UA, UB, UC = (f"00000000-0000-4000-8000-00000000000{n}" for n in (1, 2, 3))


def _file(code: str, uids: list[str]) -> dict:
    return {"key": f"orders/x/drawing/{code}.png", "filename": f"{code}.png", "sheet_id": f"{code}-s", "item_uids": uids}


def _sd(second: list[str] | None = None, files: list[dict] | None = None, **shipment) -> dict:
    """제품 셋(UA · UB · UC) — ``second`` 에 든 도면 시트는 2공장에서 만든 것."""
    return {
        "items": [{"uid": u, "product_name": n, "spec_width": "2400"}
                  for u, n in ((UA, "가짜아일랜드"), (UB, "가짜화장대"), (UC, "가짜신발장"))],
        "drawing_current_files": files if files is not None else [_file("f0", [UA]), _file("f1", [UB]), _file("f2", [UC])],
        "drawing_factory": {"sheets": {f"{c}-s": 2 for c in (second or [])}, "files": {}},
        "shipment": dict(shipment),
    }


def _order(sd: dict, name: str = "가짜고객", **extra) -> SimpleNamespace:
    return SimpleNamespace(structured_data=sd, customer_name=name, status="CONSTRUCTION", erp_stage_code="CONSTRUCTION", **extra)


# --------------------------------------------------------------------------- #
# 읽기 — 기본 = 만든 공장
# --------------------------------------------------------------------------- #
def test_default_load_is_the_factory_that_made_it() -> None:
    order = _order(_sd(second=["f1"]))
    assert resolve_item_load(order) == {UA: 1, UB: 2, UC: 1}
    assert load_places(order) == [1, 2]


def test_split_drawing_uses_larger_sheet_count_and_tie_gives_one() -> None:
    more_two = _sd(second=["f1", "f2"], files=[_file("f0", [UA]), _file("f1", [UA]), _file("f2", [UA])])
    assert resolve_item_load(_order(more_two))[UA] == 2
    tie = _sd(second=["f1"], files=[_file("f0", [UA]), _file("f1", [UA])])
    assert resolve_item_load(_order(tie))[UA] == 1
    assert resolve_item_load(_order(_sd(files=[])))[UB] == 1  # 묶인 도면 없음


def test_stored_value_wins_and_bad_value_is_ignored() -> None:
    order = _order(_sd(second=["f1"], item_load={UA: 2, UB: 1, UC: 7}))
    assert resolve_item_load(order) == {UA: 2, UB: 1, UC: 1}  # 7 은 없는 것으로 읽는다


def test_cancelled_item_is_not_counted_and_as_or_empty_has_no_places() -> None:
    sd = _sd(second=["f1"], item_load={UC: 2})
    sd["items"][2]["cancel"] = {"reason": "other"}
    order = _order(sd)
    assert UC not in resolve_item_load(order)
    assert load_places(order) == [1, 2]
    assert load_places(_order({"items": []})) == []
    as_order = SimpleNamespace(structured_data=_sd(), status="AS_RECEIVED", erp_stage_code="COMPLETED")
    assert load_places(as_order) == []


def test_item_load_lines_carry_name_load_and_made() -> None:
    lines = item_load_lines(_order(_sd(second=["f1"], item_load={UA: 2})))
    assert [(ln["ref"], ln["load"], ln["made"]) for ln in lines] == [(UA, 2, 1), (UB, 2, 2), (UC, 1, 1)]
    assert lines[0]["name"] == "가짜아일랜드" and isinstance(lines[0]["spec"], str)


# --------------------------------------------------------------------------- #
# 쓰기 — 만든 공장과 다를 때만 적는다 · 도장
# --------------------------------------------------------------------------- #
def test_apply_stores_only_when_different_and_stamps() -> None:
    order = _order(_sd(second=["f1"]))
    before = copy.deepcopy(order.structured_data)
    got = apply_item_load(order, {UA: 2, UB: 2}, " 가짜출고담당 ")
    assert got == {UA: (1, 2)}  # UB 는 이미 2 — 바뀐 것만 돌려준다
    shipment = order.structured_data["shipment"]
    assert shipment["item_load"] == {UA: 2}  # UB 는 만든 공장과 같아서 적지 않는다
    stamp = shipment["load_changed"]
    assert stamp["by_name"] == "가짜출고담당" and stamp["items"] == {UA: [1, 2]} and stamp["at"]
    assert before["shipment"] == {}  # 원본 사본은 그대로(deepcopy 뒤 재대입)


def test_apply_back_to_made_factory_drops_key_and_stamp() -> None:
    order = _order(_sd(second=["f1"]))
    apply_item_load(order, {UA: 2}, "가")
    assert apply_item_load(order, {UA: 1}, "나") == {UA: (2, 1)}
    shipment = order.structured_data["shipment"]
    assert "item_load" not in shipment and "load_changed" not in shipment  # 앞 = 뒤 — 도장도 비어 칸째 지운다


def test_stamp_keeps_first_before_across_changes() -> None:
    order = _order(_sd(second=["f1"]))
    apply_item_load(order, {UA: 2, UC: 2}, "가")
    apply_item_load(order, {UA: 1}, "나")  # UA 는 원래대로 — UC 만 남는다
    stamp = order.structured_data["shipment"]["load_changed"]
    assert stamp["items"] == {UC: [1, 2]} and stamp["by_name"] == "나"
    apply_item_load(order, {UC: 2}, "다")  # 같은 값 — 바뀐 것 없음, 도장 그대로
    assert order.structured_data["shipment"]["load_changed"]["by_name"] == "나"


def test_apply_no_change_leaves_document_untouched() -> None:
    order = _order(_sd(second=["f1"]))
    snapshot = copy.deepcopy(order.structured_data)
    assert apply_item_load(order, {}, "가") == {}
    assert apply_item_load(order, {UA: 1}, "가") == {}
    assert order.structured_data == snapshot


@pytest.mark.parametrize("bad", [{"nope": 1}, {UA: 3}, {UA: None}, {UA: True}, [UA], "x"])
def test_apply_rejects_unknown_ref_and_bad_value(bad) -> None:
    order = _order(_sd(second=["f1"]))
    snapshot = copy.deepcopy(order.structured_data)
    with pytest.raises(ValueError):
        apply_item_load(order, bad, "가")
    assert order.structured_data == snapshot


def test_apply_rejects_cancelled_item_ref() -> None:
    sd = _sd()
    sd["items"][1]["cancel"] = {"reason": "other"}
    with pytest.raises(ValueError):
        apply_item_load(_order(sd), {UB: 2}, "가")


def test_apply_mints_uid_for_old_item_and_accepts_idx_ref() -> None:
    sd = {"items": [{"product_name": "가짜옛장", "spec_width": "2400"}], "shipment": {}}
    order = _order(sd)
    got = apply_item_load(order, {"idx:0": 2}, "가")
    uid = order.structured_data["items"][0]["uid"]
    assert got == {uid: (1, 2)}  # 돌려주는 참조는 달고 난 uid — 알림 합치기가 이 열쇠로 같은 품목을 알아본다
    assert order.structured_data["shipment"]["item_load"] == {uid: 2}
    assert resolve_item_load(order) == {uid: 2}
    assert apply_item_load(order, {"idx:0": 1}, "가") == {uid: (2, 1)}  # 이미 uid 가 달린 품목을 옛 idx 참조로 불러도 받는다
    assert resolve_item_load(order) == {uid: 1}
    with pytest.raises(UnknownItemError):
        apply_item_load(order, {"idx:5": 2}, "가")
    with pytest.raises(ValueError) as bad:
        apply_item_load(order, {"idx:0": 3}, "가")
    assert not isinstance(bad.value, UnknownItemError)


def test_notification_chain_keeps_first_value_and_drops_reverted_items() -> None:
    order = _order(_sd())
    apply_item_load(order, {UA: 2, UB: 2}, "가")
    apply_item_load(order, {UA: 1}, "나")  # UA 는 사슬 처음(1)으로 돌아왔다
    assert load_chain_moves(order) == {UB: (1, 2)}
    assert 0 <= load_chain_age_seconds(order) < 5
    apply_item_load(order, {UB: 1}, "다")
    assert load_chain_moves(order) == {}
    # 60초가 지난 사슬은 이번 변경으로 새로 시작한다
    old = copy.deepcopy(order.structured_data)
    old["shipment"]["load_chain"]["at"] = "2000-01-01T00:00:00+09:00"
    order.structured_data = old
    apply_item_load(order, {UC: 2}, "라")
    assert load_chain_moves(order) == {UC: (1, 2)}
    # 바뀐 것이 없는 저장은 사슬을 만들지 않는다
    fresh = _order(_sd())
    apply_item_load(fresh, {UA: 1}, "가")
    assert "load_chain" not in fresh.structured_data["shipment"]


def test_audit_diff_pairs_items_by_uid_when_an_item_is_inserted_in_the_middle() -> None:
    """품목 사이에 새 품목이 끼어 자리가 밀려도 상차지 바뀜이 엉뚱한 품목에 붙지 않는다."""
    old = _sd(second=["f1"])  # UB 가 2공장 — 자리 1
    old["shipment"]["item_load"] = {UB: 2}
    new = copy.deepcopy(old)
    new["items"].insert(0, {"uid": "00000000-0000-4000-8000-0000000000ff", "product_name": "가짜새장", "spec_width": "900"})
    rows = diff_structured(old, new, max_changes=-1).changes
    assert [r for r in rows if str(r.get("path", "")).endswith(".load")] == []


def test_item_load_imports_in_a_fresh_process() -> None:
    """상단 import 가 순환(``erp_template_filters`` → ``foms.web.auth``)을 만들지 않는다 — 새 프로세스에서 곧바로 불러 본다."""
    import subprocess
    import sys

    code = ("import foms.services.shipment.item_load, foms.services.shipment.writer, "
            "foms.services.notifications.shipment_load_change, foms.services.orders.structured_diff; print('IMPORT_OK')")
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=120,
                          cwd=str(__import__("pathlib").Path(__file__).resolve().parents[2]))
    assert done.returncode == 0 and "IMPORT_OK" in done.stdout, done.stderr[-400:]


def test_writer_allows_item_load_key() -> None:
    assert "item_load" in ALLOWED_SETTINGS_KEYS


def test_audit_diff_reads_resolved_loads() -> None:
    order = _order(_sd(second=["f1"]))
    old = copy.deepcopy(order.structured_data)
    apply_item_load(order, {UA: 2}, "가")
    rows = diff_structured(old, order.structured_data, max_changes=-1).changes
    load_rows = [r for r in rows if str(r.get("path", "")).endswith(".load")]
    assert [(r["path"], r["before"], r["after"]) for r in load_rows] == [("items.0.load", "1공장", "2공장")]
    # 만든 공장으로 되돌리면 "2공장 → 1공장" 으로 읽힌다(열쇠가 지워져도 "없음" 으로 읽히지 않는다)
    back = copy.deepcopy(order.structured_data)
    apply_item_load(order, {UA: 1}, "나")
    rows = diff_structured(back, order.structured_data, max_changes=-1).changes
    assert [(r["path"], r["before"], r["after"]) for r in rows if str(r.get("path", "")).endswith(".load")] == [
        ("items.0.load", "2공장", "1공장")]


# --------------------------------------------------------------------------- #
# 하루치
# --------------------------------------------------------------------------- #
def _day() -> list[SimpleNamespace]:
    one = _order(_sd(), "가짜일호")  # 전부 1
    both = _order(_sd(second=["f1"]), "가짜섞임")  # 1 · 2 · 1
    two = _order(_sd(second=["f0", "f1", "f2"]), "가짜이호")  # 전부 2
    as_order = SimpleNamespace(structured_data=_sd(), customer_name="가짜AS", status="AS_RECEIVED", erp_stage_code="COMPLETED")
    empty = _order({"items": []}, "가짜빈집")
    return [one, both, two, as_order, empty]


def test_day_load_summary_counts_homes_items_and_places() -> None:
    assert day_load_summary(_day()) == {"homes": 3, "items": 9, "one": 2, "two": 2, "both": 1}
    assert day_load_summary([]) == {"homes": 0, "items": 0, "one": 0, "two": 0, "both": 0}


def test_today_load_plan_orders_one_first_and_skips_empty_places() -> None:
    plan = today_load_plan(_day())
    assert plan == [
        {"place": 1, "stops": [{"name": "가짜일호", "count": 3}, {"name": "가짜섞임", "count": 2}]},
        {"place": 2, "stops": [{"name": "가짜섞임", "count": 1}, {"name": "가짜이호", "count": 3}]},
    ]
    only_two = today_load_plan([_order(_sd(second=["f0", "f1", "f2"]), "가짜이호")])
    assert [p["place"] for p in only_two] == [2]  # 1 쪽에 싣는 제품이 없으면 그 곳은 뺀다
    assert today_load_plan([]) == []


def test_today_load_plan_counts_only_visible_items_when_row_carries_them() -> None:
    sd = _sd(second=["f1"])
    order = _order(sd)
    order.shipment_visible_items = [sd["items"][1]]  # 그날 보이는 품목은 UB(2공장)뿐
    assert today_load_plan([order]) == [{"place": 2, "stops": [{"name": "가짜고객", "count": 1}]}]
