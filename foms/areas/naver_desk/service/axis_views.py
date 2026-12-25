"""발주 확인 · 발송 · 반품 상태를 화면 글로 만든다."""

from __future__ import annotations

from typing import Any

from foms.areas.naver.service.axes import extract_delivery, extract_place_status, extract_return_axis, place_status_view
from foms.areas.naver.service.run_view import dispatch_time_text
from models import ExternalOrderLink


def place_view(link: ExternalOrderLink) -> dict[str, Any]:
    """연결 줄의 발주 상태를 화면에 줄 값으로 만든다. 옮겨 적은 칸을 먼저 보고, 비었으면 원본을 읽는다.

    칸만 보면 아직 옮겨 적지 않은 줄이 빈칸이 된다. 원본만 보면 우리가 발주확인을 보낸 뒤에도
    "발주확인 전"으로 남아 단추가 사라지지 않는다.
    """

    column = (link.place_order_status or "").strip()
    if column:
        view = place_status_view(column)
    else:
        view = extract_place_status(link.raw_snapshot or {})
    shipping_due = extract_place_status(link.raw_snapshot or {})["shipping_due"]
    return {**view, "shipping_due": shipping_due}


def dispatch_result_view(link: ExternalOrderLink) -> dict[str, Any]:
    """발송 결과 한 줄에 우리 기록과 네이버 기록을 나란히 담는다.

    발송처리는 되돌릴 수 없다. 우리 표식(``triage_state['fulfillment']['dispatched_at']``)만 보면
    우리는 보냈는데 네이버에는 기록이 없는 집을 알아챌 수 없다. 그래서 네이버 원본의
    ``delivery.sendDate`` 와 ``delivery.deliveryStatus`` 도 함께 읽는다.

    ``extract_delivery`` 는 시각을 받은 글자 그대로 주므로 여기서 사람이 읽는 글자로 바꾼다. 못 읽는
    값은 받은 그대로 둔다. 지우면 화면이 발송 기록이 없다고 잘못 말한다.

    Args:
        link: 옆 창에 띄운 연결 줄.

    Returns:
        ``ours_at``(우리 기록, KST) · ``naver_at``(네이버 ``sendDate``, KST) ·
        ``naver_status`` · ``naver_status_label`` · ``method`` · ``wrong_tracking`` ·
        ``known``(어느 한쪽이라도 기록이 있는가) ·
        ``mismatch``(우리 기록만 있고 네이버에는 없는가. 보낸 것이 네이버에 닿지 않았을 수 있다).
        ``known`` 이 False 면 화면은 이 줄을 그리지 않는다.
    """

    delivery = extract_delivery(link.raw_snapshot or {})
    naver_at = dispatch_time_text(delivery.get("send_date"))
    ours_at = dispatch_time_text(
        ((link.triage_state or {}).get("fulfillment") or {}).get("dispatched_at"))
    return {
        "ours_at": ours_at,
        "naver_at": naver_at,
        "naver_status": delivery.get("status") or "",
        "naver_status_label": delivery.get("status_label") or "",
        "method": delivery.get("method") or "",
        "wrong_tracking": bool(delivery.get("wrong_tracking")),
        # 시각이 없어도 네이버가 준 배송 상태가 있으면 화면에 보인다.
        "known": bool(ours_at or naver_at or (delivery.get("status") or "")),
        # 우리는 보냈는데 네이버에 기록이 없을 때만 어긋난 것으로 본다. 반대쪽은 판매자센터에서 바로 보낸 것이라 흔하고,
        # 거기까지 경고하면 진짜 어긋난 줄이 묻힌다.
        "mismatch": bool(ours_at) and not bool(naver_at),
    }


def return_axis_view(link: ExternalOrderLink) -> dict[str, Any]:
    """반품이 어디까지 갔는지(회수 · 환불 · 반품 완료)를 화면에 줄 값으로 만든다.

    시각은 사람이 읽는 글자로 바꾸고, 못 읽는 값은 받은 그대로 둔다. 지우면 화면이 기록이 없다고 잘못 말한다.
    ``known`` 이 False 면 화면은 이 줄을 그리지 않는다.
    """

    axis = dict(extract_return_axis(link.raw_snapshot or {}))
    axis["collect_completed_at"] = dispatch_time_text(axis["collect_completed_at"])
    axis["refund_expected_at"] = dispatch_time_text(axis["refund_expected_at"])
    axis["return_completed_at"] = dispatch_time_text(axis["return_completed_at"])
    return axis
