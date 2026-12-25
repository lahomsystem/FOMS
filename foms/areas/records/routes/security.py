"""보안 로그 화면을 여는 주소."""

from __future__ import annotations

from flask import render_template, request

from foms.areas.records.schemas import page_number, security_log_filters
from foms.areas.records.service.security_log import screen_values
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.web.auth import role_required

__all__ = ["NEW_VIEWS"]


@login_required
@role_required(["ADMIN"])
def security_logs() -> str:
    """보안 로그 화면(관리자만). 조건으로 거른 기록을 한 쪽씩 보여 준다."""
    filters = security_log_filters(request.args)
    return render_template("records/security.html", **screen_values(get_db(), filters, page_number(request.args)))


#: endpoint 이름 → 새 view.
NEW_VIEWS = {"admin.security_logs": security_logs}
