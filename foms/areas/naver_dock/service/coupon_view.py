"""네이버 쿠폰 내역을 보이는 값으로 만든다."""

from __future__ import annotations

from typing import Any

#: 네이버 쿠폰 종류 부호 → 화면에 쓰는 이름. 모르는 부호는 그냥 "쿠폰" 이다.
COUPON_LABELS: dict[str, str] = {
    "NMP_PRD_DCNT": "상품 할인 쿠폰",
    "NMP_PRD_DUP_DCNT": "상품 중복 할인 쿠폰",
}
TONE_OURS = "ours"
TONE_NAVER = "naver"
TONE_UNKNOWN = "unknown"


def _won(amount: int) -> str:
    return f"{amount:,}원"


def _who(coupon: dict[str, Any]) -> str:
    """쿠폰 한 장을 누가 냈는지 한 줄."""
    ratio = coupon.get("naver_burden_ratio")
    if ratio is None:
        return "누가 냈는지 모름"
    if ratio >= 100:
        return "네이버가 전부 냄"
    burden = int(coupon.get("seller_burden_amount") or 0)
    if ratio <= 0:
        return "우리가 전부 냄"
    return f"네이버 {ratio}% · 우리 {_won(burden)}"


def _unread_view() -> dict[str, Any]:
    """네이버 자료를 읽지 못해 쿠폰을 썼는지 모를 때 보일 값."""
    return {
        "tone": TONE_UNKNOWN,
        "line": "쿠폰 썼는지 모름",
        "title": "쿠폰 내역",
        "rows": [],
        "note": "네이버에서 받은 자료를 읽지 못해 쿠폰을 썼는지 알 수 없습니다. "
                "네이버 판매자 화면에서 확인해 주세요.",
        "total": "",
        "ours": "",
    }


def _tone_and_tail(ours: int, *, ratio_unknown: bool) -> tuple[str, str]:
    """쿠폰 값을 누가 냈는지에 맞는 색 이름과 한 줄 끝에 붙일 글."""
    if ours > 0:
        return TONE_OURS, f"우리 몫 {_won(ours)}"
    if ratio_unknown:
        return TONE_UNKNOWN, "누가 냈는지 모름"
    return TONE_NAVER, "네이버가 냄"


def _coupon_row(coupon: dict[str, Any]) -> dict[str, str]:
    """쿠폰 내역의 한 줄."""
    return {
        "label": COUPON_LABELS.get(str(coupon.get("class_code") or ""), "쿠폰"),
        "amount": f"-{_won(int(coupon.get('discount_amount') or 0))}",
        "who": _who(coupon),
    }


def build_coupon_view(coupons: list[dict[str, Any]], *, known: bool) -> dict[str, Any] | None:
    """쿠폰 표시 값을 만든다.

    Args:
        coupons: ``build_payment_info`` 가 준 ``coupons`` 를 주문 전체로 모은 목록.
        known: 모든 상품주문의 원본을 읽었는가. 못 읽은 것이 있으면 안 썼다고 말할 수 없다.

    Returns:
        ``tone`` · ``line`` · ``title`` · ``rows`` · ``note`` · ``total`` · ``ours`` 가 든 dict.
        원본을 다 읽었는데 쿠폰이 없으면 ``None`` 이고, 화면에 아무것도 보이지 않는다.
    """
    # 네이버는 쿠폰 한 장을 같은 주문의 다른 상품주문마다 0원으로 되풀이해 보낸다. 0원짜리는 세지 않는다.
    coupons = [row for row in coupons if int(row.get("discount_amount") or 0) > 0]
    if not coupons:
        return None if known else _unread_view()
    total = sum(int(row.get("discount_amount") or 0) for row in coupons)
    ours = sum(int(row.get("seller_burden_amount") or 0) for row in coupons)
    ratio_unknown = any(row.get("naver_burden_ratio") is None for row in coupons)
    count = len(coupons)
    head = f"쿠폰 {_won(total)}" if count == 1 else f"쿠폰 {count}장 {_won(total)}"
    tone, tail = _tone_and_tail(ours, ratio_unknown=ratio_unknown)
    return {
        "tone": tone,
        "line": f"{head} · {tail}",
        "title": f"쿠폰 내역 {count}장",
        "rows": [_coupon_row(row) for row in coupons],
        "note": "" if known else "읽지 못한 네이버 자료가 있어 쿠폰이 더 있을 수 있습니다.",
        "total": f"-{_won(total)}",
        # 누가 냈는지 모르는 쿠폰이 섞이면 우리 몫은 적어도 이만큼이다.
        "ours": _won(ours) + (" 이상(모르는 쿠폰 있음)" if ratio_unknown else ""),
    }
