"""네이버 창에 보일 한 집의 상태 · 금액 · 예약금 도움말을 만든다."""

from __future__ import annotations

from typing import Any, Optional

from foms.areas.naver.service.claim_blocks import MONEY_BACK_CLAIM_KINDS
from foms.areas.naver_dock.schemas.option_copy import clean_text

#: 재결제로 대체된 옛 집 행에 붙는 설명 — 화면이 그대로 읽는다.
_SUPERSEDED_NOTE = "재결제로 대체된 이전 주문 — 옛 결제는 환불됐습니다"

#: 취소나 반품이 끝난 집에 붙는 설명. 재결제로 바뀐 집과는 담당자가 할 일이 달라 글을 따로 둔다.
_SETTLED_NOTE = "취소·반품이 확정된 결제입니다 — 환불 완료"


def household_settled(claims_by_no: dict[str, list[dict[str, str]]]) -> dict[str, bool]:
    """집마다 결제한 돈을 모두 돌려주기로 끝났는지 본다.

    재결제를 두 번 한 주문에서는 먼저 한 재결제도 취소되어 있을 수 있다. 관계만 보면 그 집이 살아 있는
    것으로 보여 이미 돌려준 돈까지 청구액에 더하게 되므로, 취소와 반품이 끝났는지도 함께 본다.
    아직 끝나지 않은 취소 요청은 거절될 수 있어 세지 않는다.

    Args:
        claims_by_no: ``{집 주문번호: [{"phase", "type"}, ...]}``. 그 집 상품주문마다의 취소 · 반품
            단계와 종류다(:func:`_row_source` 의 ``claim_phase`` · ``claim_kind``).

    Returns:
        ``{집 주문번호: 모두 환불이 끝났는가}``. 상품주문이 없는 집은 ``False`` 다.
    """

    settled: dict[str, bool] = {}
    for order_no, entries in claims_by_no.items():
        settled[order_no] = bool(entries) and all(
            clean_text(entry.get("phase")) == "done"
            and clean_text(entry.get("type")) in MONEY_BACK_CLAIM_KINDS
            for entry in entries
        )
    return settled


def _household_relations(links: list[Any]) -> dict[str, str]:
    """집(``external_order_no``)마다 관계를 하나로 정한다. ``NEW`` 가 아닌 값을 먼저 쓴다.

    집을 주문에 붙인 뒤에 들어온 상품주문은 관계가 기본값 ``NEW`` 라서, 한 집 안에서도 관계가 섞일 수 있다.

    Args:
        links: 이 주문의 :class:`models.ExternalOrderLink` 들(``id`` 가 작은 것부터).

    Returns:
        ``{집 주문번호: 관계}``. 관계는 대문자 ``NEW`` · ``ADDON`` · ``REPAY`` 다.
    """
    relations: dict[str, str] = {}
    for link in links:
        key = clean_text(link.external_order_no)
        value = clean_text(link.relation).upper() or "NEW"
        if relations.get(key) in (None, "NEW"):
            relations[key] = value
    return relations


def dock_household_facts(links: list[Any], order_nos: list[str],
                     settled_by_no: Optional[dict[str, bool]] = None) -> list[dict[str, Any]]:
    """집마다 관계와 지금도 살아 있는 결제인지, 화면에서 부를 이름을 정한다.

    재결제를 하면 원래 결제는 환불되지만, 추가 결제를 하면 원래 결제도 그대로 살아 있다. 둘을 갈라야
    담당자가 이미 취소된 집의 옵션을 이번 규격으로 읽지 않는다.
    집이 하나뿐이거나 관계가 모두 ``NEW`` 면 이름을 붙이지 않는다.

    Args:
        links: 이 주문의 :class:`models.ExternalOrderLink` 들(``id`` 가 작은 것부터).
        order_nos: 들어온 차례대로 적은 집 주문번호(겹치는 것은 하나로).
        settled_by_no: 집마다 환불이 모두 끝났는지(:func:`household_settled`).

    Returns:
        ``[{"order_no", "relation", "superseded", "settled", "label", "note"}]``. 차례는 ``order_nos`` 와 같다.
    """
    relations = _household_relations(links)
    settled_map = settled_by_no or {}
    values = [relations.get(order_no, "NEW") for order_no in order_nos]
    multi = len(order_nos) > 1
    has_repay = "REPAY" in values
    has_addon = "ADDON" in values
    # 재결제가 여럿이면 살아 있는 것 가운데 마지막에 들어온 집만 `이번 주문` 이라고 부른다.
    live_repays = [no for no, rel in zip(order_nos, values)
                   if rel == "REPAY" and not settled_map.get(no)]
    current_repay = live_repays[-1] if live_repays else ""
    facts: list[dict[str, Any]] = []
    for order_no, relation in zip(order_nos, values):
        settled = bool(settled_map.get(order_no))
        # 환불이 끝난 집은 관계가 무엇이든 지난 결제다. 재결제가 있으면 원래 주문도 지난 결제다.
        superseded = settled or (has_repay and relation == "NEW")
        label = ""
        if multi:
            label = _household_label(relation, superseded=superseded, has_addon=has_addon,
                                     settled=settled,
                                     is_current_repay=order_no == current_repay)
        facts.append({"order_no": order_no, "relation": relation,
                      "superseded": superseded, "settled": settled, "label": label,
                      "note": _SETTLED_NOTE if settled
                              else (_SUPERSEDED_NOTE if superseded else "")})
    return facts


def _household_label(relation: str, *, superseded: bool, has_addon: bool,
                     settled: bool = False, is_current_repay: bool = True) -> str:
    """집 하나를 화면에서 부를 이름을 정한다.

    Args:
        relation: 그 집의 관계(``NEW`` · ``ADDON`` · ``REPAY``).
        superseded: 이미 지난 결제인가.
        has_addon: 이 주문에 추가 결제한 집이 있는가. 있을 때만 처음 주문을 `원 주문` 이라고 부른다.
        settled: 환불이 모두 끝났는가.
        is_current_repay: 살아 있는 재결제 가운데 마지막 집인가.

    Returns:
        화면에 보일 이름. 붙일 이름이 없으면 빈 문자열.
    """
    # 환불이 끝난 집을 `이번 주문` 이라고 부르면 돌려준 돈을 이번 청구액으로 읽게 된다.
    if settled:
        return "취소된 결제"
    if relation == "REPAY":
        return "이번 주문(재결제)" if is_current_repay else "재결제분"
    if relation == "ADDON":
        return "추가결제분"
    if superseded:
        return "이전 주문"
    return "원 주문" if has_addon else ""


def household_amounts(rows: list[dict[str, Any]]) -> dict[str, dict[str, int]]:
    """집(``external_order_no``)마다 결제액을 더하고, 금액을 읽지 못한 상품주문을 센다.

    읽지 못한 금액을 0 으로 치면 합계가 말없이 작아져 고객에게 잔금을 더 청구하게 된다. 그래서 더하지 않고
    몇 건인지 따로 알려 사람이 원본을 열어 보게 한다.

    Args:
        rows: :func:`build_dock_payload` 가 만든 상품 줄 목록.

    Returns:
        ``{집 주문번호: {"amount_total": int, "amount_unknown": int}}``.
    """
    totals: dict[str, dict[str, int]] = {}
    for row in rows:
        key = clean_text(row.get("external_order_no"))
        bucket = totals.setdefault(key, {"amount_total": 0, "amount_unknown": 0})
        amount = row.get("amount")
        if isinstance(amount, int):
            bucket["amount_total"] += amount
        else:
            bucket["amount_unknown"] += 1
    return totals


#: 예약금 안내의 네 가지 상태.
DEPOSIT_HINT_STATES = ("match", "differs", "over", "unknown")


def _deposit_target(households: list[dict[str, Any]]) -> tuple[int, int]:
    """살아 있는 집들의 결제액 합계와 금액을 읽지 못한 건수를 센다.

    Args:
        households: :func:`dock_household_facts` 결과에 :func:`household_amounts` 를 합친 목록.

    Returns:
        ``(합계, 읽지 못한 건수)``.
    """
    live = [fact for fact in households if not fact.get("superseded")]
    return (sum(int(fact.get("amount_total") or 0) for fact in live),
            sum(int(fact.get("amount_unknown") or 0) for fact in live))


def _deposit_relation_label(households: list[dict[str, Any]]) -> str:
    """네이버 결제 금액 카드의 머리말을 살아 있는 집들의 관계로 정한다.

    Args:
        households: :func:`dock_household_facts` 결과(``relation`` 과 ``superseded`` 만 읽는다).

    Returns:
        살아 있는 집이 모두 ``ADDON`` 이면 ``"추가 결제"``, 모두 ``REPAY`` 면 ``"재결제"``, 섞여 있으면
        ``"네이버 결제"``. 모두 ``NEW`` 인 보통 주문은 빈 문자열이고, 이때는 카드가 나오지 않는다.
    """
    kinds = {clean_text(fact.get("relation")).upper() or "NEW"
             for fact in households if not fact.get("superseded")}
    if not kinds & {"ADDON", "REPAY"}:
        return ""
    if kinds == {"ADDON"}:
        return "추가 결제"
    if kinds == {"REPAY"}:
        return "재결제"
    return "네이버 결제"


def deposit_hint(households: list[dict[str, Any]]) -> dict[str, Any]:
    """네이버 결제 금액 카드에 보일 머리말과 금액을 만든다.

    Args:
        households: ``amount_total`` · ``amount_unknown`` · ``relation`` · ``superseded`` 가 든 집 목록.

    Returns:
        ``{"unknown_count", "live_total", "relation_label", "live_total_display"}``.
        ``live_total`` 은 살아 있는 집들의 결제액 합계(원)이고, ``live_total_display`` 는 화면에 보일 글
        (``"1,000,000원"``)이다. 금액을 읽지 못한 것이 하나라도 있으면 틀린 합계를 보이지 않도록 비운다.
        ``relation_label`` 은 :func:`_deposit_relation_label` 이 정한 머리말이다.
    """
    live_total, unknown = _deposit_target(households)
    return {
        "unknown_count": unknown,
        "live_total": live_total,
        "relation_label": _deposit_relation_label(households),
        "live_total_display": "" if unknown else f"{live_total:,}원",
    }


def _main_qualifier(row: dict[str, Any], fact: dict[str, Any]) -> str:
    """이름이 같은 본품을 구별할 짧은 꼬리표를 만든다.

    집 이름이 있으면 먼저 적고, 그 뒤에 집 주문번호의 끝 네 자리를 붙인다. 집 주문번호가 없으면
    상품주문번호의 끝 네 자리를 쓴다.

    Args:
        row: 본품 줄.
        fact: 그 본품이 속한 집(:func:`dock_household_facts` 의 한 항목). 없으면 빈 dict.

    Returns:
        ``"이전 주문 …1234"`` 같은 글. 붙일 것이 없으면 빈 문자열.
    """
    tail = clean_text(row.get("external_order_no")) or clean_text(row.get("external_id"))
    parts = [part for part in (clean_text(fact.get("label")),
                               f"…{tail[-4:]}" if tail else "") if part]
    return " ".join(parts)


def main_entries(mains: list[dict[str, Any]],
                  facts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """추가 상품이 딸릴 본품을 고르는 목록을 만든다. 이름이 같은 본품에는 꼬리표를 붙인다.

    집이 둘인 주문에서는 본품 이름이 똑같을 수 있다. 이름은 복사와 검색에 쓰이므로 그대로 두고
    꼬리표를 따로 준다. 화면은 좁은 칸에서 잘리지 않도록 꼬리표를 이름 앞에 보인다.

    Args:
        mains: 본품 줄 목록.
        facts: :func:`dock_household_facts` 결과.

    Returns:
        ``[{"external_id", "label", "order_no", "relation", "superseded", "qualifier"}]``.
    """
    by_no = {fact["order_no"]: fact for fact in facts}
    labels = [row["product_name"] or row["external_id"] for row in mains]
    entries: list[dict[str, Any]] = []
    for row, label in zip(mains, labels):
        fact = by_no.get(row.get("external_order_no", "")) or {}
        entries.append({
            "external_id": row["external_id"],
            "label": label,
            "order_no": row.get("external_order_no", ""),
            "relation": fact.get("relation", "NEW"),
            "superseded": bool(fact.get("superseded")),
            "qualifier": _main_qualifier(row, fact) if labels.count(label) > 1 else "",
        })
    return entries
