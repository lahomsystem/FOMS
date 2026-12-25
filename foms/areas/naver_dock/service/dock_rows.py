"""네이버 창의 상품 한 줄과 추가 결제를 만든다."""

from __future__ import annotations

import logging

from typing import Any, Optional

from foms.areas.naver.service.attribution import attribute_addons, axis_values
from foms.areas.naver.service.claim_phase import claim_kind, extract_claim, is_money_back_claim
from foms.areas.naver.service.detail import NaverMappingError, extract_shipping_memo, unwrap_detail
from foms.areas.naver.service.order_fields import build_payment_info
from foms.areas.naver_dock.schemas.option_copy import _LENGTH_ADDON_HINTS, _text, parse_length_mm, size_option_mm

logger = logging.getLogger("foms.services.integrations.naver_commerce.dock")


def _row_axes(row: dict[str, Any]) -> dict[str, str]:
    """행의 사양 축 값 — 판정은 :func:`attribution.axis_values` 가 한다(옵션 원문 우선)."""
    return axis_values(row.get("product_name") or "", row.get("option_text") or "")


def _width_unit_mm(row: dict[str, Any], *, is_main: bool) -> Optional[int]:
    """이 행이 총폭에 내놓는 **1개당 길이**(mm). 낼 것이 없으면 None (W1).

    본품은 상품명·옵션 어디에 적혀 있든 길이를 읽는다. 추가옵션은 **길이추가(1cm) 계열만**
    폭을 늘린다 — 수납구성(TYPE A)·거울도어 같은 구성 옵션에 든 숫자를 더하면 총폭이 틀린다.

    Args:
        row: 도크 행(``product_name``·``option_text`` 만 읽는다).
        is_main: 이 행이 본품인가.

    Returns:
        mm 정수. 길이추가가 아니거나 길이를 못 읽으면 None.
    """
    blob = f"{_text(row.get('product_name'))} {_text(row.get('option_text'))}"
    if not is_main and not any(hint in blob for hint in _LENGTH_ADDON_HINTS):
        return None
    if is_main:
        size_mm = size_option_mm(row.get("option_text") or "")
        if size_mm:
            return size_mm
    return parse_length_mm(blob)


def _row_width_facts(row: dict[str, Any], *, is_main: bool) -> dict[str, Any]:
    """행 하나가 총폭 계산에 내놓는 조각 — **화면이 이 값으로 합계를 다시 만든다** (W1).

    왜 조각으로 싣나: 서버가 페이지 로드 시점에 계산해 보낸 ``width_hints`` 는 사람이 귀속
    드롭다운을 옮긴 순간 낡는다(금액 합계와 같은 결함이었다 — D2 에서 화면 계산으로 옮겼다).
    길이 **해석**(``parse_length_mm``·축 판정)은 여기 서버에 그대로 두고, 화면은 이 조각들로
    합·문자열 조립만 다시 한다. 파서가 두 벌이 되지 않는다.

    Args:
        row: 도크 행.
        is_main: 이 행이 본품인가(``role != "addon"``).

    Returns:
        ``{"width_unit_mm", "width_label", "width_axes"}``.
    """
    name = _text(row.get("product_name"))
    return {
        "width_unit_mm": _width_unit_mm(row, is_main=is_main),
        "width_label": name[:24] or ("본품" if is_main else "길이추가"),
        "width_axes": _row_axes(row),
    }


def build_width_hint(main: dict[str, Any], addons: list[dict[str, Any]]) -> Optional[dict[str, Any]]:
    """본품 + 길이추가 옵션으로 **총폭 후보**를 계산한다 (T14-I).

    CS 는 지금 이 계산을 손으로 한다: 30cm 모듈 12개 + 1cm 추가 12개 = 3,600 + 120 = 3,720.
    2026-09-08 담당자 요구로 이 총폭은 화면의 확인창을 거쳐 W 칸에 **들어간다** — 계산 정본은
    여전히 여기다. 서버는 ``spec_width`` target 을 내보내지 않는다(총폭 칩은 화면이 만든다).

    화면(``erp-naver-dock.js`` ``computeWidthHint``)이 **같은 등식을 지금 화면의 그룹으로**
    다시 센다. 이 함수는 그 계산의 정본이자 로드 시점 폴백(payload ``width_hints``)이고,
    조각은 :func:`_row_width_facts` 하나에서 나온다 — 두 경로가 갈리지 않게 하는 자리다.

    Args:
        main: 본품 행.
        addons: 그 본품에 귀속된 추가옵션 행 목록.

    Returns:
        ``{"total_mm", "formula", "parts", "mismatch"}``. 길이를 못 읽으면 None.
    """
    main_facts = _row_width_facts(main, is_main=True)
    module_mm = main_facts["width_unit_mm"]
    if not module_mm:
        return None
    main_qty = main["quantity"] or 1
    parts = [{"label": main_facts["width_label"], "unit_mm": module_mm, "quantity": main_qty}]
    total = module_mm * main_qty
    mismatch: list[str] = []
    main_axes = main_facts["width_axes"]
    for addon in addons:
        facts = _row_width_facts(addon, is_main=False)
        unit_mm = facts["width_unit_mm"]
        if not unit_mm:
            continue
        quantity = addon["quantity"] or 1
        parts.append({"label": facts["width_label"],
                      "unit_mm": unit_mm, "quantity": quantity})
        total += unit_mm * quantity
        for axis, main_value in main_axes.items():
            addon_value = facts["width_axes"].get(axis)
            if addon_value and addon_value != main_value:
                mismatch.append(f"{axis}: 본품 {main_value} · 추가 {addon_value}")
    formula = " + ".join(f"{part['unit_mm']:,}mm × {part['quantity']}" for part in parts)
    return {"total_mm": total, "formula": formula, "parts": parts,
            "mismatch": list(dict.fromkeys(mismatch))}


def _row_source(link: Any) -> dict[str, Any]:
    """링크의 원본에서 도크 표시에 필요한 필드만 뽑는다(실패 시 빈 값)."""

    empty = {"product_name": "", "option_text": "", "quantity": None,
             "amount": None, "product_class": "", "seller_product_code": "",
             "recipient_name": "", "orderer_name": "", "shipping_memo": "",
             "claim_label": "", "claim_money_back": False,
             "claim_phase": "", "claim_kind": "",
             "recipient_tel2": "", "paid_at": "", "pay_means": "",
             "discount": 0,
             # 못 읽은 원본은 "쿠폰 0장"이 아니라 **모름**이다(coupon_known False).
             "coupon_count": 0, "coupon_discount": 0, "coupon_seller_burden": 0,
             "coupon_known": False, "coupons": []}
    snapshot = link.raw_snapshot
    if not isinstance(snapshot, dict) or not snapshot:
        return empty
    try:
        order, product_order, shipping = unwrap_detail(snapshot)
        shipping_memo = extract_shipping_memo(snapshot)
        claim = extract_claim(snapshot)
        payment = build_payment_info(snapshot)
    except (NaverMappingError, ValueError, TypeError, AttributeError, KeyError) as exc:
        # 원본 파손은 행 하나의 문제 — 도크 전체를 죽이지 않는다(원문 없이 행만 남긴다).
        logger.warning("[NAVER] 도크 행 원본 파싱 실패(link %s): %s", link.id, exc)
        return empty
    product_order = product_order or {}
    quantity = product_order.get("quantity")
    amount = product_order.get("totalPaymentAmount")
    return {
        "product_name": _text(product_order.get("productName")),
        "option_text": _text(product_order.get("productOption")),
        "quantity": int(quantity) if isinstance(quantity, int) else None,
        "amount": int(amount) if isinstance(amount, int) else None,
        "product_class": _text(product_order.get("productClass")),
        "seller_product_code": _text(product_order.get("sellerProductCode")),
        # 주문 머리말용 — 수취인이 주문 대표 이름이고, 주문자는 다를 때만 보조로 띄운다
        # (실측 42건 중 9건이 대리주문). 배송메모는 상품주문마다 따로 달린다.
        "recipient_name": _text((shipping or {}).get("name")),
        "orderer_name": _text((order or {}).get("ordererName")),
        "shipping_memo": shipping_memo,
        # 주문을 만든 뒤 취소되는 건도 있다 — 규격을 채우기 전에 눈에 걸려야 한다.
        "claim_label": claim["label"],
        # 그 클레임 때문에 **돈이 되돌아가는가**. 라벨 존재만 보면 `반품 거부`(환불이 영영
        # 없는 건)가 진행 중 클레임으로 세어진다(R-8).
        "claim_money_back": is_money_back_claim(claim),
        # 집계(:func:`_household_claim`)의 입력. 라벨은 사람이 읽는 낱말이라 셀 수 없다 —
        # 세는 축은 단계와 종류다. 원본이 깨진 행은 위 ``empty`` 로 빈 값이 오고, 빈 단계는
        # 아무것도 세지 않는다(= 살아 있는 쪽) — 모르는 것을 완료로 우기지 않는다.
        "claim_phase": claim["phase"],
        "claim_kind": claim_kind(claim),
        # 연락·정산 확인용(T14-F). 폼에 자동 기입하지 않는다 — 복사 버튼까지다.
        "recipient_tel2": _text((shipping or {}).get("tel2")),
        "paid_at": payment["paid_at"][:16],
        "pay_means": payment["means"],
        "discount": payment["product_discount_amount"] + sum(
            coupon["discount_amount"] for coupon in payment["coupons"]),
        # 쿠폰(2026-08-25) — 위 `discount` 는 상품할인과 쿠폰을 **합친** 값이라 그것만으로는
        # "쿠폰을 썼나"를 알 수 없다. 장수·할인액·판매자 부담분을 따로 낸다.
        "coupon_count": len(payment["coupons"]),
        "coupon_discount": sum(coupon["discount_amount"] for coupon in payment["coupons"]),
        "coupon_seller_burden": sum(
            coupon["seller_burden_amount"] for coupon in payment["coupons"]
            if coupon.get("seller_burden_amount") is not None),
        # 쿠폰 낱장(2026-11-24) — 주문 화면 예약금 옆 쿠폰 내역이 쓴다(coupon_view).
        "coupon_known": True,
        "coupons": payment["coupons"],
    }


def _apply_attribution(rows: list[dict[str, Any]]) -> None:
    """각 추가옵션 행에 ``guess_main``/``guess_reason`` 을 채운다(제자리 수정).

    판정은 :func:`attribution.attribute_addons` — 수집 순서가 본품/옵션을 섞어 주는 집은
    순서로, 본품이 앞에 몰려 온 집은 사양 축 일치로 본다. 사람이 고른 ``assigned_main`` 은
    언제나 이 추정을 이긴다(호출측에서 우선).

    Args:
        rows: 수집 순서(link.id 오름차순)로 정렬된 도크 행 목록.
    """
    signals = [{"is_main": row["role"] != "addon",
                "product_name": row["product_name"],
                "option_text": row["option_text"]} for row in rows]
    owners = attribute_addons(signals)
    for index, row in enumerate(rows):
        if row["role"] != "addon":
            row["guess_main"], row["guess_reason"] = (None, "")
            continue
        owner, reason = owners[index]
        row["guess_main"] = rows[owner]["external_id"] if owner is not None else None
        row["guess_reason"] = reason


def _extra_payment_bucket(entry: dict[str, Any]) -> str:
    """기록 항목 하나가 어느 관계 칸에 들어가는지 고른다 (R1).

    ``relation`` 은 붙이기 때 찍힌다(``promotion.py`` ``_extra_payment_entry``). 값이
    ``REPAY`` 일 때만 재결제 칸이고, **나머지는 전부 추가결제 칸**이다 — 백필 이전에
    기록돼 ``relation`` 이 아예 없는 옛 항목도 여기로 온다. 근거: 지금까지 도크가 관계와
    무관하게 "추가결제"라고 말해 왔으므로(2026-08-24 이전 라벨 하드코딩), 옛 항목을
    추가결제로 두면 사람이 보던 표기가 한 글자도 바뀌지 않는다. 재결제로 추정해 옮기면
    근거 없이 "출고가에 더하지 마세요"를 띄우게 된다.

    Args:
        entry: ``pricing.extra_payments`` 항목 하나.

    Returns:
        ``"repay"`` 또는 ``"addon"``.
    """
    relation = entry.get("relation")
    if isinstance(relation, str) and relation.strip().upper() == "REPAY":
        return "repay"
    return "addon"


def _extra_payment_summary(order: Any) -> dict[str, Any]:
    """주문에 기록된 추가결제(차액·재결제) 건수와 합계 — 관계별로도 가른다.

    출고가·잔금을 바꾸지 않고 기록만 하기로 했으므로(2026-08-19 사용자 확정), 사람이
    "얼마가 더 들어왔는지"를 볼 자리가 필요하다.

    관계를 가르는 이유(R1 · 2026-08-24 스펙 §4.4): ``ADDON`` 에서 이 금액은 원 주문에
    **더** 낸 차액이지만, ``REPAY`` 에서는 원 결제가 환불된 뒤 **다시** 낸 같은 물건값이다.
    한 숫자로 합쳐 "추가결제"라 부르면 담당자가 예약금·입금에 더해 주문 하나 값만큼
    총액을 부풀린다.

    Args:
        order: :class:`models.Order`.

    Returns:
        ``{"count", "total", "addon": {"count","total"}, "repay": {"count","total"}}``.
        ``count``/``total`` 은 **관계 무시 합계**로 그대로 둔다(하위호환 — 도크 payload
        의 ``extra_payment_count``/``extra_payment_total`` 이 이 값을 그대로 싣는다).
    """
    data = getattr(order, "structured_data", None)
    pricing = data.get("pricing") if isinstance(data, dict) else None
    rows = pricing.get("extra_payments") if isinstance(pricing, dict) else None
    by_relation = {"addon": {"count": 0, "total": 0}, "repay": {"count": 0, "total": 0}}
    if not isinstance(rows, list):
        return {"count": 0, "total": 0, **by_relation}
    total = 0
    count = 0
    for row in rows:
        if not isinstance(row, dict):
            continue
        bucket = by_relation[_extra_payment_bucket(row)]
        count += 1
        bucket["count"] += 1
        amount = row.get("amount")
        if isinstance(amount, int):
            total += amount
            bucket["total"] += amount
    return {"count": count, "total": total, **by_relation}
