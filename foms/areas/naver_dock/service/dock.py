"""주문 고치기 화면의 네이버 창에 보일 값을 모은다."""

from __future__ import annotations

from typing import Any, Optional

from foms.areas.naver.service.claim_aggregate import aggregate_claim
from foms.areas.naver_dock.queries.dock_links import links_of_order
from foms.areas.naver_dock.schemas.option_copy import ASSIGN_COMMON, clean_text
from foms.areas.naver_dock.service.coupon_view import build_coupon_view
from foms.areas.naver_dock.service.dock_head import claim_entry, claims_by_house, paid_part, people_part
from foms.areas.naver_dock.service.dock_household import (
    deposit_hint,
    household_amounts,
    dock_household_facts,
    household_settled,
    main_entries,
)
from foms.areas.naver_dock.service.dock_lines import build_lines, width_hints
from foms.areas.naver_dock.service.dock_rows import extra_payment_summary, row_source
from foms.services.feature_flags import is_naver_workbench_enabled

#: 작업대로 가는 링크를 받는 역할. 네이버 창은 직원(STAFF)도 보지만, 작업대에는 발송 · 취소처럼 되돌릴 수
#: 없는 단추가 있다. 그래서 화면에서 숨기는 것이 아니라 주소를 아예 보내지 않는다.
WORKBENCH_LINK_ROLES = ("ADMIN", "MANAGER")

#: 네이버 작업대 주소.
_WORKBENCH_URL = "/admin/naver-ingest/triage"


def _workbench_link_url(viewer: Any, rows: list[dict[str, Any]]) -> Optional[str]:
    """작업대의 처리 탭을 여는 주소.

    확인을 마쳐 작업대 목록에서 빠진 주문도 발송 처리는 남아 있을 수 있어, 여기서 바로 갈 길을 둔다.
    네이버 주문이 둘 이상 붙었으면 처리할 일이 남은 쪽인 가장 나중에 수집한 것을 연다.

    Args:
        viewer: 화면을 연 사람. 로그인하지 않았으면 ``None``.
        rows: 상품 줄. 수집한 차례다.

    Returns:
        주소. 역할이 맞지 않거나 작업대 기능이 꺼져 있으면 ``None``.
    """
    if not rows or viewer is None:
        return None
    role = str(getattr(viewer, "role", "") or "").strip().upper()
    if role not in WORKBENCH_LINK_ROLES:
        return None

    if not is_naver_workbench_enabled(getattr(viewer, "id", None)):
        return None

    return f"{_WORKBENCH_URL}?tab=work&link_id={rows[-1]['link_id']}"


def _workbench_order_no(links: list[Any], rows: list[dict[str, Any]]) -> Optional[str]:
    """작업대 링크가 여는 네이버 주문번호. 줄이 없거나 번호가 비었으면 ``None``.

    링크와 다른 주문을 말하지 않도록 ``_workbench_link_url`` 과 같은 마지막 줄을 본다.
    """
    if not rows:
        return None
    target = rows[-1]["link_id"]
    for link in links:
        if link.id == target:
            return clean_text(link.external_order_no) or None
    return None


def _household_claim(claims: list[dict[str, str]], *, fallback_label: str,
                     fallback_money_back: bool) -> dict[str, Any]:
    """머리말에 쓸 취소 · 반품 낱말. 일부만 취소 · 반품됐으면 '일부' 라고 말한다.

    첫 상품의 낱말을 그대로 쓰면 넷 가운데 셋만 반품된 주문이 '반품 완료' 로 보여, 남은 하나를 놓친다.
    일부가 아니면 상품에 붙은 낱말이 더 자세하니(수거 중 · 환불 대기) 그것을 쓴다. 다시 결제해 새 주문이
    붙었어도 옛 주문의 상품까지 모두 센다.

    Args:
        claims: 상품주문마다의 ``{"phase", "type"}``.
        fallback_label: 일부가 아닐 때 쓸 낱말.
        fallback_money_back: 그 낱말이 돈을 돌려주는 일인가.

    Returns:
        ``claim_code`` · ``claim_label`` · ``claim_money_back``. 화면은 낱말이 아니라 ``claim_code`` 로 가른다.
    """
    aggregate = aggregate_claim(claims)
    partial = aggregate["claim_code"] == "partial"
    return {
        "claim_code": aggregate["claim_code"],
        "claim_label": aggregate["claim_label"] if partial else fallback_label,
        # '일부' 는 돈을 돌려주는 것만 세어 나온 값이라 돌려줄 돈이 반드시 있다.
        "claim_money_back": True if partial else fallback_money_back,
    }


def _claim_part(sources: list[dict[str, Any]]) -> dict[str, Any]:
    """머리말의 취소 · 반품 칸."""
    # 낱말과 돈을 돌려주는지는 같은 상품에서 함께 가져온다.
    labelled = next((source for source in sources if source["claim_label"]), None)
    claim = _household_claim(
        [claim_entry(source) for source in sources],
        fallback_label=labelled["claim_label"] if labelled else "",
        fallback_money_back=labelled["claim_money_back"] if labelled else False)
    return {
        "claim_label": claim["claim_label"],
        "claim_code": claim["claim_code"],
        "claim_money_back": claim["claim_money_back"],
    }


def _payment_part(order: Any, rows: list[dict[str, Any]], sources: list[dict[str, Any]]) -> dict[str, Any]:
    """추가로 받은 돈과 쿠폰 칸. 추가로 받은 돈은 보여 주기만 하고 출고가와 잔금은 사람이 고친다."""
    extra = extra_payment_summary(order)
    coupons = [coupon for source in sources for coupon in source["coupons"]]
    return {
        # 아래 둘은 추가 결제와 다시 결제를 가리지 않은 합계다.
        "extra_payment_count": extra["count"],
        "extra_payment_total": extra["total"],
        "extra_payment_by_relation": {"addon": extra["addon"], "repay": extra["repay"]},
        "coupon_count": sum(int(row["coupon_count"] or 0) for row in rows),
        "coupon_discount": sum(int(row["coupon_discount"] or 0) for row in rows),
        "coupon_seller_burden": sum(int(row["coupon_seller_burden"] or 0) for row in rows),
        "coupon_view": build_coupon_view(coupons, known=all(source["coupon_known"] for source in sources)),
    }


def _households(links: list[Any], order_nos: list[str], rows: list[dict[str, Any]],
                claims: dict[str, list[dict[str, str]]]) -> list[dict[str, Any]]:
    """네이버 주문마다의 관계 · 이름표 · 결제액을 만들고, 끝난 주문의 줄에는 끝났다고 적는다."""
    households = dock_household_facts(links, order_nos, household_settled(claims))
    superseded_nos = {fact["order_no"] for fact in households if fact["superseded"]}
    # 추가 상품은 다른 네이버 주문의 본품에 붙을 수 있다. 화면이 줄만 보고도 알 수 있게 줄마다 적는다.
    for row in rows:
        row["superseded"] = row["external_order_no"] in superseded_nos
    amounts = household_amounts(rows)
    for fact in households:
        fact.update(amounts.get(fact["order_no"],
                                {"amount_total": 0, "amount_unknown": 0}))
    return households


def build_dock_payload(db: Any, order: Any, *,
                       viewer: Any = None) -> Optional[dict[str, Any]]:
    """주문에 붙은 네이버 연결 줄로 네이버 창에 보일 값을 만든다.

    Args:
        db: DB 세션.
        order: 보고 있는 주문.
        viewer: 화면을 연 사람. 작업대 링크를 보낼지 정하는 데만 쓴다.

    Returns:
        창에 보일 값. 네이버 연결 줄이 없으면 ``None`` 이고 창이 생기지 않는다.
    """
    links = links_of_order(db, order.id)
    if not links:
        return None

    sources = [row_source(link) for link in links]
    house_nos = [clean_text(link.external_order_no) for link in links]
    rows, mains = build_lines(links, sources)
    order_nos = list(dict.fromkeys(number for number in house_nos if number))
    households = _households(links, order_nos, rows, claims_by_house(house_nos, sources))
    return {
        **_payment_part(order, rows, sources),
        # 첫 네이버 주문번호. 둘 이상 붙은 주문은 화면이 order_nos 를 쓴다.
        "order_no": order_nos[0] if order_nos else "",
        "order_nos": order_nos,
        "households": households,
        "deposit_hint": deposit_hint(households),
        "workbench_order_no": _workbench_order_no(links, rows),
        "workbench_url": _workbench_link_url(viewer, rows),
        "rows": rows,
        "mains": main_entries(mains, households),
        "assign_common": ASSIGN_COMMON,
        **people_part(sources),
        **_claim_part(sources),
        # 화면을 열 때의 총폭이다. 사람이 추가 상품을 다른 본품으로 옮기면 화면이 다시 잰다.
        "width_hints": width_hints(rows, mains),
        **paid_part(sources),
    }
