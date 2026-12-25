"""AI 상담 초안 [보내기] · [수정하기] 짧은 화면."""

from __future__ import annotations

from flask import abort, current_app, g, make_response, render_template, request

from foms.areas.assistant.service.edit.detail import DetailResult, photo_for_view
from foms.areas.assistant.service.send.auth import can_use_send_screen
from foms.areas.assistant.service.send.view import screen_view
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.datetime_kst import now_kst

MODE_SEND, MODE_EDIT = "send", "edit"


def _screen(turn_id: int, mode: str):
    """두 화면 공통 — 권한(상담 직원 · ADMIN) → 재료(읽기만) → 렌더(캐시 · 색인 · 보낸 곳 주소 없음)."""
    user = getattr(g, "current_user", None)
    if not can_use_send_screen(user):
        response = make_response(render_template("cs/cs_agent_send.html", view=None, mode=mode, denied=True), 403)
    else:
        view = screen_view(get_db(), turn_id, user, chat_hint=request.args.get("c"),
                           secret_key=current_app.secret_key, now=now_kst())
        if view is None:
            abort(404)
        response = make_response(render_template("cs/cs_agent_send.html", view=view, mode=mode, denied=False,
                                                  chat_hint=request.args.get("c")))
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Robots-Tag"] = "noindex, nofollow"
    return response


@login_required
def cs_agent_send_screen(turn_id: int):
    """보내기 확인 화면 — 보낼 글(메모의 '손님께 보낼 답')을 보이고 [보내기] · [수정하기] · [버리기]."""
    return _screen(turn_id, MODE_SEND)


@login_required
def cs_agent_edit_screen(turn_id: int):
    """수정하기 화면 — 고치는 칸 · '고칠 말'(AI 다시 쓰기) · 고친 까닭 · 보내기 · 버리기."""
    return _screen(turn_id, MODE_EDIT)


@login_required
def cs_agent_edit_photo(turn_id: int, seq: int):
    """자세한 이유 사진 원본 — ADMIN · 올린 직원(24시간)만. 권한 밖 403 · 없음 · 지움 404(글 없이)."""
    user = getattr(g, "current_user", None)
    if not can_use_send_screen(user):
        abort(403)
    found = photo_for_view(get_db(), turn_id=turn_id, seq=seq, user=user, now=now_kst())
    if isinstance(found, DetailResult):
        abort(found.status)
    data, content_type = found
    response = make_response(data)
    response.headers["Content-Type"] = content_type
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Content-Disposition"] = "inline"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Robots-Tag"] = "noindex, nofollow"
    return response


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "cs_agent_send_page.cs_agent_send_screen": cs_agent_send_screen,
    "cs_agent_send_page.cs_agent_edit_screen": cs_agent_edit_screen,
    "cs_agent_send_page.cs_agent_edit_photo": cs_agent_edit_photo,
}
