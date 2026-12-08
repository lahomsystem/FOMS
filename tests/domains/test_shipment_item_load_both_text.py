"""상차지 12(두 곳에서 나눠 싣기)가 글 · 포장 묶음에서 "12공장" 으로 새거나 깨지지 않는다(2026-12-08). 이름은 지어낸 값이다.

되돌리면 실패: 알림 · 폰 안내 · 감사 글에 "12공장" 이 찍힘 · 상차 줄이 12 제품을 세지 않음 · 두 곳 제품의 도면 줄이 12 묶음으로 감.
"""
from __future__ import annotations

from foms.services.notifications.shipment_load_change import message_text
from foms.services.orders.structured_diff import _diff_item_load
from foms.services.shipment import packing_factory as pf
from foms.services.shipment.load_line import load_split_by_item
from foms.services.shipment.load_text import load_label
from foms.services.shipment.packing_load import moved_loads
from foms.services.shipment.phone_rows import load_change_notices
from tests.domains.test_packing_factory_api import _sd


def _with_load(sd: dict, load: dict) -> dict:
    sd.setdefault("shipment", {})["item_load"] = load
    sd["workflow"] = {"stage": "CONSTRUCTION"}
    return sd


class _Row:
    structured_data: dict = {}


def test_load_label() -> None:
    assert [load_label(v) for v in (1, 2, 12, "12")] == ["1공장", "2공장", "1 · 2공장 나눠 싣기", "1 · 2공장 나눠 싣기"]


def test_notification_text_reads_both_without_12_factory() -> None:
    text = message_text(6297, "이○○", [("아일랜드", 1, 12)])
    assert text == "주문 #6297 이○○ — 아일랜드 상차지 1공장 → 1 · 2공장 나눠 싣기"
    assert "12공장" not in text
    plain = message_text(6297, "이○○", [("아일랜드", 1, 2)])
    assert plain == "주문 #6297 이○○ — 아일랜드 상차지 1 → 2"
    back = message_text(6297, "이○○", [("아일랜드", 12, 2)])
    assert back.endswith("1 · 2공장 나눠 싣기 → 2공장") and "12공장" not in back


def test_phone_notice_reads_both() -> None:
    sd = _with_load(_sd(f2=()), {"idx:1": 12})
    sd["shipment"]["load_changed"] = {"at": "x", "by_name": "가짜", "items": {"idx:1": [1, 12], "idx:0": [1, 2]}}

    class _O:
        structured_data = sd
        customer_name = "이○○"

    notices = load_change_notices([_O()])
    assert all("12공장" not in n for n in notices)
    assert any(n.endswith("1 · 2공장 나눠 싣기로 바뀌었어요") for n in notices)
    assert any(n.endswith("2공장으로 바뀌었어요") for n in notices)


def test_audit_text_reads_both() -> None:
    old = _with_load(_sd(f2=()), {})
    new = _with_load(_sd(f2=()), {"idx:1": 12})
    texts = [str(sorted(c.items())) for c in _diff_item_load(old, new)]
    assert texts and all("12공장" not in t for t in texts)
    assert any("1 · 2공장 나눠 싣기" in t for t in texts)


def test_load_line_counts_both_in_each_place() -> None:
    sd = _with_load(_sd(f2=()), {"idx:1": 12})
    text = load_split_by_item(_Row(), sd)["text"]
    assert text == "상차 1공장 2개 · 2공장 1개" and "12" not in text


def test_both_item_keeps_sheets_in_made_factory_bundle() -> None:
    sd = _with_load(_sd(f2=()), {"idx:1": 12})
    assert moved_loads(sd) == {}  # 12 는 다른 공장으로 옮긴 것이 아니다
    assert [f for _k, _e, f in pf.doc_line_keys(sd)] == [1] * 5
    assert pf.is_factory_layout(sd) is False  # 새 공장 묶음을 열지 않는다
    sd = _with_load(_sd(f2=(3, 4)), {"idx:1": 12})  # 2공장에서 만든 장은 2공장 묶음에 그대로
    assert [f for _k, _e, f in pf.doc_line_keys(sd)] == [1, 1, 1, 2, 2]
