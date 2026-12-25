"""도면 준비물 — 도면이 지나는 상태마다 주문 하나. 자료는 모두 저장 API 를 불러 만든다."""
from __future__ import annotations

from tools.qa.fixtures.drawing_desk import FIRST, FREELANCER, DrawingDesk, item_uid, sheet_png

SECOND = item_uid(2)
TWO_ITEMS = [{"uid": FIRST, "product_name": "붙박이장", "color": "화이트"},
             {"uid": SECOND, "product_name": "신발장", "color": "오크"}]


def seed_stages(desk: DrawingDesk) -> None:
    """대기 · 전달 · 확정 · 수정 요청 · 다시 전달과 되돌린 것."""
    desk.drawing_order("대기")
    desk.drawing_order("담당없음", who=None)
    desk.drawing_order("담당다름", who="drawing_other")
    desk.drawing_order("프리랜서영업", parties={
        "customer": {"name": "CLAUDE-TEST-프리랜서영업", "phone": "010-0000-0000"}, "manager": {"name": FREELANCER}})

    sent = desk.drawing_order("전달")
    desk.send(sent, "2026-12-14T10:00", 1, 2)

    called_back = desk.drawing_order("전달취소")
    desk.send(called_back, "2026-12-14T11:00", 1)
    desk.act(called_back, "drawing", "2026-12-14T11:20", "cancel-transfer")

    asked = desk.drawing_order("수정요청")
    desk.send(asked, "2026-12-11T10:00", 1, 2)
    desk.act(asked, "sales", "2026-12-14T09:30", "request-revision", note="손잡이 위치를 왼쪽으로",
             target_drawing_keys=[f"orders/{asked}/drawing/plan-1.png"])

    taken_back = desk.drawing_order("수정요청취소")
    desk.send(taken_back, "2026-12-11T10:30", 1)
    desk.act(taken_back, "sales", "2026-12-14T09:40", "request-revision", note="높이를 낮춰 주세요")
    desk.act(taken_back, "sales", "2026-12-14T09:50", "cancel-revision-request", reason="그대로 진행")

    again = desk.drawing_order("다시전달")
    desk.send(again, "2026-12-10T10:00", 1, 2)
    first = f"orders/{again}/drawing/plan-1.png"
    desk.act(again, "sales", "2026-12-11T10:00", "request-revision", note="문짝을 둘로", target_drawing_keys=[first])
    request = desk.read(again)["drawing_transfer_history"][-1]
    desk.act(again, "drawing", "2026-12-15T09:50", "request-revision-check", request_at=request["at"],
             by_user_id=request["by_user_id"], checked=True)
    desk.send(again, "2026-12-15T10:00", 3, is_retransfer=True, replace_target_keys=[first])

    one_less = desk.drawing_order("한장빠짐")
    desk.send(one_less, "2026-12-14T13:00", 1, 2, 3)
    desk.act(one_less, "drawing", "2026-12-14T13:30", "drawing/files/remove",
             key=f"orders/{one_less}/drawing/plan-2.png", reason="같은 도면이 두 번 올라갔어요")


def seed_final(desk: DrawingDesk) -> None:
    """확정한 주문 — 고객이 확인한 것 · 그냥 확정 · 제품 하나를 취소한 것."""
    customer = desk.drawing_order("고객확인")
    desk.send(customer, "2026-12-14T14:00", 1)
    desk.confirm(customer, "2026-12-15T09:00", customer_ok=True, customer_ok_via="PHONE", customer_ok_note="통화로 확인")

    final = desk.drawing_order("확정")
    desk.send(final, "2026-12-14T14:30", 1, 2)
    desk.confirm(final, "2026-12-15T09:10")

    cancelled = desk.drawing_order("취소제품", items=TWO_ITEMS)
    desk.send(cancelled, "2026-12-14T15:00", 1, 2)
    desk.confirm(cancelled, "2026-12-15T09:20")
    desk.act(cancelled, "sales", "2026-12-15T10:00", f"items/{SECOND}/cancel", reason="customer_change",
             note="신발장은 빼기로 했어요", exclude_drawing_keys=[f"orders/{cancelled}/drawing/plan-2.png"])


def seed_final_two(desk: DrawingDesk) -> None:
    """확정했고 제품이 둘 남은 주문 — 확정한 뒤 제품 하나를 취소할 수 있다."""
    order_id = desk.drawing_order("확정둘", items=TWO_ITEMS)
    desk.send(order_id, "2026-12-14T15:30", 1, 2)
    desk.confirm(order_id, "2026-12-15T09:30")


def _to_factory(desk: DrawingDesk, name: str, *numbers: int, items: list[dict] | None = None) -> int:
    """도면을 확정해 생산 단계로 넘어간 주문. 도면팀이 고객컨펌을 승인한다."""
    order_id = desk.drawing_order(name, **({"items": items} if items else {}))
    desk.send(order_id, "2026-12-09T10:00", *numbers)
    desk.confirm(order_id, "2026-12-09T14:00")
    desk.act(order_id, "drawing", "2026-12-09T14:30", "transfer-drawing", keep_current=True, note="최종 도면이에요")
    desk.act(order_id, "admin", "2026-12-09T15:00", "quest/approve", idempotency_key=f"fixture-{order_id}")
    return order_id


def seed_factory(desk: DrawingDesk) -> None:
    """생산에 간 뒤의 도면 — 공장이 둘 · 공장이 고쳐 달라고 함 · 고치는 중 · 반려한 요청."""
    two = _to_factory(desk, "공장둘", 1, 2, items=TWO_ITEMS)
    desk.act(two, "admin", "2026-12-10T09:00", "drawing/sheet-factory", confirmed=True,
             items=[{"key": f"orders/{two}/drawing/plan-2.png", "factory": 2}], idempotency_key=f"factory-{two}")

    for name, after in (("고치기요청", None), ("고치는중", "start"), ("요청반려", "reject")):
        order_id = _to_factory(desk, name, 1, 2)
        target = [{"key": f"orders/{order_id}/drawing/plan-1.png"}]
        desk.act(order_id, "foreman", "2026-12-15T11:00", "production/drawing-request",
                 targets=target, note="측판 치수가 안 맞아요")
        if after == "start":
            desk.act(order_id, "drawing", "2026-12-15T13:00", "drawing/fix/start", targets=target)
        elif after == "reject":
            rid = desk.read(order_id)["drawing_fix"]["requests"][0]["id"]
            desk.act(order_id, "drawing", "2026-12-15T13:10", f"drawing/fix/requests/{rid}/reject", note="치수가 맞아요")


def seed_as(desk: DrawingDesk) -> None:
    """완료한 주문의 AS 도면 — 요청 · 전달 · 다시 고침 · 확정."""
    for name, steps in (("AS도면요청", 0), ("AS도면전달", 1), ("AS도면수정", 2), ("AS도면확정", 3)):
        order_id = desk.drawing_order(name, stage="COMPLETED", build_day="2026-11-20")
        desk.act(order_id, "cs_manager", "2026-12-12T10:00", "as/register", as_content="오른쪽 문이 처졌어요",
                 drawing_request={"memo": "문짝 한 짝"})
        if steps:
            url = f"/api/orders/{order_id}/drawing/as/files"
            desk.upload("drawing", "2026-12-13T10:00", url, sheet_png(steps, (800, 560)), "as-door.png")
            desk.act(order_id, "drawing", "2026-12-13T10:30", "drawing/as/transfer", note="문짝 도면이에요")
        if steps == 2:
            desk.act(order_id, "cs_manager", "2026-12-14T10:00", "drawing/as/request-revision", reason="손잡이 위치")
        if steps == 3:
            desk.act(order_id, "cs_manager", "2026-12-14T10:10", "drawing/as/confirm")
