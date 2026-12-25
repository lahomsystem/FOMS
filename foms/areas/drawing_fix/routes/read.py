"""도면 고치기 진행 읽기의 주소."""

from __future__ import annotations

from typing import Any

from flask import g, jsonify, request
from sqlalchemy.exc import SQLAlchemyError

from foms.areas.drawing_base.service.confirm_cleanup import resolve_final_drawing_files
from foms.areas.drawing_base.service.confirm_drawing_gate import effective_drawing_status
from foms.areas.drawing_base.service.transfer import is_drawing_hotfix_stage
from foms.areas.drawing_fix.queries.transfer import load_marks
from foms.areas.drawing_fix.service.progress import drawings_progress, order_made_warning, worked_warnings
from foms.areas.drawing_fix.service.read import _preview_files, _targets_needed
from foms.areas.drawing_fix.service.transfer import STAGE_CONSTRUCTION, STAGE_PRODUCTION
from foms.areas.drawing_handoff.service.transfer_plan import (
    changed_line,
    changed_numbers,
    changed_old_entries,
    is_manual_file,
    plan_transfer_files,
)
from foms.core.db import get_db
from foms.services.erp_display import _ensure_dict
from foms.services.erp_policy import is_drawing_workbench_participant
from foms.services.orders.state_axes import read_main_stage
from models import Order

_LIST_CAP = 60


def _fail(status: int, code: str, message: str):
    return jsonify({"success": False, "data": {"code": code}, "error": message}), status


def _arg_list(name: str) -> list[str]:
    return [str(v).strip() for v in request.args.getlist(name)[:_LIST_CAP]]


def _plan(order: Order, sd: dict[str, Any], marks: list[Any], hotfix: bool) -> dict[str, Any]:
    """보내기 미리 보기 — 전달 API 와 같은 자리 계산 · 같은 경고."""
    new_files, picks = _preview_files(order, sd, _arg_list("sheet"), _arg_list("pick"))
    old_files = list(sd.get("drawing_current_files") or [])
    plan = plan_transfer_files(
        old_files, new_files, sd, drawing_status=effective_drawing_status(sd, default="PENDING"), hotfix=hotfix,
        mode=str(request.args.get("mode") or ""), replace_target_keys=_arg_list("target"),
        is_retransfer=request.args.get("retransfer") == "1", picks=picks if hotfix else None)
    targets_needed = _targets_needed(sd, old_files, new_files, hotfix)
    if plan.error:
        return {"error": plan.error, "changed": None, "changed_line": "", "warnings": [], "order_made": False,
                "sheet_taken": [], "targets_needed": targets_needed}
    changed = changed_numbers(old_files, plan.updated_files, plan.pairs)
    stage = read_main_stage(order)
    warnings: list[dict[str, Any]] = []
    if stage == STAGE_CONSTRUCTION:
        warnings = order_made_warning()
    elif stage == STAGE_PRODUCTION:
        warnings = worked_warnings(sd, marks, changed_old_entries(old_files, plan.updated_files))
    return {"error": None, "changed": changed, "changed_line": changed_line(changed), "warnings": warnings,
            "order_made": stage == STAGE_CONSTRUCTION, "sheet_taken": _sheet_taken(sd, old_files, new_files, hotfix),
            "targets_needed": targets_needed}


def _sheet_taken(sd: dict[str, Any], old_files: list, new_files: list, hotfix: bool) -> list[str]:
    """이번 시트 파일만으로 바뀌거나 빠지는 옛 도면 key — 파일 고르기가 그 도면 단추를 끈다(고르면 서버 400 PICK_TARGET, 셋째 판 4).

    마법사에서 지운 시트의 옛 판(빠짐)도 들어간다. 직접 올린 파일은 빼고 같은 함수로 다시 계산한다(쿼리 0).
    """
    sheets_only = [f for f in new_files if not is_manual_file(f)]
    plan = plan_transfer_files(old_files, sheets_only, sd, drawing_status=effective_drawing_status(sd, default="PENDING"),
                               hotfix=hotfix, mode=str(request.args.get("mode") or ""), replace_target_keys=_arg_list("target"),
                               is_retransfer=request.args.get("retransfer") == "1", picks={} if hotfix else None)
    if plan.error or not sheets_only:
        return []
    return [str(f.get("key") or "") for _no, f in changed_old_entries(old_files, plan.updated_files)]


def api_drawing_fix_progress(order_id: int):
    """도면별 공장 진행(+ 보낼 것을 주면 미리 보기) — 로그인 안 됨 401, 볼 수 없는 사람 403, 없는 주문 404."""
    user = getattr(g, "current_user", None)
    if user is None:
        return _fail(401, "AUTH_REQUIRED", "다시 로그인해 주세요.")
    db = get_db()
    try:
        order = db.query(Order).filter(Order.id == order_id, Order.active_filter(), Order.is_erp_order.is_(True)).first()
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
        return _fail(500, "READ_FAILED", "진행을 받아 오지 못했어요. 잠시 뒤 다시 해 주세요.")
    response = jsonify({"success": True, "data": data, "error": None})
    response.headers["Cache-Control"] = "private, no-store"
    return response, 200
