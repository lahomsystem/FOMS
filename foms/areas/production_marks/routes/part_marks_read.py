"""part_marks_read.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

import datetime
from typing import Any, Optional

from flask import g, jsonify, request
from sqlalchemy.exc import SQLAlchemyError

from foms.areas.production_base.service.finish_offer import is_inspect_account
from foms.areas.production_base.service.home_access import can_view_production_home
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
from foms.core.db import get_db
from foms.services.orders.order_mutation_policy import user_can_read_order
from models import ProductionPartMark

#: 한 번에 받는 주문 수 상한(화면은 넘으면 나눠 부른다).
SYNC_MAX_ORDERS = 300
_SINCE_MAX_LEN = 40


class _BadRequest(Exception):
    """질의 값이 틀렸을 때(상태 · 코드 · 글)."""

    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


def _fail(status: int, code: str, message: str):
    return jsonify({"success": False, "data": {"code": code}, "error": message}), status


def parse_order_ids(raw: Any) -> list[int]:
    """``order_ids`` 글(쉼표) → 겹침 없는 양의 정수 id 목록(보낸 순서).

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
    """``since`` 글(서버가 준 ISO 시각) → UTC naive datetime. 시간대가 붙어 있으면 UTC 로 바꾼다.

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
    """카드가 쓰는 표시 한 장 — 쓰기 응답과 같은 꼴(``mark_payload``) + 다른 파트 한 줄 낱말(``word`` · ``tone``).

    2026-11-23(§7)부터 ``mark_payload`` 가 ``picked_at`` · ``picked_day`` · ``handed_from_name`` · ``handed_at`` 을 더 싣는다
    (같은 줄에 실려 가므로 쿼리는 그대로 1). 2026-11-25(multi-holder §7-1)부터 작업하는 사람 목록 ``holders`` · ``holder_n`` ·
    ``done_n`` 도 같은 줄에서 싣는다(쿼리 그대로). 지금 칸의 이름 · 값은 그대로다. 받는 사람(``viewer_id`` · ``viewer_parts`` =
    :func:`~foms.services.production.part_access.own_parts`)의 파트이고 그 사람 몫이 작업 중이면 낱말은 "내 작업"(판이 그린 낱말과
    같은 규칙, 2026-11-23 §4-12 — 이미 읽은 사용자 행, 쿼리 0).
    """
    payload = mark_payload(row)
    mine = mine_other(row, str(row.part), viewer_id, viewer_parts)
    word = other_part_word(str(row.part), payload["state"], mine)
    return {**payload, "order_id": int(row.order_id), "drawing_key": str(row.drawing_key), "part": str(row.part),
            "word": word["word"], "tone": word["tone"]}


def api_part_marks_since():
    """그 주문들의 ``since`` 뒤 바뀐 표시 줄 + 주문마다 지금 막힘(``blocks``) + 다음 ``since``(``server_time``). 볼 수 없는 사람 403."""
    user = getattr(g, "current_user", None)
    if user is None:
        return _fail(401, "AUTH_REQUIRED", "로그인이 필요해요.")
    # 주문 없이 묻는 읽기 범위 — 우리 직원은 전역 True, 협력사 · 켜진 프리랜서는 주문마다라 False(이 목록은 막는다).
    if not can_view_production_home(user) or not user_can_read_order(user, None):
        return _fail(403, "FORBIDDEN", "생산 화면을 볼 수 있는 직원만 받을 수 있어요.")
    try:
        order_ids = parse_order_ids(request.args.get("order_ids"))
        since = parse_since(request.args.get("since"))
    except _BadRequest as exc:
        return _fail(exc.status, exc.code, exc.message)
    server_time = part_sync_cursor()  # 읽기 **전** 시각 — 읽는 사이 쓴 줄은 다음 번에 겹쳐 받는다
    db = get_db()
    try:
        loaded: Optional[dict[int, Any]] = {} if is_inspect_account(user) else None
        rows, blocks = fetch_sync(db, order_ids, since, loaded=loaded, lead=can_revert_completed(user))
        finish = fetch_finish(db, user, {int(r.order_id) for r in rows} | set(loaded or {}), blocks, loaded or {})
    except SQLAlchemyError:
        db.rollback()
        return _fail(500, "READ_FAILED", "표시를 받아 오지 못했어요. 잠시 뒤 [다시 받기]를 눌러 주세요.")
    mine = own_parts(user)  # 여러 파트 계정의 "내 작업" 낱말(쿼리 0)
    # 받는 사람 몫 칸(crew — 이름 줄 · 내 몫, multi-holder M2)은 같은 줄에서(쿼리 0)
    response = jsonify({"success": True, "data": {"marks": [attach_crew(sync_mark_body(r, user.id, mine), user) for r in rows],
                                                  "blocks": blocks, "finish": finish, "server_time": server_time},
                        "error": None})
    response.headers["Cache-Control"] = "private, no-store"
    return response, 200
