"""도면 고치기 진행 읽기의 주소."""

from __future__ import annotations

from typing import Any

from flask import g, jsonify, request
from sqlalchemy.exc import SQLAlchemyError

from foms.areas.drawing_base.service.confirm_cleanup import resolve_final_drawing_files
from foms.areas.drawing_base.service.confirm_drawing_gate import effective_drawing_status
from foms.areas.drawing_base.service.final_drawing_gate import is_final_upload
from foms.areas.drawing_base.service.transfer import is_drawing_hotfix_stage
from foms.areas.drawing_fix.queries.orders import read_active_order
from foms.areas.drawing_fix.queries.transfer import load_marks
from foms.areas.drawing_fix.service.progress import drawings_progress, order_made_warning, worked_warnings
from foms.areas.drawing_fix.service.read import preview_files
from foms.areas.drawing_fix.service.transfer import STAGE_CONSTRUCTION, STAGE_PRODUCTION, manual_picks
from foms.areas.drawing_handoff.service.transfer_plan import (
    changed_line,
    changed_numbers,
    changed_old_entries,
    plan_transfer_files,
)
from foms.core.db import get_db
from foms.services.erp_display import _ensure_dict
from foms.services.erp_policy import is_drawing_workbench_participant
from foms.services.error_logging import log_handled_exception
from foms.services.orders.state_axes import read_main_stage
from models import Order

_LIST_CAP = 60


def _fail(status: int, code: str, message: str):
    return jsonify({"success": False, "data": {"code": code}, "error": message}), status


def _arg_list(name: str) -> list[str]:
    return [str(v).strip() for v in request.args.getlist(name)[:_LIST_CAP]]


def _plan(order: Order, sd: dict[str, Any], marks: list[Any], hotfix: bool) -> dict[str, Any]:
    """보내기 미리 보기 — 전달 API 와 같은 자리 계산 · 같은 경고."""
    new_files, picks = preview_files(order, sd, _arg_list("sheet"), _arg_list("pick"), _arg_list("sheetpick"))
    old_files = list(sd.get("drawing_current_files") or [])
    status = effective_drawing_status(sd, default="PENDING")
    final_upload = is_final_upload(order, sd, drawing_status=status, hotfix=hotfix)
    plan = plan_transfer_files(
        old_files, new_files, sd, drawing_status=status, hotfix=hotfix or final_upload,
        mode=str(request.args.get("mode") or ""), replace_target_keys=_arg_list("target"),
        is_retransfer=request.args.get("retransfer") == "1", picks=manual_picks(new_files, picks, old_files))
    if plan.error:
        return {"error": plan.error, "changed": None, "changed_line": "", "warnings": [], "order_made": False}
    changed = changed_numbers(old_files, plan.updated_files, plan.pairs)
    stage = read_main_stage(order)
    warnings: list[dict[str, Any]] = []
    if stage == STAGE_CONSTRUCTION:
        warnings = order_made_warning()
    elif stage == STAGE_PRODUCTION:
        warnings = worked_warnings(sd, marks, changed_old_entries(old_files, plan.updated_files))
    return {"error": None, "changed": changed, "changed_line": changed_line(changed), "warnings": warnings,
            "order_made": stage == STAGE_CONSTRUCTION}


def api_drawing_fix_progress(order_id: int):
    """도면별 공장 진행(+ 보낼 것을 주면 미리 보기) — 로그인 안 됨 401, 볼 수 없는 사람 403, 없는 주문 404."""
    user = getattr(g, "current_user", None)
    if user is None:
        return _fail(401, "AUTH_REQUIRED", "다시 로그인해 주세요.")
    db = get_db()
    try:
        order = read_active_order(db, order_id)
        if order is None:
            return _fail(404, "NOT_FOUND", "주문을 찾을 수 없어요.")
        if not is_drawing_workbench_participant(user, order):
            return _fail(403, "FORBIDDEN", "도면팀이나 관리자만 볼 수 있어요.")
        sd = _ensure_dict(order.structured_data)
        hotfix = is_drawing_hotfix_stage(order)
        marks = load_marks(db, order.id) if hotfix else []
        data: dict[str, Any] = {"order_id": order.id, "hotfix": hotfix, "stage": read_main_stage(order),
                                "drawings": drawings_progress(sd, marks, resolve_final_drawing_files(sd))}
        if "sheet" in request.args or "pick" in request.args:
            data["plan"] = _plan(order, sd, marks, hotfix)
    except SQLAlchemyError:
        db.rollback()
        log_handled_exception("도면 수정 진행")
        return _fail(500, "READ_FAILED", "진행을 받아 오지 못했어요. 잠시 뒤 다시 해 주세요.")
    response = jsonify({"success": True, "data": data, "error": None})
    response.headers["Cache-Control"] = "private, no-store"
    return response, 200
