"""파일 열람 기록 화면을 여는 주소."""

from __future__ import annotations

from flask import render_template, request

from foms.areas.records.schemas import file_access_filters, page_number
from foms.areas.records.service.file_access import screen_values
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.web.auth import role_required

__all__ = ["NEW_VIEWS"]


@login_required
@role_required(["ADMIN"])
def file_access_logs() -> str:
    """파일 열람 기록 화면(관리자만). 누가 언제 어떤 파일을 열었는지 한 쪽씩 보여 준다."""
    filters = file_access_filters(request.args)
    return render_template("records/file_access.html", **screen_values(get_db(), filters, page_number(request.args)))


#: endpoint 이름 → 새 view.
NEW_VIEWS = {"admin.file_access_logs": file_access_logs}
