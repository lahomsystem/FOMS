"""주문 내용으로 양식 칸을 채우는 새 코드가 옛 코드와 같은 칸 · 차례 · 글을 내는지 견준다."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from db import db_session
from foms.services import drawing_wizard_defaults as old
from foms.services.erp_shipment_settings import ERP_SHIPMENT_SETTINGS_KEY
from models import Order, PartnerOrg
from tests.areas.drawing_wizard import world

from foms.areas.drawing_wizard.service import defaults as new  # isort: skip

ITEM = {"product_name": " 여닫이장 ", "color": "상담", "width": 3500, "depth": 620, "height": 2300, "handle": "손잡이 가",
        "internal": " 상담 ", "misc": "", "option_detail": "선반"}
FULL = {
    "schedule": {"construction": {"date": "2026-07-09, 2026-07-10"}},
    "parties": {"customer": {"name": "지어낸 손님", "phone": "01000001111"}, "manager": {"name": "지어낸 담당"},
                "orderer": {"name": "지어낸 발주사"}},
    "site": {"address_full": "", "address_main": "지어낸 주소"},
    "items": [ITEM, {"product_name": "", "spec": "맞춤"}, {"product_name": "신발장", "spec_width": 900, "misc": "상담"}],
    "drawing_assignees": [{"name": " "}, {"name": "지어낸 도면"}],
}
CASES = {
    "모두": FULL, "빈 것": {}, "없는 것": None, "글": "글", "제품 하나": {"items": [ITEM]}, "제품 dict": {"products": ITEM},
    "옛 제품 칸": {"product_items": [ITEM, 3]}, "빈 칸들": {"parties": None, "site": None, "schedule": None, "items": None},
    "담당 번호": {"parties": {"manager": {"name": "가", "phone": "010-2222-3333"}}},
    "발주사가 글": {"parties": {"orderer": "글", "manager": {"names": ["가", "나"]}}},
    "협력사 담당": {"parties": {"manager": {"name": "가 (회사)", "partner_user_id": 3, "partner_user_name": "가"}}},
    "이름만 적힌 도면 담당": {"drawing_assignees": ["지어낸 도면"]}, "도면 담당이 글": {"drawing_assignees": "글"},
    "읽히지 않는 날짜": {"schedule": {"construction": {"date": "미정"}}},
}


@pytest.fixture(autouse=True)
def settings(app: Any) -> None:
    """담당자 번호와 영문 이름이 든 출고 설정."""
    world.store(ERP_SHIPMENT_SETTINGS_KEY, {"drawing_manager_en": {"지어낸 도면": "MADE UP"},
                                        "measurement_workers": [{"name": "지어낸 담당", "phone": "010-4444-5555"}]})


@pytest.mark.parametrize("index", [None, -1, 0, 1, 2, 3])
@pytest.mark.parametrize("name", CASES)
def test_cells(monkeypatch: pytest.MonkeyPatch, name: str, index: int | None) -> None:
    number = world.order(FULL, manager_name="주문의 담당", erp_construction_date="2026-08-01")
    user = SimpleNamespace(name="지금 사용자")

    def run(code: Any) -> Any:
        order = db_session.get(Order, number)
        return [code.build_wizard_defaults(order, CASES[name], who, index) for who in (user, None)]

    answer, _ = world.same(monkeypatch, lambda: run(old), lambda: run(new))
    assert list(answer[0])[-3:] == ["drew", "page_no", "checks"]
    if name == "모두":
        assert answer[0]["page_no"] == (str(index + 1) if index in (0, 1, 2) else "-")
        assert answer[0]["construction_date"] == "7월 9일, 7월 10일" and answer[0]["drew"] == "MADE UP"


def test_order_outside_the_db(monkeypatch: pytest.MonkeyPatch) -> None:
    order = SimpleNamespace(erp_construction_date=None, manager_name=None)
    world.same(monkeypatch, lambda: old.build_wizard_defaults(order, FULL, None), lambda: new.build_wizard_defaults(order, FULL, None))


@pytest.mark.parametrize("logo", [None, "partners/1/logo.png"])
def test_partner_order(monkeypatch: pytest.MonkeyPatch, logo: str | None) -> None:
    org = PartnerOrg(name="지어낸 협력사", logo_storage_key=logo)
    db_session.add(org)
    db_session.commit()
    number = world.order(FULL, partner_org_id=org.id)
    answer, _ = world.same(monkeypatch, *(lambda code=code: code.build_wizard_defaults(db_session.get(Order, number), FULL, None)
                                          for code in (old, new)))
    assert answer["logo"] == ("partner" if logo else "none")


@pytest.mark.parametrize("name", CASES)
def test_english_name(monkeypatch: pytest.MonkeyPatch, name: str) -> None:
    answer, _ = world.same(monkeypatch, lambda: old.resolve_assignee_drew_en(CASES[name]), lambda: new.resolve_assignee_drew_en(CASES[name]))
    assert answer == ("MADE UP" if name in ("모두", "이름만 적힌 도면 담당") else "")
