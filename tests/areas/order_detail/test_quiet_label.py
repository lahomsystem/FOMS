"""이름이 아무 데도 없는 주문의 QR 라벨이 옛 화면과 같은지 본다."""

from __future__ import annotations

from typing import Any

from foms.areas.order_detail.routes import page as new_page
from foms.web.orders import dashboard as old_page
from tests.areas.order_detail.test_same_d1a import Desk, both  # noqa: F401 — 견주는 준비물을 그대로 쓴다


def test_label_without_any_name(both: Any) -> None:  # noqa: F811
    def story(desk: Desk) -> Any:
        numbers = [
            desk.order({}, customer_name="", product=""),
            desk.order({"parties": {"customer": {"name": ""}}, "items": [{}, {}]}, customer_name=""),
        ]
        view = new_page.erp_order_label if desk.is_new else old_page.erp_order_label
        return [desk.ask(view, number) for number in numbers]

    answers = both(story)[0]
    assert [answer[0] for answer in answers] == [200, 200]
    assert "장 외 1개" in answers[1][2]
