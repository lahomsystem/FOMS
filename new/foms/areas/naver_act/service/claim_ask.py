"""화면이 보낸 취소 · 반품 요청에서 사유와 승인 여부를 읽는다."""

from __future__ import annotations

from collections.abc import Container
from typing import Any

from foms.areas.naver_act.service.saving import Refused

__all__ = ["DETAIL_MAX", "reason_code", "wants_approval"]

#: 직원이 덧붙인 말은 여기까지만 보낸다.
DETAIL_MAX = 500


def reason_code(payload: dict[str, Any], known: Container[str], missing: str) -> str:
    """고른 사유 코드. 되돌릴 수 없는 일이라 화면을 믿지 않고 네이버가 받는 코드인지 다시 본다.

    Raises:
        Refused: ``known`` 에 없는 코드일 때(400). ``missing`` 을 보여 준다.
    """
    reason = str(payload.get("reason") or "").strip().upper()
    if reason not in known:
        raise Refused(missing)
    return reason


def wants_approval(payload: dict[str, Any]) -> bool:
    """반품을 접수하면서 승인까지 할지. 승인하면 환불이 확정되고 되돌릴 수 없다.

    글자로 온 ``"false"`` 를 참으로 읽으면 켜지 않은 사람이 환불을 내게 되므로, 끈다는 뜻의 글자는 모두 거짓이다.
    """
    approve = payload.get("approve")
    if isinstance(approve, str):
        return approve.strip().lower() not in ("", "false", "0", "no", "n")
    return bool(approve)
