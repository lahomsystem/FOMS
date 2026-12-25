"""발주 확인 · 발송 · 반품 상태를 화면 글로 만든다."""

from __future__ import annotations

from typing import Any

from foms.areas.naver.service.axes import extract_delivery, extract_place_status, extract_return_axis, place_status_view
from foms.areas.naver.service.run_view import _dispatch_time_text
from models import ExternalOrderLink


def _place_view(link: ExternalOrderLink) -> dict[str, Any]:
    """링크의 발주 상태 표시값 — 컬럼 우선, 없으면 원본 스냅샷.

    컬럼만 보면 백필 전 데이터가 빈칸이 되고, 스냅샷만 보면 우리가 발주확인을 보낸 뒤에도
    "발주확인 전"으로 남는다(버튼이 사라지지 않는다). 둘을 이 순서로 합친다.
    """

    column = (link.place_order_status or "").strip()
    if column:
        view = place_status_view(column)
    else:
        view = extract_place_status(link.raw_snapshot or {})
    shipping_due = extract_place_status(link.raw_snapshot or {})["shipping_due"]
    return {**view, "shipping_due": shipping_due}


def _dispatch_view(link: ExternalOrderLink) -> dict[str, Any]:
    """발송 결과 한 줄 — **우리 기록과 네이버가 말하는 것을 나란히** 놓는다 (F-2).

    발송처리는 우리가 눌러서 나가는 되돌릴 수 없는 호출인데, 지금까지 화면은 우리 쪽
    표식(``triage_state['fulfillment']['dispatched_at']``)만 읽었다. 네이버는 그 결과를
    원본 스냅샷의 ``delivery.sendDate``·``delivery.deliveryStatus`` 로 돌려주는데
    아무도 안 읽어서 **"우리는 보냈다는데 네이버에는 안 찍힌"** 어긋남이 화면에 없었다
    (``docs/guides/NAVER_FIELD_INVENTORY.md`` §2.4).

    시각 문자열을 사람이 읽는 형식으로 바꾸는 것은 화면 몫이라 여기서 한다
    (``extract_delivery`` 는 원문 그대로 준다). **읽을 수 없는 값은 원문을 그대로**
    남긴다 — 못 읽었다고 지우면 화면이 "발송 기록이 없다"고 거짓말을 한다.

    Args:
        link: pane 에 띄운 링크.

    Returns:
        ``ours_at``(우리 기록 KST) · ``naver_at``(네이버 sendDate KST) ·
        ``naver_status``·``naver_status_label``·``method``·``wrong_tracking`` ·
        ``known``(어느 한쪽이라도 말이 있는가) ·
        ``mismatch``(**우리 기록만 있고 네이버가 침묵하는가** — 되돌릴 수 없는 호출이
        유실된 자리다. 반대 방향은 판매자센터 직접 발송이라 경고가 아니다).
        ``known`` 이 False 면 화면은 **그 줄 자체를 내지 않는다**.
    """

    delivery = extract_delivery(link.raw_snapshot or {})
    naver_at = _dispatch_time_text(delivery.get("send_date"))
    ours_at = _dispatch_time_text(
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


def _return_axis_view(link: ExternalOrderLink) -> dict[str, Any]:
    """반품이 어디까지 갔는지(회수 · 환불 · 반품 완료)를 화면에 줄 값으로 만든다.

    시각은 사람이 읽는 글자로 바꾸고, 못 읽는 값은 받은 그대로 둔다. 지우면 화면이 기록이 없다고 잘못 말한다.
    ``known`` 이 False 면 화면은 이 줄을 그리지 않는다.
    """

    axis = dict(extract_return_axis(link.raw_snapshot or {}))
    axis["collect_completed_at"] = _dispatch_time_text(axis["collect_completed_at"])
    axis["refund_expected_at"] = _dispatch_time_text(axis["refund_expected_at"])
    axis["return_completed_at"] = _dispatch_time_text(axis["return_completed_at"])
    return axis
