"""실측일 옮기기 제안의 '하는 일' 목록이 자동 알림톡 설정을 켜고 끌 때 옛 코드와 새 코드에서 같은지 본다."""

from __future__ import annotations

from typing import Any

import pytest

from foms.areas.order_inbox.service import preview as new_preview
from foms.services import kakao_alimtalk
from foms.services.erp_actions import preview as old_preview
from models import Order

AHEAD = "2031-02-03"


def _order(phone: str) -> Order:
    doc = {"workflow": {"stage": "MEASURE"}, "schedule": {"measurement": {"date": "2031-01-02", "time": "오전"}},
           "parties": {"customer": {"name": "홍길동", "phone": phone}}}
    return Order(id=1, status="MEASURE", is_erp_order=True, structured_data=doc, phone=phone, customer_name="홍길동")


@pytest.mark.parametrize("setting", ["1", "on", "0", "", None], ids=["1", "on", "0", "빈 값", "없음"])
@pytest.mark.parametrize("phone", ["010-0000-0000", ""], ids=["보낼 수 있음", "전화 없음"])
def test_move_measurement_steps(app: Any, monkeypatch: pytest.MonkeyPatch, setting: str | None, phone: str) -> None:
    monkeypatch.setattr(kakao_alimtalk, "is_configured", lambda *_brand: True)
    monkeypatch.setattr(kakao_alimtalk, "brand_config", lambda *_brand: {"name": "지어낸 브랜드"})
    if setting is None:
        monkeypatch.delenv("FOMS_ALIMTALK_AUTO_ENABLED", raising=False)
    else:
        monkeypatch.setenv("FOMS_ALIMTALK_AUTO_ENABLED", setting)
    with app.test_request_context("/"):
        old, new = (module.FUNCTIONS["move_measurement"].steps(_order(phone), {"date": AHEAD})
                    for module in (old_preview, new_preview))
    assert new == old
    assert any("알림톡" in line for line in old) == (setting in ("1", "on") and bool(phone))
