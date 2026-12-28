"""도면 준비물 — AS 도면과 도면 고치기의 드문 갈래.

접수 없이 끝난 주문 · 접수만 한 주문 · 아직 보내지 않은 그림 · 협력사 주문 · 지운 주문과, 공장에서 일이 시작됐거나 끝난 주문.
"""
from __future__ import annotations

import sys
from itertools import count
from types import SimpleNamespace

from tools.qa.fixtures.drawing_desk import DrawingDesk, sheet_png
from tools.qa.fixtures.drawing_orders import TWO_ITEMS, _to_factory
from tools.qa.fixtures.drawing_wizard_state import _wizard_order, new_sheet, save_draft, save_sheets, second_sheet

#: AS 도면 파일을 받는 옛 모듈과 새 모듈. 새 모듈은 스위치를 켠 서버에만 올라와 있다.
AS_FILE_MODULES = ("foms.services.orders.as_drawing_files", "foms.areas.drawing_as.service.drawing_files")
FINISHED = {"stage": "COMPLETED", "build_day": "2026-11-20"}


def number_as_files() -> None:
    """요청이 올리는 AS 도면의 번호(`asf_…`)를 1번부터 차례로 나오게 한다.

    비교 도구가 이 번호를 가리지 못하고, 주소 목록이 방금 올린 그림을 지우려면 번호를 미리 알아야 한다.
    """
    numbers = count(1)
    numbered = SimpleNamespace(uuid4=lambda: SimpleNamespace(hex=f"{next(numbers):012x}" + "0" * 20))
    for name in AS_FILE_MODULES:
        if name in sys.modules:
            sys.modules[name].uuid = numbered


def hold_menu_defaults() -> None:
    """팀 기본 메뉴를 한 번만 읽게 한다.

    앱은 이 값을 실제 시간으로 30초마다 다시 읽는다. 두 서버가 다시 읽는 장면이 어긋나면 같은 코드에서도 SQL 횟수가 하나 다르다.
    """
    from foms.services.common import menu_choice

    menu_choice._TTL_SEC = float("inf")
    menu_choice.clear_cache()  # 심는 동안 읽은 값에는 30초가 이미 걸려 있다


def seed_as_more(desk: DrawingDesk) -> None:
    """AS 도면을 시작하기 전의 주문과 시작할 수 없는 주문."""
    import models

    desk.drawing_order("AS접수없음", **FINISHED)

    received = desk.drawing_order("AS접수만", **FINISHED)
    desk.act(received, "cs_manager", "2026-12-12T11:00", "as/register", as_content="서랍이 안 닫혀요")

    waiting = desk.drawing_order("AS도면임시", **FINISHED)
    desk.act(waiting, "cs_manager", "2026-12-12T11:10", "as/register", as_content="선반이 휘었어요",
             drawing_request={"memo": "선반 두 장"})
    desk.upload("drawing", "2026-12-13T11:00", f"/api/orders/{waiting}/drawing/as/files", sheet_png(4, (800, 560)),
                "as-shelf.png")

    partner = desk.drawing_order("AS협력사", **FINISHED)
    desk.change(partner, {"partner_org_id": desk.db.get(models.User, desk.users["partner"][0]).partner_org_id})
    deleted = desk.drawing_order("AS지운주문", **FINISHED)
    desk.change(deleted, {"status": "DELETED"})


def _finish_factory(desk: DrawingDesk, order_id: int, moment: str, factory: int) -> None:
    """그 공장의 제작을 끝낸다. 모든 공장이 끝나면 시공 단계로 넘어간다."""
    desk.act(order_id, "admin", moment, "production/factory-done", factory=factory, done=True,
             idempotency_key=f"done-{order_id}-{factory}")


def seed_fix_more(desk: DrawingDesk) -> None:
    """공장에서 일이 시작된 주문 · 한 공장만 끝난 주문 · 다 끝나 시공을 기다리는 주문 · 마법사로 보낸 생산 주문."""
    working = _to_factory(desk, "작업중", 1, 2)
    desk.post("foreman", "2026-12-15T14:00", "/api/production/part-marks",
              {"order_id": working, "drawing_key": f"orders/{working}/drawing/plan-1.png", "part": "cut",
               "action": "take", "seen": "none"})

    half = _to_factory(desk, "한공장끝", 1, 2, items=TWO_ITEMS)
    desk.act(half, "admin", "2026-12-10T09:30", "drawing/sheet-factory", confirmed=True,
             items=[{"key": f"orders/{half}/drawing/plan-2.png", "factory": 2}], idempotency_key=f"factory-{half}")
    _finish_factory(desk, half, "2026-12-15T15:00", 2)

    _finish_factory(desk, _to_factory(desk, "시공대기", 1, 2), "2026-12-15T15:10", 1)

    order_id, name, photo = _wizard_order(desk, "마법사생산")
    sheets = [new_sheet(name, photo), second_sheet(name)]
    save_sheets(desk, order_id, "2026-12-08T09:20", sheets)
    for number, sheet in enumerate(sheets, 1):
        save_draft(desk, order_id, f"2026-12-08T09:2{number}", sheet, number)
    desk.act(order_id, "drawing", "2026-12-08T09:40", "drawing-wizard/transfer-pending", note="도면 두 장이에요")
    desk.confirm(order_id, "2026-12-09T14:00")
    desk.act(order_id, "drawing", "2026-12-09T14:30", "transfer-drawing", keep_current=True, note="최종 도면이에요")
    desk.act(order_id, "admin", "2026-12-09T15:00", "quest/approve", idempotency_key=f"fixture-{order_id}")
    save_draft(desk, order_id, "2026-12-15T16:00", sheets[0], 3)
