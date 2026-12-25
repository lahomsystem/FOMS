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
    """붙일 주문을 **이름·전화·주문번호로 찾는다** — 후보 0건일 때의 진입점 (T2).

    자동 후보는 세 축뿐이라(수취인 전화·주문자 전화·이름+주소) 재결제가 다른 이름·다른
    전화·다른 주소로 오면 0건이 되고, 그러면 붙이기 버튼이 화면에 아예 없다. 판정은
    :func:`search_orders_for_attach` 가 하고 이 라우트는 **조각만 그린다**.

    읽기 전용 GET 이다 — 아무것도 바꾸지 않으므로 write manifest 등재도 감사 라벨도 없다
    (:func:`naver_ingest_triage_pane` 과 같은 규율). 붙이는 것은 기존
    ``POST .../attach`` 가 그대로 한다 — 새 mutation 을 파지 않는다.

    Query:
        ``q``: 검색어(이름·전화·주문번호). 짧으면 조회하지 않고 그렇게 말한다.

    Returns:
        결과 조각 HTML(레이아웃 없음). 없는 링크는 404.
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
    """취소·반품 **대상 계획 미리보기** — 모달이 체크를 바꿀 때마다 읽는다 (NVCLAIM-PARTIAL-01 T5).

    서버가 실제로 보낼 목록(``todo`` — 호출 순서·자동 동반·범위 규격·불가 사유)을 **같은
    함수**(:func:`fulfillment.plan_claim_scope`)로 계산해 JSON 으로 준다. 화면은 이 값을
    재진술만 한다 — 화면이 자기 술어로 세면 모달이 말하는 목록과 워커가 보내는 목록이
    갈리고, 그 갈림이 불가역 경로의 과대 진술이다(C1).

    읽기 전용 GET 이다 — 아무것도 바꾸지 않으므로 write manifest 등재도 감사 라벨도 없다
    (:func:`naver_ingest_order_search` 와 같은 규율). 네이버 HTTP 는 0회(web 에서 돈다).

    Query:
        ``action``: ``cancel`` 또는 ``return``(그 밖은 400).
        ``po``: 쉼표 구분 상품주문 id. **파라미터 부재 = 보낼 수 있는 전부**(기본 선택),
            ``po=`` 빈 문자열 = 아무것도 안 고름(``todo`` 가 비고 ``ok`` 거짓).

    Returns:
        ``{"success": True, "data": <plan_view>, "error": None}``. 워크벤치 게이트나
        일부선택 게이트가 꺼져 있으면 404(그 화면에는 이 경로가 없다), 없는 링크는 404.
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
