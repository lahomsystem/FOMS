"""한 주문, 한 파트의 도면 목록 창에 자료를 주는 주소."""

from __future__ import annotations

from typing import Any

from flask import g, get_template_attribute, request, url_for
from sqlalchemy.exc import SQLAlchemyError

from foms.areas.production_base.service.factory_constants import FACTORIES
from foms.areas.production_base.service.lang import bind_lang, t, user_lang
from foms.areas.production_base.service.materials_card import material_cell
from foms.areas.production_base.service.part_access import (
    can_override_marks,
    writable_factories,
)
from foms.areas.production_base.service.part_constants import PRODUCTION_PART_KEYS
from foms.areas.production_base.service.part_marks_query import order_marks
from foms.areas.production_base.service.part_progress import step_api_extras
from foms.areas.production_base.service.pc_sheet import START_NOTE, build_part_sheet
from foms.areas.production_base.service.pc_view import pc_row_view
from foms.areas.production_base.service.production_read_model import (
    fetch_production_current_run_starts,
)
from foms.areas.production_base.service.ship_dates import ship_fields
from foms.areas.production_marks.routes.answers import fail, ok, refuse_reader
from foms.areas.production_marks.schemas.part_sheet import PC_MACROS
from foms.core.db import get_db
from foms.core.clock import get_today_kst
from foms.services.error_logging import log_handled_exception
from foms.services.order_hold.access import stops_work
from foms.services.order_hold.work import mark_drawings, work_hold
from foms.services.orders.drawing_fix import confirm_extras
from foms.services.orders.state_axes import read_main_stage
from models import Order


def _parse(args: Any) -> tuple[int, str] | None:
    """주소에 실린 주문 번호와 파트. 틀리면 None."""
    raw = str(args.get("order_id") or "").strip()
    part = str(args.get("part") or "").strip().lower()
    if not raw.isdigit() or int(raw) <= 0 or part not in PRODUCTION_PART_KEYS:
        return None
    return int(raw), part


def _customer(order: Order, sd: dict[str, Any]) -> str:
    parties = sd.get("parties") if isinstance(sd.get("parties"), dict) else {}
    customer = parties.get("customer") if isinstance(parties.get("customer"), dict) else {}
    return str(customer.get("name") or order.customer_name or "-")


def _row_html(order: Order, sd: dict[str, Any], marks: list[Any], starts: dict[int, Any], mat: Any = None) -> dict[str, Any]:
    """PC 목록에서 그 줄의 공정 칸과 상태 칸 HTML, 늦음 표시. 생산 단계가 아니면 비우고 화면은 칸을 그대로 둔다."""
    if read_main_stage(order) != "PRODUCTION":
        return {"cells_html": None, "status_html": None, "late": None}
    today = get_today_kst()
    row = pc_row_view(int(order.id), sd, order.erp_construction_date, marks, starts.get(int(order.id)),
                      int(order.id) in starts, today, ship=ship_fields(order, today))
    row["mat"] = mat  # 다시 그린 공정 칸에도 자재 칸이 남게 한다. 자재 기능이 꺼져 있으면 None
    return {"cells_html": str(get_template_attribute(PC_MACROS, "pc_steps")(row)),
            "status_html": str(get_template_attribute(PC_MACROS, "pc_status")(row)),
            "late": (row.get("pc_late") or {}).get("level")}


def api_part_sheet():
    """한 주문, 한 파트의 도면 목록."""
    user = getattr(g, "current_user", None)
    refused = refuse_reader(user, "생산 화면을 볼 수 있는 직원만 볼 수 있어요.")
    if refused is not None:
        return refused
    parsed = _parse(request.args)
    if parsed is None:
        return fail(400, "BAD_REQUEST", "주문 번호나 파트 값이 올바르지 않아요.")
    order_id, part = parsed
    # 영어로 보는 계정은 줄 이름을 여기서 바꾼다. 화면 스크립트는 글 조각만 보고 '도면 1/3'(몇째 장)과 내려온 도면 수를 가르지 못한다.
    lang = bind_lang(g, user_lang(user))
    db = get_db()
    try:
        order = (db.query(Order).filter(Order.id == order_id, Order.active_filter(), Order.is_erp_order.is_(True))
                 .first())
        if order is None:
            return fail(404, "NOT_FOUND", "주문을 찾을 수 없어요.")
        marks = order_marks(db, order_id)
        starts = fetch_production_current_run_starts(db, [order])
        mat = material_cell(db, order, user)
    except SQLAlchemyError:
        db.rollback()
        log_handled_exception("파트 도면 목록")
        return fail(500, "READ_FAILED", "도면 목록을 받아 오지 못했어요. 잠시 뒤 다시 해 주세요.")
    sd = order.structured_data if isinstance(order.structured_data, dict) else {}
    can_write = can_override_marks(user)
    # 관리자와 반장에게는 자기 공장 줄에만 단추를 준다.
    sheet = build_part_sheet(sd, marks, part, hold_active=stops_work(sd), viewer_id=getattr(user, "id", None),
                             writable=writable_factories(user) if can_write else FACTORIES, lead=can_write)
    hold = work_hold(sd, order.status)
    mark_drawings(sheet["rows"], hold, sd)
    for row in sheet["rows"]:
        row["label"] = t("도면 {no}/{n}", lang, no=row["no"], n=row["of"])
        row["thumb"] = (url_for("erp_production_page.erp_production_part_thumb", order_id=order_id, key=row["key"])
                        if row["image"] else None)
    has_run = int(order.id) in starts
    in_production = read_main_stage(order) == "PRODUCTION"
    data = {"order_id": order_id, "customer_name": _customer(order, sd), "can_write": can_write,
            "me": getattr(user, "id", None), "has_run": has_run,
            "start_note": START_NOTE if in_production and not has_run else None,
            **sheet, **step_api_extras(sd, marks), **_row_html(order, sd, marks, starts, mat),
            **({"hold": f"{hold['label']} · {hold['why']}"} if hold else {}),  # 창 머리에 보일 보류
            **confirm_extras(sd)}  # 막힌 도면이 있으면 [모두 완료 처리] 확인 창에 쓴다
    return ok(data)


#: 옛 endpoint 이름 → 새 view.
NEW_VIEWS = {"production_part_marks.api_part_sheet": api_part_sheet}
