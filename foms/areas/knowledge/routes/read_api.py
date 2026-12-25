"""회사 지식 읽기 주소(찾기 · 표 · 카드 · 판 · 이웃 · 온톨로지)."""

from __future__ import annotations

import logging
from typing import Any, Callable, Optional

from flask import Response, abort, g, jsonify, request
from sqlalchemy.exc import SQLAlchemyError

from foms.areas.knowledge.service.items.access import screen_viewer
from foms.areas.knowledge.service.items.around import AroundQueryError, brain_points, parse_around, search_around
from foms.areas.knowledge.service.items.browse import (
    TableQueryError,
    parse_table_query,
    search_grouped,
    table_page,
    table_rows,
    type_map,
)
from foms.areas.knowledge.service.items.card import item_card
from foms.areas.knowledge.service.items.read import current_item
from foms.areas.knowledge.service.items.release_view import release_diff, release_page
from foms.areas.knowledge.service.items.scope import Viewer
from foms.areas.knowledge.service.items.table_export import MAX_EXPORT_ROWS, build_csv, export_filename
from foms.areas.knowledge.service.items.usage_view import item_usage
from foms.areas.knowledge.service.plan.ontology_view import ontology_erp_type, ontology_summary, ontology_type
from foms.areas.knowledge.service.propose.quality import quality_counts
from foms.core.db import get_db
from foms.services.ai_staff.evals_cq import cq_exam
from foms.services.datetime_kst import get_today_kst, now_utc_naive
from foms.services.graft_flags import enabled as graft_enabled
from models import SecurityLog

logger = logging.getLogger(__name__)
EXPORT_AUDIT_ACTION = "BRAIN_TABLE_EXPORT_CSV"
NOT_FOUND = "찾을 수 없습니다."
BAD_QUERY = "선택한 값이 올바르지 않습니다."


def _ok(data: Any) -> tuple[Any, int]:
    """성공 응답 — 사람마다 보이는 것이 달라 캐시하지 않는다."""
    response = jsonify({"success": True, "data": data, "error": None})
    response.headers["Cache-Control"] = "private, no-store"
    return response, 200


def _fail(status: int, error: str) -> tuple[Any, int]:
    """실패 응답(정한 글만)."""
    response = jsonify({"success": False, "data": None, "error": error})
    response.headers["Cache-Control"] = "private, no-store"
    return response, status


def _viewer() -> tuple[Optional[Viewer], Optional[tuple[Any, int]]]:
    """로그인 안 함 401 · 열 수 없는 사람 404 · 열 수 있으면 (Viewer, None)."""
    user = getattr(g, "current_user", None)
    if user is None:
        return None, _fail(401, "로그인이 필요합니다.")
    viewer = screen_viewer(user)
    if viewer is None:
        return None, _fail(404, NOT_FOUND)
    return viewer, None


def _read(build: Callable[[Any, Viewer], Any]) -> tuple[Any, int]:
    """권한 확인 → 읽기 → 읽기 트랜잭션 닫기. ``build`` 가 ``None`` 을 돌려주면 404."""
    viewer, denied = _viewer()
    if denied:
        return denied
    db = get_db()
    try:
        data = build(db, viewer)
    finally:
        db.rollback()  # 읽기만 — 트랜잭션을 닫는다
    return _ok(data) if data is not None else _fail(404, NOT_FOUND)


def brain_search() -> tuple[Any, int]:
    """찾기(화면 1) — 유형별 묶음."""
    query = request.args.get("q", "")
    return _read(lambda db, viewer: search_grouped(db, viewer, query, today=get_today_kst()))


def brain_table() -> tuple[Any, int]:
    """지식 표(화면 2) — 목록 밖 고르기 값은 400."""
    try:
        query = parse_table_query(request.args)
    except TableQueryError:
        viewer, denied = _viewer()  # 권한 없는 사람에게는 400 대신 404 · 401 그대로
        return denied if denied else _fail(400, BAD_QUERY)
    return _read(lambda db, viewer: table_page(db, viewer, query, today=get_today_kst()))


def brain_table_export() -> Any:
    """지식 표 내려받기(판 ⑦ [내보내기] · D233) — 지금 거른 표 그대로, ADMIN 만(그 밖 화면을 여는 사람은 403, 못 여는 사람은
    404 · 401). 볼 수 없는 유형 · 층은 질의 단계에서 빠진다. :data:`MAX_EXPORT_ROWS` 줄을 넘으면 400(거르기로 줄인다).
    감사 한 줄(``BRAIN_TABLE_EXPORT_CSV`` — 물음 · 줄 수)을 커밋한 뒤 파일을 준다."""
    viewer, denied = _viewer()
    if denied:
        return denied
    if not viewer.is_admin:
        return _fail(403, "내보내기는 관리자만 할 수 있습니다.")
    try:
        query = parse_table_query(request.args)
    except TableQueryError:
        return _fail(400, BAD_QUERY)
    today = get_today_kst()
    db = get_db()
    total, rows = table_rows(db, viewer, query, today=today, limit=MAX_EXPORT_ROWS)
    if total > MAX_EXPORT_ROWS:
        db.rollback()
        return _fail(400, f"한 번에 {MAX_EXPORT_ROWS:,}건까지 내려받을 수 있습니다. 검색 조건을 좁혀 주세요.")
    filename = export_filename(query.item_type, today)
    picked = {name: value for name, value in (("type", query.item_type), ("layer", query.layer), ("brand", query.brand),
                                               ("status", query.status), ("grade", query.grade),
                                               ("confidence", query.confidence), ("check", query.check),
                                               ("sort", query.sort)) if value}
    try:
        db.add(SecurityLog(user_id=int(g.current_user.id), action=EXPORT_AUDIT_ACTION, target_type="brain_table",
                           message=f"회사 지식 표 CSV 내려받기: {len(rows)}줄",
                           detail={"query": picked, "rows": len(rows), "filename": filename}))
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        logger.exception("[BRAIN] 지식 표 내려받기 감사 기록 실패")
        return _fail(500, "내려받지 못했습니다. 잠시 후 다시 시도해 주세요.")
    return Response(build_csv(rows), mimetype="text/csv", headers={
        "Content-Disposition": f'attachment; filename="{filename}"', "X-Content-Type-Options": "nosniff",
        "Cache-Control": "private, no-store"})


def _erp_on() -> bool:
    """접목판 ERP 읽기 스위치가 이 사람에게 켜졌나(env 만 — DB 를 읽지 않는다)."""
    return graft_enabled("erp_read", getattr(g, "current_user", None))


def brain_item(key: str) -> tuple[Any, int]:
    """항목 카드(화면 3) — 볼 수 없거나 없으면 404(둘을 가르지 않는다)."""
    return _read(lambda db, viewer: item_card(db, viewer, key[:120], today=get_today_kst()))


def _usage_or_card(db: Any, viewer: Viewer, key: str) -> Any:
    """키 자체가 ``…/usage`` 로 끝나는 항목이면 그 카드(지금 길 그대로), 아니면 그 앞 키의 쓰인 곳."""
    today = get_today_kst()
    whole = f"{key}/usage"[:120]
    if current_item(db, viewer, whole, today) is not None:
        return item_card(db, viewer, whole, today=today)
    return item_usage(db, viewer, g.current_user, key[:120], today=today, now_utc=now_utc_naive())


def brain_item_usage(key: str) -> tuple[Any, int]:
    """지식 카드 '쓰인 곳'(설계서 2026-11-14-foms-graft 3.8) — ERP 읽기 스위치가 꺼진 사람에게는 지금 길(카드) 그대로."""
    if not _erp_on():
        return brain_item(f"{key}/usage")
    return _read(lambda db, viewer: _usage_or_card(db, viewer, key))


def brain_type_map() -> tuple[Any, int]:
    """유형 지도(화면 7)."""
    return _read(type_map)


def brain_releases() -> tuple[Any, int]:
    """판 목록(화면 6)."""
    page = request.args.get("page", type=int) or 1
    return _read(lambda db, viewer: release_page(db, viewer, page=page))


def brain_release_diff(number: int) -> tuple[Any, int]:
    """판 차이 요약(화면 6) — 볼 수 있는 바뀜이 없으면 404."""
    return _read(lambda db, viewer: release_diff(db, viewer, number))


def brain_around() -> tuple[Any, int]:
    """이웃 찾기(화면 9 · 뇌 보기) — 꼴 밖 물음은 400(권한 없는 사람에게는 404 · 401 그대로)."""
    try:
        query = parse_around(request.args)
    except AroundQueryError:
        viewer, denied = _viewer()
        return denied if denied else _fail(400, BAD_QUERY)
    return _read(lambda db, viewer: search_around(db, viewer, query, today=get_today_kst()))


def brain_points_api() -> tuple[Any, int]:
    """뇌 보기 바탕 점 — 볼 수 있는 · 유효 기간 안 항목만."""
    return _read(lambda db, viewer: brain_points(db, viewer, today=get_today_kst()))


def brain_quality() -> tuple[Any, int]:
    """연결 개수 규칙 품질 수 — 볼 수 있는 것만 센다. 관리자만 — 팀장은 404(설계서 2026-12-14-brain-quality-admin-only)."""
    return _read(lambda db, viewer: quality_counts(db, viewer, today=get_today_kst()) if viewer.is_admin else None)


def brain_ontology() -> tuple[Any, int]:
    """온톨로지 탭 왼쪽 목록 — 수는 볼 수 있는 것만. ERP 읽기가 켜진 사람에게만 ``erp`` 칸."""
    erp = _erp_on()
    return _read(lambda db, viewer: ontology_summary(db, viewer, today=get_today_kst(), erp=erp, exam=cq_exam(db)))


def brain_ontology_erp(kind: str) -> tuple[Any, int]:
    """ERP 물건 종류 상세 — 모르는 종류는 404. ERP 읽기가 꺼진 사람에게는 없는 주소와 같은 답(지금 그대로)."""
    if getattr(g, "current_user", None) is not None and not _erp_on():
        abort(404)
    return _read(lambda db, viewer: ontology_erp_type(kind[:40]))


def brain_ontology_type(item_type: str) -> tuple[Any, int]:
    """온톨로지 탭 오른쪽 상세 — 모르는 종류는 404."""
    return _read(lambda db, viewer: ontology_type(db, viewer, item_type[:40], today=get_today_kst()))


#: 옛 endpoint 이름 → 새 view.
NEW_VIEWS = {
    "brain_api.brain_search": brain_search,
    "brain_api.brain_table": brain_table,
    "brain_api.brain_table_export": brain_table_export,
    "brain_api.brain_item": brain_item,
    "brain_api.brain_item_usage": brain_item_usage,
    "brain_api.brain_type_map": brain_type_map,
    "brain_api.brain_releases": brain_releases,
    "brain_api.brain_release_diff": brain_release_diff,
    "brain_api.brain_around": brain_around,
    "brain_api.brain_points_api": brain_points_api,
    "brain_api.brain_quality": brain_quality,
    "brain_api.brain_ontology": brain_ontology,
    "brain_api.brain_ontology_erp": brain_ontology_erp,
    "brain_api.brain_ontology_type": brain_ontology_type,
}
