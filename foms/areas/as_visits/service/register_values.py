"""AS 접수 요청에서 값을 읽고 검사한다."""

from __future__ import annotations

import datetime
from typing import Any, Dict

from foms.areas.as_visits.schemas.register import RegisterValues
from foms.areas.as_visits.service.billing import _coerce_billing_amount, _coerce_billing_type
from foms.services.shipment.item_workers import clean_names


class ShippingDateError(Exception):
    """상차일이 날짜 꼴이 아니다. 다른 값이 틀렸을 때(400)와 달리 409 로 답하므로 ValueError 와 나눈다."""


def read_values(data: Dict[str, Any], as_content: str) -> RegisterValues:
    """요청에서 접수 값을 읽는다. ``as_content`` 는 이미 거른 접수 내용이다.

    Raises:
        ValueError: 비용 갈래나 금액이 틀렸다.
        ShippingDateError: 상차일이 틀렸다.
    """
    billing_type = _coerce_billing_type(data.get("billing_type") or "free")
    billing_amount = _coerce_billing_amount(data.get("amount")) if billing_type == "paid" else None
    shipping = str(data.get("shipping_scheduled_date") or "").strip() or None
    if shipping:
        _check_shipping(shipping)
    return RegisterValues(
        as_content=as_content,
        billing_type=billing_type,
        billing_amount=billing_amount,
        source_screen=str(data.get("source_screen") or "").strip(),
        recurrence=bool(data.get("recurrence")),
        as_worker_names=clean_names(data.get("as_worker_names")),
        installer_fault=data.get("installer_fault") is True,
        shipping=shipping,
        attachment_ids=data.get("reception_attachment_ids"),
    )


def _check_shipping(shipping: str) -> None:
    """상차일 꼴을 본다. 다시 접수는 ``register_as_cycle`` 의 검사를 타지 않아 여기서 함께 거른다."""
    try:
        datetime.datetime.strptime(shipping, "%Y-%m-%d")
    except ValueError as exc:
        raise ShippingDateError("상차일 형식이 올바르지 않습니다. (YYYY-MM-DD)") from exc
