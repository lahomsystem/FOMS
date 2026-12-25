"""협력사 시공 달력을 읽는 주소."""

from __future__ import annotations

from flask import g, jsonify, request

from foms.areas.partner_portal.service.construction_calendar import partner_construction_calendar
from foms.core.db import get_db
from foms.services.auth.partner_scope import partner_required


@partner_required
def construction_calendar():
    """희망 시공일 고르기 달력의 칸 숫자(?month=YYYY-MM) — 전체 시공 건수 · 내 회사 출고가(§18.4)."""
    cal = partner_construction_calendar(get_db(), g.current_user.partner_org_id, request.args.get("month"))
    data = {k: cal[k] for k in ("month", "label", "prev", "next", "days", "construction_total", "own_amount_label")}
    return jsonify({"success": True, "data": data, "error": None})
