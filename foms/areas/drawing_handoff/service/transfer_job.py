"""도면 전달 한 번에 쓰는 값. 단계마다 여기에 채워 다음 단계로 넘긴다."""

from __future__ import annotations

import copy
import json
import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.orm import Session

from foms.areas.drawing_handoff.service.transfer_plan import FilePlan
from models import Order, User

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class TransferAsk:
    """보내는 쪽이 고른 것. 뜻은 ``perform_drawing_transfer`` 의 인자와 같다."""

    note: str
    mode: str
    files: list[Any]
    is_retransfer: bool
    replace_target_keys: list[str]
    override: bool   # 매니저가 급한 까닭을 적고 건너뛰려 함
    change_document: Callable[[dict[str, Any]], None] | None
    ack_worked: Any
    ack_order_made: bool
    sheet_factories: Any
    keep_current: bool
    item_links: Any


@dataclass
class TransferJob:
    """전달 한 번. ``hotfix`` 까지는 만들 때 넣고 나머지는 앞 단계가 채운다.

    ``doc`` 은 잠근 주문 문서의 사본이라, 저장하기 전에 멈추면 주문은 그대로다.
    """

    db: Session
    order: Order
    order_id: int
    user: User
    user_id: int
    ask: TransferAsk
    doc: dict[str, Any]
    hotfix: bool                      # 생산 · 시공 단계라 보내면 바로 최종 도면이 됨
    actor_uid: int | None = None
    user_name: str = ''
    status: str = ''                  # 보내기 전 도면 상태
    old_files: list[Any] = field(default_factory=list)
    new_files: list[dict[str, Any]] = field(default_factory=list)
    final_upload: bool = False        # 고객컨펌이 끝난 뒤 최종 도면을 올리는 전달
    picks: dict[str, str] = field(default_factory=dict)
    now_str: str = ''
    plan: FilePlan = field(init=False)
    item_links: dict[str, list[str]] = field(default_factory=dict)
    marks: list[Any] | None = None
    factory_items: list[Any] = field(default_factory=list)
    changed: dict[str, list[int]] | None = None   # 바로 반영일 때만 있는 바뀐 도면 번호
    fix_result: dict[str, Any] = field(default_factory=dict)

    @property
    def writer_id(self) -> int:
        """저장한 사람으로 적을 번호."""
        return self.actor_uid if self.actor_uid is not None else self.user_id


def picked_targets(mode: str, one_key: str, keys: list[str] | None) -> list[str]:
    """바꿀 도면 하나와 여럿을 한 목록으로 합친다. 하나가 목록에 없으면 그 하나만 쓴다."""
    one = (one_key or '').strip()
    targets = list(keys or [])
    return [one] if mode != 'REPLACE_ALL' and one and one not in targets else targets


def read_document(order: Order) -> dict[str, Any]:
    """주문 문서의 사본. 옛 기록은 글자로 저장돼 있을 수 있고, 못 읽으면 빈 문서로 본다."""
    raw = order.structured_data
    if isinstance(raw, dict):
        return copy.deepcopy(raw)
    if not raw or not isinstance(raw, str):
        return {}
    try:
        return json.loads(raw)
    except Exception:  # noqa: BLE001 — 옛 기록을 못 읽으면 빈 기록으로 본다
        logger.warning('주문 기록을 못 읽어 빈 기록으로 봄', exc_info=True)
        return {}
