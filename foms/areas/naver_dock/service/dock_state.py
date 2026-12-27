"""네이버 창에서 누른 표시(옮겨 적음 · 추가 상품이 붙을 본품)를 저장할 값으로 바꾼다."""

from __future__ import annotations

import copy
from typing import Any, Optional

from foms.areas.naver_dock.queries.dock_links import item_nos_of_order, naver_link
from foms.areas.naver_dock.schemas.option_copy import ASSIGN_COMMON
from foms.services.datetime_kst import now_utc_naive
from models import ExternalOrderLink


class DockStateError(ValueError):
    """저장할 수 없는 값을 보냈다. 글은 화면에 그대로 보인다."""


def find_link(db: Any, link_id: int) -> Optional[ExternalOrderLink]:
    """표시를 저장할 네이버 연결 줄. 없으면 ``None``."""
    return naver_link(db, link_id)


def next_state(db: Any, link: ExternalOrderLink, body: Any, *, user_id: Any) -> dict[str, Any]:
    """지금 표시에 보낸 값을 얹은 새 표시를 만든다. 저장은 부르는 쪽이 한다.

    Args:
        db: DB 세션.
        link: 표시를 고칠 연결 줄.
        body: 화면이 보낸 값. ``checked`` 와 ``assigned_main`` 가운데 들어 있는 것만 고친다.
        user_id: 누른 사람.

    Raises:
        DockStateError: 보낸 값을 저장할 수 없을 때.
    """
    state = copy.deepcopy(link.triage_state) if isinstance(link.triage_state, dict) else {}
    now_str = now_utc_naive().strftime("%Y-%m-%d %H:%M:%S")
    if "checked" in body:
        if not isinstance(body["checked"], bool):
            raise DockStateError("checked 는 true/false 여야 합니다.")
        state["checked"] = body["checked"]
        state["checked_by"] = user_id
        state["checked_at"] = now_str
    if "assigned_main" in body:
        state["assigned_main"] = _assigned_main(db, link, body["assigned_main"])
        state["assigned_by"] = user_id
        state["assigned_at"] = now_str
    return state


def _assigned_main(db: Any, link: ExternalOrderLink, value: Any) -> Optional[str]:
    """추가 상품이 붙을 본품의 상품주문 번호. ``None`` 은 아직 안 정함이다.

    아무 글이나 저장되지 않게, 주문 전체이거나 같은 주문에 붙은 상품주문일 때만 받는다.
    """
    if value is None:
        return None
    assigned = str(value).strip()
    if assigned == ASSIGN_COMMON:
        return assigned
    if not link.order_id or assigned not in item_nos_of_order(db, link.order_id):
        raise DockStateError("귀속 대상이 이 주문의 본품이 아닙니다.")
    return assigned
