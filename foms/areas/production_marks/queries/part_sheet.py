"""part_sheet.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

from typing import Any

from flask import g, get_template_attribute, jsonify, request, url_for
from sqlalchemy.exc import SQLAlchemyError

from foms.areas.production_base.service.factory_constants import FACTORIES
from foms.areas.production_base.service.home_access import can_view_production_home
from foms.areas.production_base.service.lang import bind_lang, t
from foms.areas.production_base.service.materials_card import material_cell
from foms.areas.production_base.service.part_access import can_override_marks, writable_factories
from foms.areas.production_base.service.part_constants import PRODUCTION_PART_KEYS
from foms.areas.production_base.service.part_marks_query import order_marks
from foms.areas.production_base.service.part_progress import step_api_extras
from foms.areas.production_base.service.pc_sheet import START_NOTE, build_part_sheet
from foms.areas.production_base.service.pc_view import pc_row_view
from foms.areas.production_base.service.production_read_model import fetch_production_current_run_starts
from foms.areas.production_base.service.ship_dates import ship_fields
from foms.areas.production_marks.queries.lang_reply import reply_lang
from foms.areas.production_marks.schemas.part_sheet import PC_MACROS
from foms.core.db import get_db
from foms.services.datetime_kst import get_today_kst
from foms.services.orders.drawing_fix import confirm_extras
from foms.services.orders.order_mutation_policy import user_can_read_order
from foms.services.orders.state_axes import read_main_stage
from models import Order


def _fail(status: int, code: str, message: str):
    return jsonify({"success": False, "data": {"code": code}, "error": message}), status


def _parse(args: Any) -> tuple[int, str] | None:
    """질의 → (주문 id, 파트). 틀리면 None."""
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
    """그 줄의 PC 공정 칸 · 상태 칸 HTML 과 늦음 표(생산 단계가 아니면 비운다 — 화면은 칸을 그대로 둔다). ``mat`` = 자재 칸 값(스위치 켬만)."""
    if read_main_stage(order) != "PRODUCTION":
        return {"cells_html": None, "status_html": None, "late": None}
    today = get_today_kst()
    row = pc_row_view(int(order.id), sd, order.erp_construction_date, marks, starts.get(int(order.id)),
                      int(order.id) in starts, today, ship=ship_fields(order, today))
    row["mat"] = mat  # 다시 그린 공정 칸에도 자재 칸이 남게(materials_card.material_cell — 꺼짐이면 None, 칸 없음)
    return {"cells_html": str(get_template_attribute(PC_MACROS, "pc_steps")(row)),
            "status_html": str(get_template_attribute(PC_MACROS, "pc_status")(row)),
            "late": (row.get("pc_late") or {}).get("level")}


def api_part_sheet():
    """한 주문 · 한 파트의 도면 목록(창 자료) — 볼 수 없는 사람 403, 질의가 틀리면 400, 없는 주문 404."""
    user = getattr(g, "current_user", None)
    if user is None:
        return _fail(401, "AUTH_REQUIRED", "로그인이 필요해요.")
    if not can_view_production_home(user) or not user_can_read_order(user, None):
        return _fail(403, "FORBIDDEN", "생산 화면을 볼 수 있는 직원만 볼 수 있어요.")
    parsed = _parse(request.args)
    if parsed is None:
        return _fail(400, "BAD_REQUEST", "주문 번호나 파트 값이 올바르지 않아요.")
    order_id, part = parsed
    # 영어 계정: 줄 매크로(공정 칸 · 상태 칸)가 사람 글 칸에 표지를 달고(화면 스크립트가 바꿀 때 건너뛴다), 줄 이름은 '도면 1/3' = 몇째 장
    # (Drawing 1/3 — 글 조각만으로는 날짜 탭의 내려온 수 'Drawings 11/14' 와 못 가른다). 한글은 그대로.
    lang = bind_lang(reply_lang())
    db = get_db()
    try:
        order = (db.query(Order).filter(Order.id == order_id, Order.active_filter(), Order.is_erp_order.is_(True))
                 .first())
        if order is None:
            return _fail(404, "NOT_FOUND", "주문을 찾을 수 없어요.")
        marks = order_marks(db, order_id)
        starts = fetch_production_current_run_starts(db, [order])
        mat = material_cell(db, order, user)
    except SQLAlchemyError:
        db.rollback()
        return _fail(500, "READ_FAILED", "도면 목록을 받아 오지 못했어요. 잠시 뒤 다시 해 주세요.")
    sd = order.structured_data if isinstance(order.structured_data, dict) else {}
    production = sd.get("production") if isinstance(sd.get("production"), dict) else {}
    hold = production.get("hold") if isinstance(production.get("hold"), dict) else {}
    can_write = can_override_marks(user)
    # 2공장: 쓸 수 있는 사람(관리자 · 반장)은 자기 공장 줄만 단추(남의 공장 줄은 보기만 — C6). 보기만 하는 사람은 지금 그대로.
    sheet = build_part_sheet(sd, marks, part, hold_active=bool(hold.get("active")), viewer_id=getattr(user, "id", None),
                             writable=writable_factories(user) if can_write else FACTORIES, lead=can_write)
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
            **confirm_extras(sd)}  # 막힌 도면이 있으면 [모두 완료 처리] 확인 창 본문 재료(2026-11-25 §2-4)
    response = jsonify({"success": True, "data": data, "error": None})
    response.headers["Cache-Control"] = "private, no-store"
    return response, 200
