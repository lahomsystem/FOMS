"""같은 고객의 열린 주문을 답한다."""

from __future__ import annotations

from foms.areas.order_lookup.service.open_orders import find_open_orders_with_more
from foms.core.db import get_db
from foms.services.error_logging import log_handled_exception


def open_orders_for_customer_response(args, *, url_for):
    """같은 고객의 진행 중 주문 세 건까지 + 그 밖의 건수.

    ``args`` 는 요청의 주소 뒤 값, ``url_for`` 는 화면 주소를 만드는 함수다.

    Query params:
        phone: 고객 전화(하이픈 · 번호 둘 허용).
        name: 고객 이름(받기만 하고 찾는 데 쓰지 않는다 — 이름만 같은 것은 치지 않는다. 화면은 보내지 않는다).
        address: 고객 주소(도로명 + 건물번호 + 동 · 호가 있어야 주소로 찾는다).
        exclude_order_id: 빼는 주문 번호(쓰고 있는 초안 줄 · 복사본 자기 자신).

    Returns:
        (답 dict, 상태 번호). 답은 ``{success, data: {orders: [...], more}, error}``. ``orders`` 한 줄은 찾기 함수의 칸에서 고객 이름을 뺀 것
        + ``url``(PC 주문 화면) · ``mobile_url``(휴대폰 주문 상세). ``more`` 는 세 건 밖에 더 걸린 건수다.
    """
    try:
        orders, more = find_open_orders_with_more(
            get_db(),
            phone=(args.get("phone") or "").strip(),
            name=(args.get("name") or "").strip(),
            address=(args.get("address") or "").strip(),
            exclude_order_id=args.get("exclude_order_id", type=int),
        )
    except Exception:  # noqa: BLE001 — 어떤 실패든 같은 500 답을 주고 기록을 남긴다
        log_handled_exception("open-for-customer")
        return {"success": False, "data": None, "error": "진행 중 주문을 확인하지 못했습니다."}, 500
    for row in orders:
        row.pop("customer_name", None)  # 화면이 그리지 않는다 — 남의 이름을 응답에 싣지 않는다
        row["url"] = url_for("order_edit.edit_order", order_id=row["order_id"], open="erp-order")
        row["mobile_url"] = url_for("erp_dashboard.erp_order_mobile_detail", order_id=row["order_id"])
    return {"success": True, "data": {"orders": orders, "more": more}, "error": None}, 200
