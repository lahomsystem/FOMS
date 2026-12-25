"""변경 로그 화면을 여는 주소. 내용은 화면이 API 로 불러온다."""

from __future__ import annotations

from flask import render_template

from foms.core.auth import login_required

__all__ = ["NEW_VIEWS"]


@login_required
def change_logs() -> str:
    """변경 로그 화면. 로그인한 사람이면 누구나 자기가 바꾼 것만 본다."""
    return render_template("records/changes.html")


#: endpoint 이름 → 새 view.
NEW_VIEWS = {"admin.change_logs": change_logs}
