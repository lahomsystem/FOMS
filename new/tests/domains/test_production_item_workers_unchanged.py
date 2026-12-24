"""제품별 시공자 — 생산 탭은 그대로(설계서 docs/specs/2026-12-04-per-item-installer_SPEC.md §6.4 · 답 4 "지금 그대로 두기").

생산 행 · '만들 것'은 품목 하나만 외주여도 주문 전체를 지금처럼 만든다. 외주 시공 주문(행에서 빼는 주문) 판정은 "모든 품목이
외주 이름뿐"이면 지금과 같고, 품목 하나가 비어 있으면 외주가 아니다(한 줄 더한 것). 생산 장 머리 '별도'는 출고 화면과 같은
판정을 부르므로 같은 날 두 화면의 '출고' · '별도'가 같다(어제 규칙). 견본은 지어낸 것, 날짜는 고정.
"""
from __future__ import annotations

from foms.services.production import separate_rows
from foms.services.production.separate_rows import day_views, is_outsource_sd
from foms.services.shipment.separate_install import separate_map
from tests.support.item_workers_seed import D, D2, SETTINGS, day_numbers, item, order, uid

SEP = separate_map(SETTINGS)


def _split(oid: int, lists: list[list[str]], *, dates: list[str] | None = None):
    items = [item("2400", oid * 10 + i, (dates or [None] * len(lists))[i]) for i in range(len(lists))]
    union = list(dict.fromkeys(n for names in lists for n in names))
    split = {uid(oid * 10 + i): names for i, names in enumerate(lists)}
    date = ",".join(sorted(set(dates))) if dates else D
    return order(oid, union, items, split=split, date=date)


def test_one_outsource_item_keeps_the_production_row() -> None:
    """답 4 — 품목 하나만 외주여도 주문은 생산 행에 남는다(외주 시공 주문 아님)."""
    o = _split(1, [["가짜우리A"], ["가짜행거외주"]])
    assert is_outsource_sd(o.structured_data, "시공", SEP) is False


def test_all_outsource_items_judge_like_before() -> None:
    """모든 품목이 외주 이름뿐 = 지금(주문 목록이 외주 이름뿐)과 같은 판정."""
    split = _split(2, [["가짜행거외주"], ["가짜행거외주"], ["가짜행거외주"]])
    split.structured_data["shipment"]["item_workers"][uid(21)] = ["가짜행거외주", " 가짜행거외주 "]
    plain = order(3, ["가짜행거외주"], [item("2400"), item("2100")])
    assert is_outsource_sd(split.structured_data, "시공", SEP) is True
    assert is_outsource_sd(plain.structured_data, "시공", SEP) is True
    partner = _split(4, [["가짜행거외주"], ["가짜부산지사"]])  # 협력사가 끼면 우리 공장에서 만든다(어제 그대로)
    assert is_outsource_sd(partner.structured_data, "시공", SEP) is False


def test_empty_item_means_not_outsource(monkeypatch) -> None:
    """§6.4 한 줄 — 빈 품목이 있으면 외주 아님. 대조군: 그 한 줄을 빼면 합친 목록만 보고 외주로 잘못 뺀다."""
    o = _split(5, [["가짜행거외주"], []])
    assert is_outsource_sd(o.structured_data, "시공", SEP) is False
    monkeypatch.setattr(separate_rows, "has_empty_item", lambda sd: False)
    assert is_outsource_sd(o.structured_data, "시공", SEP) is True


def test_production_sheet_head_matches_shipment_day_numbers() -> None:
    """같은 시드로 출고 화면 날짜 숫자와 생산 장 머리('출고' · '별도' — 날마다 판정)가 같다."""
    orders = [
        _split(6, [["가짜우리A"], ["가짜행거외주"]], dates=[D, D2]),
        _split(7, [["가짜행거외주"], ["가짜부산지사"]]),
        _split(8, [["가짜우리B"], ["가짜행거외주"]]),
        order(9, ["가짜행거외주"], [item("2400")]),
        order(10, ["가짜우리A"], [item("2400")]),
    ]
    got = day_numbers(orders)
    for day in (D, D2):
        views = [v for o in orders for d, v in day_views(o, "시공", [], SEP).items() if d.isoformat() == day]
        plain = sum(1 for o in orders if not day_views(o, "시공", [], SEP) and day in o.structured_data["schedule"]
                    ["construction"]["date"])
        assert sum(1 for v in views if v.separate) == got["counts"]["separate_counts"].get(day, 0), day
        assert sum(1 for v in views if v.counted) + plain == got["counts"]["construction_counts"].get(day, 0), day
