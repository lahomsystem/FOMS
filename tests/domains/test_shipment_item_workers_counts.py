"""제품별 시공자 — 출고 숫자(설계서 docs/specs/2026-12-04-per-item-installer_SPEC.md §3 · §6 · §9 ① · §11 counts).

첫 시험이 ① 단계의 약속이다: 품목 칸(``item_workers``)이 없는 지금 자료로는 날짜 숫자 · 남은 자수 · 남은 인원 · '시공자 없음' ·
이름판 숫자 · 묶음 · 생산 판정이 **하나도 안 바뀐다**. 기댓값은 고치기 전 코드(커밋 ``abd9149e7``)로 같은 견본을 돌려 뜬 값을
그대로 옮겨 적었다. 예외는 §15 하나(그날 품목을 전부 표시한 주문의 우리 시공자 건수 1 → 0)이고 따로 시험한다.

그다음은 품목 칸이 든 주문의 숫자(§3.1 23.2 → 14.7 · §3.2 목업 하루 · 답 2 · 답 3 · 답 8 · §2.3-4 · §2.3-6 · 묶음 자리).
견본은 지어낸 것(``tests/support/item_workers_seed.py``), 날짜는 고정이다.
"""
from __future__ import annotations

from foms.services.shipment.separate_install import judge_order, separate_map
from tests.support.item_workers_seed import D, D2, SETTINGS, day_numbers, day_sheet, item, order, uid

SEP = separate_map(SETTINGS)


def _today_orders() -> list:
    """지금 자료 꼴만(품목 칸 없음) — 이름 갈래 · 어제 표시 · 지방 상차 · AS · 빈 칸 · 옛 주문 · 품목 날짜 · 소수 자수."""
    return [
        order(1, ["가짜우리A"], [item("2700"), item("2100")]),
        order(2, ["가짜우리A", "가짜우리B"], [item("3000"), item("1500")]),
        order(3, ["처음보는가짜"], [item("1500")]),
        order(4, ["가짜우리B", "가짜행거외주"], [item("2700", 1), item("2100", 2)]),
        order(5, ["가짜우리A", "가짜행거외주"], [item("2700", 3), item("2100", 4)], marks=[uid(4)]),
        order(7, ["가짜우리A", "가짜행거외주"], [item("2400", 7, D), item("1500", 8, D2), item("900", 9, D2)],
              date=f"{D},{D2}", marks=[uid(8)]),
        order(8, ["가짜부산지사"], [item("3000")]),
        order(9, ["가짜행거외주", "가짜부산지사"], [item("2400")]),
        order(10, ["가짜우리A"], [item("1800")], regional=True, loading="2026-12-09"),
        order(11, ["가짜부산지사"], [item("1200")], regional=True, loading="2026-12-09"),
        order(12, [], [item("2100")]),
        order(13, ["가짜우리B"], []),
        order(14, ["가짜우리A"], [item("2700"), item("2100", cancel=True)]),
        order(15, ["가짜부산지사"], [item("900")], date=None, status="AS_RECEIVED", stage="COMPLETED", as_visit=D),
        order(16, [], [item("900")], date=None, status="AS_RECEIVED", stage="COMPLETED", as_visit=D),
        order(17, ["가짜우리A"], [item("2700")], erp=False),
        order(18, ["가짜우리B"], [item("2700", 18, D), item("2100", 19, D2)], date=f"{D},{D2}"),
        order(20, ["가짜우리A", " 가짜우리a "], [item("1200")]),
        order(21, ["가짜우리C", "가짜우리B"], [item("4410"), item("2550"), item("1234")]),
        order(22, ["가짜우리C", "가짜행거외주"], [item("4410", 22), item("2550", 23)], marks=[uid(99)]),
        order(23, ["가짜우리C"], [item("4410", 24), item("2550", 25)], marks=[uid(24)]),
        order(24, ["가짜우리A", "가짜AS기사"], [item("3300")], status="AS_RECEIVED", stage="CONSTRUCTION"),
    ]


#: 고치기 전 코드로 뜬 값(위 견본 그대로). 이 값이 바뀌면 ① 단계 약속이 깨진 것이다.
BEFORE = {
    'assigned': {'2026-12-10': ['가짜우리a', '가짜우리b', '가짜우리c'], '2026-12-11': ['가짜우리a', '가짜우리b']},
    'counts': {'as_visit_counts': {'2026-12-10': 2},
               'construction_counts': {'2026-12-10': 16, '2026-12-11': 2},
               'separate_counts': {'2026-12-10': 4}},
    'production': {'11': {'days': {'2026-12-10': [False, True]}, 'out': False},
                   '22': {'days': {'2026-12-10': [True, False]}, 'out': False},
                   '4': {'days': {'2026-12-10': [True, False]}, 'out': False},
                   '5': {'days': {'2026-12-10': [True, False]}, 'out': False},
                   '7': {'days': {'2026-12-10': [True, False], '2026-12-11': [True, False]}, 'out': False},
                   '8': {'days': {'2026-12-10': [False, True]}, 'out': False},
                   '9': {'days': {'2026-12-10': [False, True]}, 'out': False}},
    'remaining': {'2026-12-10': [0, 0, 182.7, 3], '2026-12-11': [45.0, 0, 10.0, 2]},
    'sheets': {'2026-12-10': {'groups': [['', False, [12]],
                                         ['가짜우리A', False, [1, 2, 5, 7, 14, 17, 20, 24]],
                                         ['가짜우리B', False, [4, 13, 18]],
                                         ['가짜우리C', False, [21, 22, 23]],
                                         ['가짜부산지사', False, [15]],
                                         ['처음보는가짜', False, [3]],
                                         ['', False, [16]],
                                         ['', True, [8, 9, 10, 11]]],
                              'people': [['가짜AS기사', 1, 5.5], ['가짜우리A', 9, 59.0], ['가짜우리B', 5, 46.15],
                                         ['가짜우리C', 3, 60.05], ['처음보는가짜', 1, 5.0], ['가짜부산지사', 4, 0.0],
                                         ['가짜행거외주', 5, 0.0]],
                              'total': 22,
                              'unassigned': 2},
               '2026-12-11': {'groups': [['가짜우리A', False, [7]], ['가짜우리B', False, [18]]],
                              'people': [['가짜우리A', 1, 3.0], ['가짜우리B', 1, 7.0], ['가짜우리C', 0, 0.0],
                                         ['가짜AS기사', 0, 0.0], ['가짜부산지사', 0, 0.0], ['가짜행거외주', 1, 0.0]],
                              'total': 2,
                              'unassigned': 0}},
    # 이름판 차례는 가나다순(2026-12-07): 그날 줄에 든 AS 기사는 이름 차례 자리, 줄이 없는 AS 기사는 우리 시공자 뒤.
    'units': {'2026-12-10': 182.7, '2026-12-11': 10.0},
}


# --------------------------------------------------------------------------- #
# ① 단계 약속 — 지금 자료는 숫자가 하나도 안 바뀐다
# --------------------------------------------------------------------------- #
def test_today_data_numbers_equal_before_change() -> None:
    assert day_numbers(_today_orders()) == BEFORE


def test_today_data_unassigned_orders_equals_unassigned_and_no_order_is_split() -> None:
    """'시공자 없음' 새 셈(§2.3-4)도 지금 자료에서는 지금 값과 같다 — 빈 품목은 이름 없는 주문에만 있다."""
    orders = _today_orders()
    for day in (D, D2):
        sheet = day_sheet(orders, day)
        assert sheet["unassigned_orders"] == sheet["unassigned"], day
    views = [judge_order(o, D, SEP) for o in orders if o.id not in (12, 16)]
    assert not any(v.empty_items for v in views)


def test_all_marked_day_is_the_only_exception() -> None:
    """§15 첫째 — 그날 품목을 전부 표시한 주문: 줄은 어제처럼 별도로 옮기고, 우리 시공자 건수만 1 → 0(자수는 그대로 0)."""
    orders = [
        order(31, ["가짜우리B", "가짜부산지사"], [item("1800", 31), item("1200", 32)], marks=[uid(31), uid(32)]),
        order(32, ["가짜우리C", "가짜행거외주"], [item("2700", 33, D), item("2100", 34, D2)], date=f"{D},{D2}",
              marks=[uid(33)]),
    ]
    got = day_numbers(orders)
    assert got["counts"] == {"as_visit_counts": {}, "construction_counts": {D2: 1}, "separate_counts": {D: 2}}
    assert got["remaining"] == {D: [75.0, 3, 0.0, 0], D2: [48.0, 2, 7.0, 0]}
    assert got["sheets"][D]["groups"] == [["", True, [31, 32]]]
    # 고치기 전: ['가짜우리B', 1, 0.0] · ['가짜우리C', 1, 0.0] — 바뀐 것은 이 두 건수뿐이다.
    assert got["sheets"][D]["people"] == [["가짜우리A", 0, 0.0], ["가짜우리B", 0, 0.0], ["가짜우리C", 0, 0.0],
                                          ["가짜AS기사", 0, 0.0], ["가짜부산지사", 1, 0.0], ["가짜행거외주", 1, 0.0]]
    assert got["sheets"][D2]["people"][2] == ["가짜우리C", 1, 7.0]


# --------------------------------------------------------------------------- #
# §3.1 사장님 본보기 — 23.2 → 14.7
# --------------------------------------------------------------------------- #
def _han(split: bool):
    """한서윤 주문 — ① 로라 몰딩 여닫이 14.7자 ② (외주)시스템장 8.5자."""
    items = [item("4410", 41), item("2550", 42)]
    if not split:
        return order(41, ["가짜우리A"], items)
    return order(41, ["가짜우리A", "가짜행거외주"], items,
                 split={uid(41): ["가짜우리A"], uid(42): ["가짜행거외주"]})


def _person(sheet: dict, name: str) -> list:
    return next([p["name"], p["count"], p["units"]] for p in sheet["people"] if p["name"] == name)


def test_owner_example_person_units_drop_from_23_2_to_14_7() -> None:
    before, after = day_numbers([_han(False)]), day_numbers([_han(True)])
    assert _person(day_sheet([_han(False)], D), "가짜우리A") == ["가짜우리A", 1, 23.2]
    assert _person(day_sheet([_han(True)], D), "가짜우리A") == ["가짜우리A", 1, 14.7]
    assert (before["units"][D], after["units"][D]) == (23.2, 14.7)  # 남은 자수에서 빼는 자수
    assert before["counts"] == after["counts"] == {"as_visit_counts": {}, "construction_counts": {D: 1},
                                                    "separate_counts": {}}  # 출고 건수 1 그대로(답 8)
    assert _person(day_sheet([_han(True)], D), "가짜행거외주") == ["가짜행거외주", 1, 0.0]  # 외주 이름은 건수만
    view = judge_order(_han(True), D, SEP)
    assert view.item_names == (("가짜우리A",), ("가짜행거외주",)) and view.split is True and view.empty_items == 0
    assert view.shares == (("가짜우리A", 14.7),) and view.needs_item_marks is False


# --------------------------------------------------------------------------- #
# §3.2 목업 하루 — 사람 몫 · 답 2 · 답 8
# --------------------------------------------------------------------------- #
MOCK_SETTINGS = {
    "construction_workers": [{"name": n, "capacity": 30, "off_dates": []}
                             for n in ("가짜박성호", "가짜최동욱", "가짜장민규", "가짜배정훈")],
    "as_technicians": [],
    "separate_installers": [{"name": "가짜행거외주", "kind": "outsource"}],
}


def _mock_day(split: bool) -> list:
    yun = {uid(52): ["가짜최동욱"], uid(53): ["가짜장민규"]} if split else None
    han = {uid(50): ["가짜박성호"], uid(51): ["가짜행거외주"]} if split else None
    return [
        order(50, ["가짜박성호", "가짜행거외주"] if split else ["가짜박성호"], [item("4410", 50), item("2550", 51)], split=han),
        order(51, ["가짜박성호"], [item("2400")]),
        order(52, ["가짜최동욱", "가짜장민규"], [item("2100", 52), item("1800", 53)], split=yun),
        order(53, ["가짜최동욱"], [item("2250")]),
        order(54, ["가짜최동욱"], [item("2100")]),
        order(55, ["가짜장민규", "가짜배정훈"], [item("2400", 55), item("2400", 56)]),  # 배수아 ㄷ자 16.0 — 두 사람
    ]


def test_mock_day_person_shares_and_counts() -> None:
    before = {p[0]: p[1:] for p in day_numbers(_mock_day(False), MOCK_SETTINGS)["sheets"][D]["people"]}
    after = {p[0]: p[1:] for p in day_numbers(_mock_day(True), MOCK_SETTINGS)["sheets"][D]["people"]}
    assert before["가짜박성호"] == [2, 31.2] and after["가짜박성호"] == [2, 22.7]
    assert before["가짜최동욱"] == [3, 21.0] and after["가짜최동욱"] == [3, 21.5]
    assert before["가짜장민규"] == [2, 14.5] and after["가짜장민규"] == [2, 14.0]
    assert before["가짜배정훈"] == after["가짜배정훈"] == [1, 8.0]  # 답 2 "똑같이 나누기"
    got_before, got_after = day_numbers(_mock_day(False), MOCK_SETTINGS), day_numbers(_mock_day(True), MOCK_SETTINGS)
    assert got_before["counts"] == got_after["counts"]  # 날짜 숫자는 주문 단위 그대로(답 8)
    assert round(got_before["units"][D] - got_after["units"][D], 4) == 8.5  # 외주 품목 8.5자만 빠진다
    # 맞춤 규칙: 사람별 자수 합 + 미정 품목 자수 = 남은 자수에서 빼는 자수
    assert round(sum(v[1] for v in after.values()), 4) == got_after["units"][D]


def test_answer3_partner_item_is_left_out_like_outsource() -> None:
    """답 3 "외주처럼 빼기" — 협력사 시공 이름뿐인 품목도 우리 자수 · 남은 자수에 안 넣는다."""
    o = order(60, ["가짜우리A", "가짜부산지사"], [item("3000", 60), item("1500", 61)],
              split={uid(60): ["가짜우리A"], uid(61): ["가짜부산지사"]})
    view = judge_order(o, D, SEP)
    assert view.counted and (view.our_units, view.separate_units) == (10.0, 5.0) and view.kinds == ("partner",)
    assert day_numbers([o])["units"][D] == 10.0


# --------------------------------------------------------------------------- #
# §6.1 판정 · 묶음 자리 · §2.3-4 '시공자 없음' · §2.3-6 그날 품목만 · 남은 인원
# --------------------------------------------------------------------------- #
def test_all_items_separate_only_moves_to_separate_and_counts_add_up() -> None:
    o = order(70, ["가짜우리A", "가짜행거외주"], [item("2400", 70, D), item("1500", 71, D2)], date=f"{D},{D2}",
              split={uid(70): ["가짜우리A"], uid(71): ["가짜행거외주"]})
    on_d, on_d2 = judge_order(o, D, SEP), judge_order(o, D2, SEP)
    assert (on_d.counted, on_d.our_names, on_d.separate_names) == (True, ("가짜우리A",), ())  # 그날 품목과 그 시공자만
    assert (on_d2.counted, on_d2.separate, on_d2.our_names) == (False, True, ())
    got = day_numbers([o, order(71, ["가짜우리B"], [item("2100")], status="AS_RECEIVED", stage="COMPLETED", date=None,
                                as_visit=D)])
    for day in (D, D2):  # 출고 + AS + 별도 = 그날 표 줄 수
        rows = sum(got["counts"][k].get(day, 0) for k in ("construction_counts", "as_visit_counts", "separate_counts"))
        assert rows == got["sheets"][day]["total"], day


def test_group_seat_is_first_our_name_in_item_order_and_elsewhere_note() -> None:
    """§2.2 — 첫 품목이 외주뿐이면 다음 품목의 우리 시공자 묶음. 다른 사람 묶음 머리 자료에 "1건은 ○○ 묶음에"."""
    o = order(80, ["가짜행거외주", "가짜우리B", "가짜우리A"], [item("1500", 80), item("2100", 81), item("2400", 82)],
              split={uid(80): ["가짜행거외주"], uid(81): ["가짜우리B"], uid(82): ["가짜우리A"]})
    sheet = day_sheet([o, order(81, ["가짜우리A"], [item("900")])], D)
    groups = {g["key"]: g for g in sheet["groups"]}
    assert [r["order"].id for r in groups["가짜우리B"]["rows"]] == [80]
    assert groups["가짜우리A"]["elsewhere"] == [{"name": "가짜우리B", "count": 1, "separate": False}]
    assert _person(sheet, "가짜우리A") == ["가짜우리A", 2, 11.0] and _person(sheet, "가짜우리B") == ["가짜우리B", 1, 7.0]


def test_empty_item_counts_in_unassigned_once_and_row_stays_in_person_group() -> None:
    """§2.3-4 "'시공자 없음'에도 세기" — 주문마다 한 번, 줄은 사람 묶음에 한 번만, 날짜 출고 건수는 그대로."""
    part = order(90, ["가짜우리A"], [item("2400", 90), item("1500", 91), item("900", 92)],
                 split={uid(90): ["가짜우리A"], uid(91): [], uid(92): []})
    blank = order(91, [], [item("2100")])
    sheet = day_sheet([part, blank], D)
    assert (sheet["unassigned"], sheet["unassigned_orders"]) == (1, 2)
    assert sheet["unassigned_elsewhere"] == [{"name": "가짜우리A", "count": 1, "separate": False}]
    assert [[g["key"], [r["order"].id for r in g["rows"]]] for g in sheet["groups"]] == [["", [91]], ["가짜우리A", [90]]]
    assert judge_order(part, D, SEP).empty_items == 2
    got = day_numbers([part, blank])
    assert got["counts"]["construction_counts"] == {D: 2}
    assert got["units"][D] == 23.0  # 빈 품목 자수도 남은 자수에서 빠진다(우리 일)
    assert _person(sheet, "가짜우리A") == ["가짜우리A", 1, 8.0]  # 누구 자수에도 안 든다


def test_remaining_workers_count_only_people_with_items_that_day() -> None:
    """§6.2 남은 인원 — 지금은 주문 목록 전체를 모든 시공일에 셌다. 나눈 주문은 그날 품목에 든 사람만."""
    o = order(95, ["가짜우리A", "가짜우리B"], [item("2400", 95, D), item("1500", 96, D2)], date=f"{D},{D2}",
              split={uid(95): ["가짜우리A"], uid(96): ["가짜우리B"]})
    got = day_numbers([o])
    assert got["assigned"] == {D: ["가짜우리a"], D2: ["가짜우리b"]}
    unsplit = day_numbers([order(95, ["가짜우리A", "가짜우리B"], [item("2400", 95, D), item("1500", 96, D2)],
                                 date=f"{D},{D2}")])
    assert unsplit["assigned"] == {D: ["가짜우리a", "가짜우리b"], D2: ["가짜우리a", "가짜우리b"]}  # 대조군(지금 그대로)


def test_mixed_item_needs_item_split_and_counts_as_ours() -> None:
    """§6.3 '품목 나누기 필요' — 한 품목에 우리 이름 + 별도 이름(옛 목록을 손대지 않고 옮긴 품목). 그 품목 자수는 우리 것."""
    o = order(97, ["가짜우리A", "가짜행거외주"], [item("2400", 97), item("1500", 98)],
              split={uid(97): ["가짜우리A", "가짜행거외주"], uid(98): ["가짜우리A"]})
    view = judge_order(o, D, SEP)
    assert view.needs_item_marks is True and view.counted and view.our_units == 13.0 and view.separate_units == 0.0
    clean = order(97, ["가짜우리A", "가짜행거외주"], [item("2400", 97), item("1500", 98)],
                  split={uid(97): ["가짜행거외주"], uid(98): ["가짜우리A"]})
    assert judge_order(clean, D, SEP).needs_item_marks is False  # 다시 고르면 사라진다


def test_joint_install_splits_units_one_over_n_per_item() -> None:
    """공동 시공(12-04 사장님 말씀: 품목이 여럿인 주문을 둘이 같이 시공하면 자수도 1/n).

    품목마다 같은 두 사람이면 주문 자수의 반씩, 한 품목만 혼자 하면 그 품목은 그 사람 몫 전부.
    """
    both = ["가짜우리A", "가짜우리B"]
    joint = order(70, both, [item("2100", 70), item("1800", 71)], split={uid(70): both, uid(71): both})
    sheet = day_sheet([joint], D)
    assert _person(sheet, "가짜우리A") == ["가짜우리A", 1, 6.5]
    assert _person(sheet, "가짜우리B") == ["가짜우리B", 1, 6.5]
    three = order(71, both, [item("2100", 72), item("1800", 73), item("1200", 74)],
                  split={uid(72): both, uid(73): both, uid(74): ["가짜우리A"]})
    sheet = day_sheet([three], D)
    assert _person(sheet, "가짜우리A") == ["가짜우리A", 1, 10.5]  # 6.5 + 4.0
    assert _person(sheet, "가짜우리B") == ["가짜우리B", 1, 6.5]
    trio = ["가짜우리A", "가짜우리B", "가짜우리C"]
    sheet = day_sheet([order(72, trio, [item("2700", 75)], split={uid(75): trio})], D)
    assert [_person(sheet, n)[2] for n in trio] == [3.0, 3.0, 3.0]
