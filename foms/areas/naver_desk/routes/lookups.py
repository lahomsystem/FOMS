"""붙일 주문 찾기와 취소 · 반품 미리 보기 주소."""

from __future__ import annotations

from flask import abort, jsonify, render_template, request, session

from foms.areas.naver.service.order_candidates import search_orders_for_attach
from foms.areas.naver_desk.service.claim_scope import _link_by_id, _normalize_product_order_ids
from foms.areas.naver_desk.service.siblings import _claim_plan_view
from foms.core.auth import login_required, role_required
from foms.core.db import get_db
from foms.services.feature_flags import is_naver_partial_claim_enabled, is_naver_workbench_enabled

__all__ = ["NEW_VIEWS"]


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def naver_ingest_order_search(link_id: int) -> str:
    """붙일 주문을 이름 · 전화 · 주문번호로 찾아 결과 조각을 그린다.

    저절로 찾아 주는 후보는 받는 사람 전화 · 주문한 사람 전화 · 이름과 주소만 본다. 다시 결제한
    사람이 다른 이름 · 전화 · 주소를 쓰면 후보가 하나도 없어 붙이기 단추도 나오지 않는다. 그때
    직원이 여기서 직접 찾는다. 찾는 일은 :func:`search_orders_for_attach` 가 한다.

    읽기만 한다. 붙이는 것은 ``POST .../attach`` 가 한다.

    Query:
        ``q``: 찾는 말(이름 · 전화 · 주문번호). 너무 짧으면 찾지 않고 그렇다고 알린다.

    Returns:
        결과 조각 HTML. 그런 연결 줄이 없으면 404.
    """

    db = get_db()
    link = _link_by_id(db, link_id)
    if link is None:
        abort(404)
    return render_template(
        "admin/partials/naver_workbench_seek.html",
        seek=search_orders_for_attach(db, link, query=request.args.get("q", "")),
        seek_link_id=link_id,
    )


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def naver_ingest_claim_plan(link_id: int):
    """취소 · 반품을 보내기 전에 무엇이 나갈지 미리 보여 준다. 창에서 체크를 바꿀 때마다 부른다.

    실제로 보낼 때와 같은 함수(:func:`fulfillment.plan_claim_scope`)로 셈해 보낼 목록 · 차례 ·
    함께 딸려 가는 것 · 못 보내는 까닭을 준다. 화면이 따로 세면 창에 적힌 목록과 정말 나가는
    목록이 달라질 수 있고, 취소 · 반품은 되돌릴 수 없다.

    읽기만 한다. 네이버를 부르지 않는다.

    Query:
        ``action``: ``cancel`` 또는 ``return``. 그 밖의 값은 400.
        ``po``: 상품주문 id 를 쉼표로 이은 것. 아예 없으면 보낼 수 있는 전부를 고른 것이고,
            ``po=`` 처럼 비어 있으면 아무것도 고르지 않은 것이다(``todo`` 가 비고 ``ok`` 가 거짓).

    Returns:
        ``{"success": True, "data": <plan_view>, "error": None}``. 작업대나 일부만 취소하는
        기능이 꺼져 있으면 404, 그런 연결 줄이 없어도 404.
    """

    user_id = session.get("user_id")
    if not (is_naver_workbench_enabled(user_id) and is_naver_partial_claim_enabled(user_id)):
        abort(404)
    action = str(request.args.get("action") or "").strip().lower()
    if action not in ("cancel", "return"):
        return jsonify({"success": False, "data": None,
                        "error": "action 이 올바르지 않습니다."}), 400
    db = get_db()
    link = _link_by_id(db, link_id)
    if link is None:
        abort(404)
    po = request.args.get("po")
    ids = None if po is None else _normalize_product_order_ids(po.split(","))
    return jsonify({"success": True,
                    "data": _claim_plan_view(db, link, action, ids),
                    "error": None})


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "admin.naver_ingest_order_search": naver_ingest_order_search,
    "admin.naver_ingest_claim_plan": naver_ingest_claim_plan,
}
