"""그 사이 바뀐 부품 표시를 화면이 받아 가는 주소."""

from __future__ import annotations

import datetime
from typing import Any, Optional

from flask import g, request
from sqlalchemy.exc import SQLAlchemyError

from foms.areas.production_base.service.finish_offer import is_inspect_account
from foms.areas.production_base.service.part_access import (
    can_revert_completed,
    own_parts,
)
from foms.areas.production_base.service.part_board import (
    mine_other,
    other_part_word,
    part_sync_cursor,
)
from foms.areas.production_base.service.part_card_crew import attach_crew
from foms.areas.production_base.service.part_mark_rules import mark_payload
from foms.areas.production_marks.queries.part_marks_read import fetch_finish, fetch_sync
from foms.areas.production_marks.routes.answers import fail, ok, refuse_reader
from foms.core.db import get_db
from foms.services.error_logging import log_handled_exception
from models import ProductionPartMark

#: 한 번에 받는 주문 수 상한(화면은 넘으면 나눠 부른다).
SYNC_MAX_ORDERS = 300
_SINCE_MAX_LEN = 40


class _BadRequest(Exception):
    """보낸 값이 틀렸다."""

    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


def parse_order_ids(raw: Any) -> list[int]:
    """쉼표로 이은 주문 번호를 보낸 차례대로, 겹치지 않게 돌려준다.

    Raises:
        _BadRequest: 비었거나 숫자가 아닌 칸 · :data:`SYNC_MAX_ORDERS` 초과.
    """
    parts = [p.strip() for p in str(raw or "").split(",") if p.strip()]
    if not parts:
        raise _BadRequest(400, "BAD_REQUEST", "주문 번호가 없어요.")
    if len(parts) > SYNC_MAX_ORDERS:
        raise _BadRequest(400, "TOO_MANY", f"한 번에 주문 {SYNC_MAX_ORDERS}건까지만 받을 수 있어요.")
    ids: list[int] = []
    for part in parts:
        if not part.isdigit() or int(part) <= 0:
            raise _BadRequest(400, "BAD_REQUEST", "주문 번호가 올바르지 않아요.")
        if int(part) not in ids:
            ids.append(int(part))
    return ids


def parse_since(raw: Any) -> datetime.datetime:
    """서버가 준 ISO 시각 글을 시간대 없는 UTC 시각으로 바꾼다.

    Raises:
        _BadRequest: 없거나 ISO 시각이 아닐 때.
    """
    text = str(raw or "").strip()
    try:
        if not text or len(text) > _SINCE_MAX_LEN:
            raise ValueError(text)
        value = datetime.datetime.fromisoformat(text)
    except ValueError:
        raise _BadRequest(400, "BAD_SINCE", "받아 올 기준 시각이 올바르지 않아요. [다시 받기]를 눌러 주세요.") from None
    if value.tzinfo is not None:
        value = value.astimezone(datetime.timezone.utc).replace(tzinfo=None)
    return value


def sync_mark_body(row: ProductionPartMark, viewer_id: Any = None, viewer_parts: tuple[str, ...] = ()) -> dict[str, Any]:
    """카드 한 장의 표시. 표시를 바꿨을 때 주는 답과 같은 꼴에 다른 파트 줄의 낱말(``word`` · ``tone``)을 더한다.

    받는 사람(``viewer_id``)이 맡은 파트(``viewer_parts``)이고 그 사람이 작업 중이면 낱말은 "내 작업"이다.
    """
    payload = mark_payload(row)
    mine = mine_other(row, str(row.part), viewer_id, viewer_parts)
    word = other_part_word(str(row.part), payload["state"], mine)
    return {**payload, "order_id": int(row.order_id), "drawing_key": str(row.drawing_key), "part": str(row.part),
            "word": word["word"], "tone": word["tone"]}


def api_part_marks_since():
    """``since`` 뒤에 바뀐 표시, 주문마다 지금 막혔는지(``blocks``), 다음에 보낼 시각(``server_time``)."""
    user = getattr(g, "current_user", None)
    refused = refuse_reader(user, "생산 화면을 볼 수 있는 직원만 받을 수 있어요.")
    if refused is not None:
        return refused
    try:
        order_ids = parse_order_ids(request.args.get("order_ids"))
        since = parse_since(request.args.get("since"))
    except _BadRequest as exc:
        return fail(exc.status, exc.code, exc.message)
    server_time = part_sync_cursor()  # 읽기 전에 잰다. 읽는 사이에 바뀐 줄은 다음 번에 한 번 더 받는다
    db = get_db()
    try:
        loaded: Optional[dict[int, Any]] = {} if is_inspect_account(user) else None
        rows, blocks = fetch_sync(db, order_ids, since, loaded=loaded, lead=can_revert_completed(user))
        finish = fetch_finish(db, user, {int(r.order_id) for r in rows} | set(loaded or {}), blocks, loaded or {})
    except SQLAlchemyError:
        db.rollback()
        log_handled_exception("파트 표시 받기")
        return fail(500, "READ_FAILED", "표시를 받아 오지 못했어요. 잠시 뒤 [다시 받기]를 눌러 주세요.")
    mine = own_parts(user)
    return ok({"marks": [attach_crew(sync_mark_body(r, user.id, mine), user) for r in rows],
               "blocks": blocks, "finish": finish, "server_time": server_time})


#: 옛 endpoint 이름 → 새 view.
NEW_VIEWS = {"production_part_marks.api_part_marks_since": api_part_marks_since}
