"""생산 파트 표시 받아 오기 API — 다른 사람 표시를 30초마다(설계서 §15.4 GET 줄 · §15.6 끝, P15-7).

``GET /api/production/part-marks?order_ids=1,2,3&since=<서버 시각>`` — ``updated_at > since`` 인 표시 줄만 돌려준다.

* 같은 Blueprint(``production_part_marks``)에 라우트만 더한다 — 쓰기 모듈(``part_marks.py``)이 500줄 래칫에 닿아 따로 둔다.
  ``foms/api/production/__init__.py`` 가 이 모듈을 import 해야 라우트가 붙는다.
* 문: 생산 첫 화면을 볼 수 있는 사람(:func:`can_view_production_home`) + 주문 읽기 범위(:func:`user_can_read_order`).
  협력사 · 켜진 프리랜서는 주문마다 판정이 갈리는 계정이라 이 화면 목록을 받지 않는다(403). 우리 직원은 주문 읽기가
  전역이라, 살아 있는 ERP 주문 · 생산 첫 화면 단계가 아닌 id(지운 주문 · 초안 · ERP 밖 주문 · 없는 id)는 **조용히 뺀다**.
* 쿼리 1(주문 수와 무관): 주문(기본 키 · ``status`` · ``erp_stage_code`` · ``mutation_version``) ⟕ 표시 줄(``updated_at > since``) —
  표시 줄 쪽은 유일 제약 ``uq_production_part_marks_order_key_part``(앞머리 ``order_id``)를 탄다. 주문 JSON 은 싣지 않는다.
* 주문마다 지금 막힘(``blocks`` — 보류 · 도면 고치는 중 · 생산 단계 아님, 비평 C06)은 :func:`~foms.services.production.sync_blocks.cached_blocks`
  캐시에서(열쇠에 ``mutation_version`` — 버전이 오른 주문 · 수명 5분이 지난 주문만 쿼리 2 로 그 주문 JSON 을 읽는다). 평소 = 쿼리 1.
* 검수 파트 계정만(:func:`~foms.services.production.finish_offer.is_inspect_account`) 완료 카드 [제작 완료] 재료(``finish`` — 판이 그릴 때와
  같은 :func:`~foms.services.production.finish_offer.card_finish`, 사장님 2026-11-29 답 78 "다른 검수 직원이 마지막 장을 끝내면 내 카드에도
  바로")를 **이번에 표시 줄이 바뀌었거나 막힘을 새로 계산한 주문만** 싣는다(:func:`fetch_finish` — 그 주문 표시 줄 전부 +1, 주문 JSON 은
  막힘 읽기와 한 번에 · 못 읽었으면 +1). 바뀐 주문이 없는 평소 받기 · 그 밖 사람 = 쿼리 그대로(빈 사전).
* 응답 ``server_time`` = 다음 ``since``(:func:`part_sync_cursor` — 커밋 지연만큼 되감은 서버 시각). 기기 시계는 쓰지 않는다.
* 읽기라 쓰기 정책 가드 · CSRF 대상이 아니다(GET). 한 태블릿 시간당 120번(§15.6).
"""

from __future__ import annotations

import datetime
from typing import Any, Optional

from flask import g, jsonify, request
from sqlalchemy import and_
from sqlalchemy.exc import SQLAlchemyError

from db import get_db
from foms.api.production.part_marks import production_part_marks_bp
from foms.services.orders.order_mutation_policy import user_can_read_order
from foms.services.production.home_access import can_view_production_home
from foms.services.production.part_access import can_revert_completed, own_parts
from foms.services.production.date_groups import date_groups, split_groups
from foms.services.production.finish_offer import card_finish, is_inspect_account
from foms.services.production.part_board import mine_other, other_part_word, part_sync_cursor
from foms.services.production.part_board_ctx import fetch_part_marks, order_marks_of
from foms.services.production.part_card_crew import attach_crew
from foms.services.production.part_mark_rules import mark_payload
from foms.services.production.sync_blocks import cached_blocks
from foms.services.production_home_read_model import PRODUCTION_HOME_STAGE_CODES
from models import Order, ProductionPartMark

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


def fetch_sync(db: Any, order_ids: list[int], since: datetime.datetime, *,
               loaded: Optional[dict[int, Any]] = None, lead: bool = False) -> tuple[list[ProductionPartMark], dict[str, Any]]:
    """그 주문들 표시 줄 중 ``updated_at > since`` 인 줄 + 주문마다 지금 막힘 — 쿼리 한 번(+ 바뀐 주문이 있을 때만 그 주문 JSON 한 번).

    살아 있는 ERP 주문 · 생산 첫 화면 단계(``PRODUCTION_HOME_STAGE_CODES``, 첫 화면 행 쿼리와 같은 범위)만 남긴다. 주문 ⟕ 표시 줄이라 바뀐
    표시 줄이 없는 주문도 한 줄로 와서 막힘을 싣는다(보류는 표시 줄을 안 바꾼다).

    Args:
        loaded: 주면 막힘을 새로 계산하느라 읽은 주문 JSON 을 여기에 담고, 그 한 번에 표시 줄이 바뀐 주문 JSON 도 같이 읽는다
            (:func:`fetch_finish` 가 다시 읽지 않게 — 검수 파트 계정만 넘긴다).
        lead: 받는 사람이 보류를 풀 수 있는지(반장 · 관리자 — 보류 까닭 글만 가른다, 사장님 2026-12-02 답 193).

    Returns:
        (바뀐 표시 줄 — ``updated_at`` · ``id`` 순, ``{주문 id 글: {all, keys}}``).
    """
    rows = (
        db.query(Order.id, Order.mutation_version, Order.status, Order.erp_stage_code, ProductionPartMark)
        .select_from(Order)
        .outerjoin(ProductionPartMark, and_(ProductionPartMark.order_id == Order.id,
                                            ProductionPartMark.order_id.in_(sorted(order_ids)),  # 유일 제약 앞머리를 타게
                                            ProductionPartMark.updated_at > since))
        .filter(
            Order.id.in_(sorted(order_ids)),
            Order.active_filter(),
            Order.is_erp_order.is_(True),
            Order.erp_stage_code.in_(list(PRODUCTION_HOME_STAGE_CODES)),
        )
        .order_by(ProductionPartMark.updated_at.asc(), ProductionPartMark.id.asc())
        .all()
    )
    marks = [mark for *_head, mark in rows if mark is not None]
    heads = {int(oid): (version, status, flat_stage) for oid, version, status, flat_stage, _mark in rows}
    extra = {int(m.order_id) for m in marks} if loaded is not None else set()

    def _load(ids: list[int]) -> dict[int, Any]:  # 캐시에 없는 주문만 — 쿼리 2
        sds = {int(oid): sd for oid, sd in db.query(Order.id, Order.structured_data).filter(Order.id.in_(sorted(set(ids) | extra))).all()}
        if loaded is not None:
            loaded.update(sds)
        return sds

    return marks, cached_blocks(heads, _load, lead=lead)


def fetch_finish(db: Any, user: Any, touched: set[int], blocks: dict[str, Any], loaded: dict[int, Any]) -> dict[str, Any]:
    """검수 파트 계정의 완료 카드 [제작 완료] 재료 — ``touched``(이번 받기에 표시 줄이 바뀌었거나 막힘을 새로 계산한 주문)만.

    판 맥락(:func:`~foms.services.production.part_board_ctx._finish_offers`)과 같은 규칙: 주문 통째 막힘(보류 · 도면 고치는 중 · 생산 단계
    아님 — ``blocks[id].all``)이 있으면 None, 아니면 :func:`~foms.services.production.finish_offer.card_finish` 그대로(공정 넷이 실제로
    다 끝났는지 · 섞인 주문은 내 공장). 화면은 받은 값으로 그 주문 검수 카드의 단추를 넣고 뺀다(짐작하지 않는다).

    Args:
        loaded: :func:`fetch_sync` 가 이미 읽은 주문 JSON(없는 주문만 한 번 더 읽는다).

    Returns:
        ``{주문 id 글: 재료 또는 None}``. 검수 파트 계정이 아니거나 ``touched`` 가 비면 빈 사전(쿼리 0).
    """
    if not touched or not is_inspect_account(user):
        return {}
    out: dict[str, Any] = {str(oid): None for oid in sorted(touched) if str(oid) in blocks}
    open_ids = [oid for oid in sorted(touched) if str(oid) in blocks and (blocks[str(oid)] or {}).get("all") is None]
    if not open_ids:
        return out
    need = [oid for oid in open_ids if oid not in loaded]
    if need:  # 막힘이 캐시에서 나와 주문 JSON 을 안 읽은 주문 — 쿼리 +1
        loaded.update({int(oid): sd for oid, sd in db.query(Order.id, Order.structured_data).filter(Order.id.in_(need)).all()})
    marks = order_marks_of(fetch_part_marks(db, open_ids))  # 그 주문 표시 줄 전부 — 쿼리 +1
    groups = _split_groups_of(db, {oid: loaded.get(oid) or {} for oid in open_ids})
    for oid in open_ids:
        out[str(oid)] = card_finish(loaded.get(oid) or {}, marks.get(oid, []), user, order_id=oid, groups=groups.get(oid))
    return out


def _split_groups_of(db: Any, sds: dict[int, Any]) -> dict[int, list[Any]]:
    """날짜 묶음이 있는 주문만 지방 · 상차일 칸을 읽어 :func:`split_groups`(날짜 완료 API 와 같은 판정) — 나눔 주문이 없으면 쿼리 0."""
    split = [oid for oid, sd in sds.items() if date_groups(sd)]
    if not split:
        return {}
    rows = db.query(Order.id, Order.is_regional, Order.shipping_scheduled_date).filter(Order.id.in_(split)).all()  # 쿼리 +1
    return {int(oid): split_groups(sds[int(oid)], regional=regional, loading_date=loading) for oid, regional, loading in rows}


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


@production_part_marks_bp.route("/part-marks", methods=["GET"])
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
