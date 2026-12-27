"""네이버 작업이 어디까지 했는지 적어 둔 설정 한 줄을 읽는다."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from foms.core.settings import saved_setting


def saved_state(session: Session, key: str) -> dict[str, Any]:
    """적어 둔 상태. 줄이 없거나 꼴이 틀리면 빈 dict 다.

    ``foms.core.settings.read_setting`` 은 꼴이 틀리면 오류를 낸다. 그러면 깨진 값 하나 때문에
    주문 수집이 멈추므로 쓰지 않는다.
    """
    value = saved_setting(session, key).value
    return value if isinstance(value, dict) else {}
