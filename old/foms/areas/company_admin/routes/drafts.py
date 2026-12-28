"""발송 후 미등록 초안 화면의 주소."""

from __future__ import annotations

from flask import redirect, render_template, session, url_for
from werkzeug.wrappers import Response

from foms.areas.company_admin.routes.notices import show_notices
from foms.areas.company_admin.service.drafts import discard_draft, drafts_page
from foms.core.auth import login_required, role_required
from foms.core.db import get_db

__all__ = ["NEW_VIEWS"]


@login_required
@role_required(["ADMIN"])
def sent_unregistered_drafts() -> str:
    """안내는 보냈는데 주문 등록을 하지 않은 초안 목록."""
    return render_template("company_admin/drafts.html", **drafts_page(get_db()))


@login_required
@role_required(["ADMIN"])
def discard_sent_unregistered_draft(draft_id: int) -> Response:
    """초안 한 건을 버리고 목록으로 돌아간다."""
    show_notices(discard_draft(get_db(), draft_id, session.get("user_id")))
    return redirect(url_for("admin.sent_unregistered_drafts"))


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "admin.sent_unregistered_drafts": sent_unregistered_drafts,
    "admin.discard_sent_unregistered_draft": discard_sent_unregistered_draft,
}
