"""제품별 시공자 — 읽기 규칙 · 정규화 · 주문 단위 쓰기 안전 규칙(설계서 docs/specs/2026-12-04-per-item-installer_SPEC.md §5.2 · §5.4).

순수 함수(``foms/services/shipment/item_workers.py``)만 본다 — DB 없음. 견본 이름 · uid 는 지어낸 것.
"""
from __future__ import annotations

import copy

from foms.services.shipment.item_workers import (
    apply_order_workers,
    day_item_names,
    has_empty_item,
    item_shares,
    item_workers_view,
    mixed_lists,
    normalize_item_workers,
    norm_name,
    row_names,
    set_item_workers,
)
from foms.services.shipment_dashboard_helpers import _normalize_worker_name

SEP = {"가짜행거외주": "outsource", "가짜부산지사": "partner"}
U1, U2, U3, U4 = (f"00000000-0000-4000-8000-00000000000{n}" for n in (1, 2, 3, 4))


def _it(uid: str | None = None, width: str = "2400", **extra) -> dict:
    it = {"product_name": "가짜장", "spec_width": width, **extra}
    if uid:
        it["uid"] = uid
    return it


def _sd(workers: list, items: list, **shipment) -> dict:
    return {"items": items, "shipment": {"construction_workers": workers, **shipment}}


def test_name_rule_matches_shipment_screen_rule() -> None:
    for raw in (" 가짜우리 ", "Kim", "", None, "가짜 우리"):
        assert norm_name(raw) == _normalize_worker_name(raw)


# --------------------------------------------------------------------------- #
# 읽기 규칙(§5.2)
# --------------------------------------------------------------------------- #
def test_old_order_reads_same_list_for_every_item() -> None:
    """답 7 "모든 품목에 같은 시공자로 보기" — 자료를 고치지 않고 읽을 때만."""
    sd = _sd(["가짜우리", " 가짜둘째 ", "가짜우리"], [_it(U1), _it()])
    assert day_item_names(sd, sd["items"], SEP) == [["가짜우리", "가짜둘째"], ["가짜우리", "가짜둘째"]]
    assert row_names(sd, day_item_names(sd, sd["items"], SEP)) == ["가짜우리", "가짜둘째"]
    assert "item_workers" not in sd["shipment"]


def test_split_order_reads_item_list_and_new_item_is_empty() -> None:
    """규칙 1 · 2 — 지도에 없는 품목(나눈 뒤 더한 품목 · uid 없는 품목)은 빈 목록(§2.3-7 "비워 두기")."""
    sd = _sd(["가짜우리", "가짜행거외주"], [_it(U1), _it(U2), _it(U3), _it()],
             item_workers={U1: ["가짜우리"], U2: ["가짜행거외주"]})
    assert day_item_names(sd, sd["items"], SEP) == [["가짜우리"], ["가짜행거외주"], [], []]
    # 줄 이름 = 품목 차례로 합친 것(첫 품목 이름이 앞)
    assert row_names(sd, [["가짜행거외주"], ["가짜우리"]]) == ["가짜행거외주", "가짜우리"]


def test_yesterday_marks_are_read_as_item_names() -> None:
    """답 1 "옮겨 읽는다" — 표시한 품목 = 별도 이름만, 안 한 품목 = 우리 이름만."""
    sd = _sd(["가짜우리", "가짜행거외주"], [_it(U1), _it(U2)], separate_items=[U2])
    assert day_item_names(sd, sd["items"], SEP) == [["가짜우리"], ["가짜행거외주"]]
    # 그날 보이는 품목에 표시가 없으면 그날은 표시 없는 주문처럼(어제 '품목 표시 필요'와 같은 숫자)
    assert day_item_names(sd, [sd["items"][0]], SEP) == [["가짜우리", "가짜행거외주"]]


def test_marks_without_separate_name_have_no_effect() -> None:
    """주문 목록에 별도 이름이 없으면 표시는 효력이 없다(어제 규칙) — 버리고 읽는다."""
    sd = _sd(["가짜우리"], [_it(U1), _it(U2)], separate_items=[U2])
    assert day_item_names(sd, sd["items"], SEP) == [["가짜우리"], ["가짜우리"]]


def test_shares_split_each_item_equally_among_its_our_names() -> None:
    """답 2 "똑같이 나누기" — 품목마다 자수 ÷ 그 품목 우리 이름 수. 별도 이름 · 빈 품목은 아무에게도 안 간다."""
    rows = [["가짜우리", "가짜둘째"], ["가짜우리"], ["가짜행거외주"], []]
    assert item_shares([16.0, 7.0, 5.0, 3.0], rows, SEP) == (("가짜우리", 15.0), ("가짜둘째", 8.0))


# --------------------------------------------------------------------------- #
# 저장(§5.3) · 정규화(§5.2)
# --------------------------------------------------------------------------- #
def test_set_changes_only_received_items_and_gives_uid_to_old_items() -> None:
    sd = _sd(["가짜우리", "가짜둘째"], [_it(U1), _it(), _it(U3, cancel={"reason": "other"})])
    assert set_item_workers(sd, {"idx:1": ["가짜둘째"], U3: ["가짜우리"], "모르는값": ["가짜"]}, SEP) is True
    new_uid = sd["items"][1]["uid"]
    assert len(new_uid) == 36 and "uid" in sd["items"][1]
    # 받지 않은 품목은 그대로(주문 목록), 취소 품목 · 모르는 참조는 버린다
    assert sd["shipment"]["item_workers"] == {U1: ["가짜우리", "가짜둘째"], new_uid: ["가짜둘째"]}
    assert sd["shipment"]["construction_workers"] == ["가짜우리", "가짜둘째"]  # 품목 차례로 합친 목록
    untouched = _sd(["가짜우리"], [_it(U1)])
    assert set_item_workers(untouched, {"모르는값": ["가짜"]}, SEP) is False and untouched == _sd(["가짜우리"], [_it(U1)])


def test_all_same_lists_collapse_back_to_order_list() -> None:
    """살아 있는 품목이 모두 같은 목록이면 지도를 지운다 — 품목 하나 주문 · 같은 사람 주문은 지금 자료 그대로."""
    sd = _sd(["가짜우리"], [_it(U1), _it(U2)])
    set_item_workers(sd, {U1: ["가짜둘째"], U2: ["가짜둘째"]}, SEP)
    assert sd["shipment"] == {"construction_workers": ["가짜둘째"]}
    one = _sd(["가짜우리"], [_it(U1)])
    set_item_workers(one, {U1: ["가짜행거외주"]}, SEP)
    assert one["shipment"] == {"construction_workers": ["가짜행거외주"]}


def test_first_split_moves_marks_and_drops_separate_items() -> None:
    """표시가 남은 주문을 처음 나누면 요청에 없는 품목은 옮겨 읽은 그대로 담고 표시 칸은 지운다."""
    sd = _sd(["가짜우리", "가짜행거외주"], [_it(U1), _it(U2), _it(U3)], separate_items=[U2])
    set_item_workers(sd, {U3: ["가짜둘째"]}, SEP)
    assert sd["shipment"]["item_workers"] == {U1: ["가짜우리"], U2: ["가짜행거외주"], U3: ["가짜둘째"]}
    assert "separate_items" not in sd["shipment"]
    assert sd["shipment"]["construction_workers"] == ["가짜우리", "가짜행거외주", "가짜둘째"]


def test_untouched_mixed_items_move_as_they_are() -> None:
    """표시 없는 옛 '같이 든 주문' — 손대지 않은 품목은 섞인 그대로(누가 어느 품목인지 모르는 옛 정보를 지우지 않는다)."""
    sd = _sd(["가짜우리", "가짜행거외주"], [_it(U1), _it(U2)])
    set_item_workers(sd, {U2: ["가짜행거외주"]}, SEP)
    assert sd["shipment"]["item_workers"] == {U1: ["가짜우리", "가짜행거외주"], U2: ["가짜행거외주"]}


def test_normalize_drops_cancelled_and_deleted_items_and_fills_new_ones() -> None:
    sd = _sd(["가짜우리", "가짜둘째"], [_it(U1), _it(U2, cancel={"reason": "other"}), _it(U4)],
             item_workers={U1: ["가짜우리"], U2: ["가짜둘째"], U3: ["가짜셋째"]})
    normalize_item_workers(sd)
    assert sd["shipment"]["item_workers"] == {U1: ["가짜우리"], U4: []}  # 취소 · 지운 품목 빠짐, 더한 품목 빈 칸
    assert sd["shipment"]["construction_workers"] == ["가짜우리"]
    plain = _sd(["가짜우리"], [_it(U1)])
    before = copy.deepcopy(plain)
    normalize_item_workers(plain)
    assert plain == before  # 품목 칸이 없는 주문은 아무것도 안 한다


def test_mixed_list_and_empty_item_checks() -> None:
    assert mixed_lists({U1: ["가짜우리", "가짜행거외주"]}, SEP) is True  # §2.3-8 — 저장 API 422
    assert mixed_lists({U1: ["가짜행거외주", "가짜부산지사"], U2: ["가짜우리"]}, SEP) is False  # 외주끼리는 같이 든다
    assert has_empty_item(_sd(["가짜행거외주"], [_it(U1), _it(U2)], item_workers={U1: ["가짜행거외주"], U2: []}))
    assert not has_empty_item(_sd([], [_it(U1)]))  # 나누지 않은 주문은 늘 False


def test_view_lists_every_live_item_by_ref() -> None:
    sd = _sd(["가짜우리", "가짜둘째"], [_it(U1), _it(U2), _it(U3, cancel={"reason": "other"})],
             item_workers={U1: ["가짜우리"], U2: ["가짜둘째"]})
    assert item_workers_view(sd, SEP) == {U1: ["가짜우리"], U2: ["가짜둘째"]}
    assert item_workers_view(_sd(["가짜우리"], [_it()]), SEP) == {"idx:0": ["가짜우리"]}


# --------------------------------------------------------------------------- #
# 주문 단위 쓰기 안전 규칙(§5.4)
# --------------------------------------------------------------------------- #
def _split_sd() -> dict:
    return _sd(["가짜우리", "가짜둘째"], [_it(U1), _it(U2), _it(U3)],
               item_workers={U1: ["가짜우리"], U2: ["가짜둘째"], U3: []})


def test_same_order_list_changes_nothing() -> None:
    """폰 [출고 정보 수정]은 잠긴 칸의 합친 목록을 늘 다시 보낸다 — 같으면 아무것도 안 바꾼다."""
    sd = _split_sd()
    before = copy.deepcopy(sd)
    assert apply_order_workers(sd, [" 가짜둘째", "가짜우리"], SEP) is True and sd == before


def test_removed_name_leaves_every_item_and_added_name_goes_to_first_item() -> None:
    sd = _split_sd()
    assert apply_order_workers(sd, ["가짜우리", "가짜셋째"], SEP) is True
    assert sd["shipment"]["item_workers"] == {U1: ["가짜우리", "가짜셋째"], U2: [], U3: []}
    assert sd["shipment"]["construction_workers"] == ["가짜우리", "가짜셋째"]


def test_added_outsource_name_drops_our_worker_of_first_item_and_reverse() -> None:
    """§2.3-8 — 외주 이름을 넣으면 첫 품목의 우리 시공자가 빠진다. 거꾸로 우리 시공자를 넣으면 외주 이름이 빠진다(승인 때 답)."""
    sd = _split_sd()
    apply_order_workers(sd, ["가짜우리", "가짜둘째", "가짜행거외주"], SEP)
    assert sd["shipment"]["item_workers"][U1] == ["가짜행거외주"]
    apply_order_workers(sd, ["가짜둘째", "가짜행거외주", "가짜넷째"], SEP)
    assert sd["shipment"]["item_workers"][U1] == ["가짜넷째"]


def test_plain_order_is_left_to_caller() -> None:
    sd = _sd(["가짜우리"], [_it(U1), _it(U2)])
    assert apply_order_workers(sd, ["가짜둘째"], SEP) is False and sd["shipment"]["construction_workers"] == ["가짜우리"]


def test_ref_aliases_map_idx_refs_only_for_items_that_already_have_a_uid() -> None:
    """상차지 저장이 먼저 uid 를 달아도 옛 ``idx:N`` 참조를 같은 품목으로 풀 수 있다 — uid 없는 품목은 풀 것이 없다."""
    from foms.services.shipment.item_workers import ref_aliases

    ua, uc = "00000000-0000-4000-8000-0000000000a1", "00000000-0000-4000-8000-0000000000c3"
    items = [{"uid": ua, "product_name": "가짜가"}, {"product_name": "가짜나"}, {"uid": uc}, "엉뚱"]
    assert ref_aliases(items) == {"idx:0": ua, "idx:2": uc}
    assert ref_aliases(None) == {} and ref_aliases([]) == {}
