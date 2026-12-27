"""직원방 글에서 주문 칸을 읽어 낸다."""

from __future__ import annotations

import re
from typing import Any, Dict, Tuple


def parse_order_text(text: str) -> Tuple[bool, Dict[str, Any], list[str], Dict[str, Any]]:
    """
    텍스트 파싱 로직 (CT-E-02)
    반환: (성공여부, 파싱된데이터, 누락된필드목록)
    """
    data = {}
    missing = []

    # 정규식 패턴 (고객명, 연락처, 주소, 수주제품)
    name_match = re.search(r"고객명\s*[:\-]?\s*(.+)", text)
    phone_match = re.search(r"연락처\s*[:\-]?\s*([0-9\-\.]+)", text)
    addr_match = re.search(r"주소\s*[:\-]?\s*(.+)", text)
    product_match = re.search(r"수주제품\s*[:\-]?\s*(.+)", text)

    if name_match:
        data["customer_name"] = name_match.group(1).strip()
    else:
        missing.append("고객명")

    if phone_match:
        data["phone"] = phone_match.group(1).strip()
    else:
        missing.append("연락처")

    if addr_match:
        data["address"] = addr_match.group(1).strip()
    else:
        missing.append("주소")

    if product_match:
        data["product"] = product_match.group(1).strip()

    # PII 마스킹 (저장용)
    masked_data = {}
    for k, v in data.items():
        if k == "customer_name" and len(v) >= 2:
            masked_data[k] = v[0] + "*" * (len(v) - 1)
        elif k == "phone" and len(v) >= 10:
            parts = v.split("-")
            if len(parts) == 3:
                masked_data[k] = f"{parts[0]}-****-{parts[2]}"
            else:
                masked_data[k] = v[:3] + "****" + v[-4:]
        else:
            masked_data[k] = v

    success = len(missing) == 0
    return success, data, missing, masked_data
