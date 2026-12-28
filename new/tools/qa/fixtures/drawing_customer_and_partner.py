"""도면 준비물 — 고객에게 이미 보낸 주문과, 협력사가 옵션을 고른 주문."""
from __future__ import annotations

from datetime import datetime

from tools.qa.fixtures.drawing_desk import FIRST, DrawingDesk
from tools.qa.fixtures.partner import price_sheet


def seed_customer_sent(desk: DrawingDesk) -> None:
    """전달한 도면을 고객에게 알림톡으로 보낸 확정 대기 주문. 전달을 취소하려 하면 고객이 이미 받았다고 알린다."""
    import models

    order_id = desk.drawing_order("고객에게보냄")
    desk.send(order_id, "2026-12-15T10:30", 1, 2)
    desk.db.add(models.OrderEvent(order_id=order_id, event_type="SHARE_ALIMTALK", created_by_user_id=desk.users["sales"][0],
                                  created_at=datetime(2026, 12, 15, 2, 0), payload={"kind": "drawing", "status": "sent"}))
    desk.db.commit()


def seed_partner_options(desk: DrawingDesk) -> None:
    """협력사가 옵션을 고른 도면 대기 주문. 전달 창이 옵션을 보여 주고, 고치면 까닭을 묻는다."""
    import models
    from foms.services.partners.item_options import save_partner_options
    from foms.services.partners.price_list import save_price_list

    admin = desk.users["admin"][0]
    org = models.PartnerOrg(name="시험협력사 가")
    desk.db.add(org)
    desk.db.flush()
    sheet = save_price_list(desk.db, org.id, price_sheet(), label="10월판", effective_from="2026-10-01", base_id=None, user_id=admin)
    order_id = desk.drawing_order("협력사옵션", columns={"partner_org_id": org.id})
    chosen = {"state": "chosen", "base_key": None, "customs": [{"text": "선반 하나 더"}],
              "lines": [{"key": "r8", "name": "라인 조명 추가 (1m 당)", "qty": 3, "memo": ""}]}
    save_partner_options(desk.db, order_id, [{"uid": FIRST}], [chosen], sheet.id, admin)
    desk.db.commit()
