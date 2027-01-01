"""첨부 이름으로 찾는 주소."""

from __future__ import annotations

from flask import jsonify, request

from foms.areas.attachments.routes.common import refused
from foms.areas.attachments.service.listing import SearchTerms, search_attachments
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.error_logging import log_handled_exception


def _typed(name: str) -> str:
    """주소 뒤에 적어 보낸 글자. 앞뒤 빈칸은 뗀다."""
    return request.args.get(name, "").strip()


@login_required
def api_search_attachments():
    """모든 주문의 첨부를 이름 · 종류 · 주문 번호로 찾는다."""
    try:
        terms = SearchTerms(
            text=_typed("q"), category=_typed("category"), file_type=_typed("file_type"), order_id=_typed("order_id"),
            page=max(request.args.get("page", 1, type=int), 1),
            per_page=min(request.args.get("per_page", 50, type=int), 100),
        )
        return jsonify({"success": True, **search_attachments(get_db(), terms)})
    except Exception:  # noqa: BLE001 — 어떤 오류든 화면이 읽는 꼴로 답한다
        log_handled_exception()
        return refused("파일을 검색하지 못했습니다. 잠시 뒤 다시 해 주세요.", 500)


NEW_VIEWS = {"attachments.api_search_attachments": api_search_attachments}
