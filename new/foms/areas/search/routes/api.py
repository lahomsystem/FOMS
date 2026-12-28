"""통합 검색의 주소(자료로 주는 답과 화면 조각)."""

from __future__ import annotations

from typing import Any

from flask import g, jsonify, render_template, request

from foms.areas.search.queries.orders import construction_scope_user
from foms.areas.search.service.hits import search_unified
from foms.core.auth import login_required
from foms.core.db import get_db


def _find() -> dict[str, Any]:
    """주소에 적힌 검색어와 묶음대로 찾는다. 모르는 묶음은 모두 보는 것으로 친다."""
    query = (request.args.get("q") or "").strip()
    group = (request.args.get("group") or "all").strip().lower()
    if group not in {"all", "customer", "order", "drawing"}:
        group = "all"
    found = search_unified(
        get_db(),
        query,
        group=group,  # type: ignore[arg-type]
        restrict_to_user=construction_scope_user(getattr(g, "current_user", None)),
    )
    return {"results": found, "active_group": group, "query": query}


@login_required
def api_foms_search() -> tuple[Any, int]:
    """검색 결과를 자료로 준다. ``q`` 는 검색어, ``group`` 은 all · customer · order · drawing."""
    return jsonify({"success": True, "data": _find()["results"]}), 200


@login_required
def api_foms_search_fragment() -> str:
    """검색 창에 끼워 넣을 결과 조각을 준다. 받는 값은 자료 답과 같다."""
    return render_template("search/results.html", **_find())


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "foms_search.api_foms_search": api_foms_search,
    "foms_search.api_foms_search_fragment": api_foms_search_fragment,
}
