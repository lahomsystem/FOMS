"""위험한 운영 작업을 관리자가 확인하고 승인하는 화면."""

from __future__ import annotations

import uuid
from typing import Any

from flask import abort, flash, g, redirect, render_template, request, url_for
from werkzeug.security import check_password_hash

from foms.areas.operations.queries.approvals import find_approval
from foms.areas.operations.service.approvals import masked_detail
from foms.core.auth import log_access, login_required
from foms.core.clock import now_utc_naive
from foms.core.db import get_db
from foms.services.security.ops_approval import ApprovalConsumeError, approve_request
from foms.web.auth import role_required
from models import OpsApprovalRequest

__all__ = ["NEW_VIEWS"]


@login_required
@role_required(["ADMIN"])
def ops_approval_review(approval_id: str) -> Any:
    """승인 요청을 보여 주고, 비밀번호를 다시 확인한 뒤 승인한다.

    승인한 사람은 로그인한 사람으로만 적는다. 화면에서 보낸 값은 쓰지 않는다.
    """
    approval_id = _normalize_approval_id(approval_id)
    row = find_approval(get_db(), approval_id)
    if row is None:
        abort(404)
    if request.method == "GET":
        return _review_page(row)
    if not check_password_hash(g.current_user.password, request.form.get("current_password") or ""):
        log_access(f"ops 승인 재인증 실패 (approval={approval_id})", g.current_user.id)
        flash("현재 비밀번호가 일치하지 않습니다.", "error")
        return _review_page(row), 403
    return _approve(row, approval_id)


def _normalize_approval_id(raw: str) -> str:
    """주소에 적힌 승인 번호를 정해진 모양으로 바꾼다. 번호 모양이 아니면 404.

    엉뚱한 글자를 그대로 찾으면 PostgreSQL 이 오류를 내므로 DB 에 묻기 전에 거른다.
    """
    try:
        return str(uuid.UUID(str(raw)))
    except (ValueError, AttributeError, TypeError):
        abort(404)


def _review_page(row: OpsApprovalRequest) -> str:
    return render_template("operations/approval.html", detail=masked_detail(row))


def _approve(row: OpsApprovalRequest, approval_id: str) -> Any:
    db = get_db()
    user = g.current_user
    try:
        approve_request(db, approval_id=approval_id, approver_user_id=user.id, now=now_utc_naive())
        db.commit()
    except ApprovalConsumeError as exc:
        db.rollback()
        flash(f"승인할 수 없습니다: {exc}", "error")
        return _review_page(find_approval(db, approval_id) or row), 409
    log_access(f"ops 승인 완료 (approval={approval_id}, op={row.operation_type})", user.id)
    flash("승인되었습니다.", "success")
    return redirect(url_for("admin.ops_approval_review", approval_id=approval_id))


#: endpoint 이름 → 새 view.
NEW_VIEWS = {"admin.ops_approval_review": ops_approval_review}
