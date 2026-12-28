"""설정 수정 기록의 본문 읽기."""

from __future__ import annotations

from typing import Any

from models import SystemSettingReceipt


def receipt_data(receipt: SystemSettingReceipt) -> dict[str, Any]:
    """수정 기록 본문의 ``data`` 칸(꼴이 틀리면 빈 dict)."""
    body = receipt.response_body if isinstance(receipt.response_body, dict) else {}
    return body["data"] if isinstance(body.get("data"), dict) else {}
