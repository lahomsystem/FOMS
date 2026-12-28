"""'회사 지식' JSON API(설계서 2026-11-02-haud-master-brain 7.5 'API' · 화면 1 · 2 · 3 · 6 · 7) — **읽기만**(⑤-2).

접두 ``/api/brain`` — 모두 GET:

- ``/search?q=`` 찾기 — 유형별 묶음(PostgreSQL pg_trgm · SQLite 부분 일치).
- ``/table?type=&layer=&brand=&status=&grade=&confidence=&check=&sort=&page=&per_page=`` 지식 표(유형 하나 · 쪽 — 유형이
  없으면 모든 유형, 점검 2차 w1-06 · D232).
- ``/table/export.csv`` (같은 물음) 지금 거른 표 내려받기(ADMIN 만 — 판 ⑦ [내보내기] · D233). 감사 한 줄을 남긴 뒤 CSV.
- ``/items/<키>`` 항목 카드(링크 · 바깥 정본 칩 · 사본 · 이력).
- ``/type-map`` 유형 지도(유형 · 링크 종류 · 허용 짝 · 유형별 수).
- ``/releases?page=`` 판 목록 · ``/releases/<번호>`` 판 차이 요약.
- ``/around?key=&kinds=a,b&depth=1|2&limit=`` 이웃 찾기(Search Around — 7.7 · D105) — 이웃 지도 · 뇌 보기 탭(점 · 선 · 종류별 수).
- ``/points`` 뇌 보기 바탕 점(키 · 유형 · 상태 표시 · 쓰인 횟수 — 이름 없음 · 상한 5,000).
- ``/quality`` 연결 개수 규칙 품질 수(최소 미달 · 최대 넘음 — D105).
- ``/ontology`` 온톨로지 탭 왼쪽 목록(종류 · 연결 · 동작 · 능력 질문 점수) · ``/ontology/types/<유형>`` 오른쪽 상세(속성 틀 · 채움 ·
  연결 · 예시 — 설계서 2026-11-12 온톨로지 7절 · D187 · D188).
- 접목판 ERP 읽기(``erp_read`` 스위치 — 설계서 2026-11-14-foms-graft 3.8)가 켜진 사람에게만: ``/ontology`` 답의 ``erp`` 칸 ·
  ``/ontology/erp/<종류>`` ERP 물건 상세 · ``/items/<키>/usage`` 쓰인 곳(지난 14일 수 · 최근 줄 · 이어진 ERP 물건). 꺼진 사람에게는
  지금과 같은 답이다 — ``/items/<키>/usage`` 는 키가 ``…/usage`` 로 끝나는 항목 카드로 읽힌다(지금 길 그대로).

여는 사람은 켜진 ADMIN 과 층 승인자 팀 MANAGER 뿐(D101 — :func:`foms.services.brain.access.screen_viewer`). 로그인 안 함 401,
그 밖(다른 역할 · 협력사 직원)은 **404**(있는지도 알리지 않는다). PARTNER 세션은 이 핸들러 앞에서 협력사 문지기
(:func:`foms.services.auth.partner_scope.partner_gate`)가 없는 주소와 같은 답(403)으로 막는다. 모든 질의 · 수는 보는 사람의
보기 범위로 질의 단계에서 거른다. 응답은 ``{"success", "data", "error"}``, 오류 글은 이 모듈이 정한 글만. 쓰기(제안 · 결정 ·
되돌리기)는 다음 단계라 여기 없다 — 쓰기가 생기면 공용 CSRF · Origin 가드와 쓰기 정책 manifest 뒤에 둔다.
"""

from __future__ import annotations

from typing import Any, Callable, Optional

import logging

from flask import Blueprint, Response, abort, g, jsonify, request
from sqlalchemy.exc import SQLAlchemyError

from db import get_db
from foms.services.ai_staff.evals_cq import cq_exam
from foms.services.brain.access import screen_viewer
from foms.services.brain.around import AroundQueryError, brain_points, parse_around, search_around
from foms.services.brain.browse import (
    TableQueryError, parse_table_query, search_grouped, table_page, table_rows, type_map,
)
from foms.services.brain.card import item_card
from foms.services.brain.ontology_view import ontology_erp_type, ontology_summary, ontology_type
from foms.services.brain.quality import quality_counts
from foms.services.brain.read import current_item
from foms.services.brain.release_view import release_diff, release_page
from foms.services.brain.scope import Viewer
from foms.services.brain.table_export import MAX_EXPORT_ROWS, build_csv, export_filename
from foms.services.brain.usage_view import item_usage
from foms.services.datetime_kst import get_today_kst, now_utc_naive
from foms.services.graft_flags import enabled as graft_enabled
from models import SecurityLog

logger = logging.getLogger(__name__)

brain_api_bp = Blueprint("brain_api", __name__, url_prefix="/api/brain")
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


@brain_api_bp.route("/search", methods=["GET"])
def brain_search() -> tuple[Any, int]:
    """찾기(화면 1) — 유형별 묶음."""
    query = request.args.get("q", "")
    return _read(lambda db, viewer: search_grouped(db, viewer, query, today=get_today_kst()))


@brain_api_bp.route("/table", methods=["GET"])
def brain_table() -> tuple[Any, int]:
    """지식 표(화면 2) — 목록 밖 고르기 값은 400."""
    try:
        query = parse_table_query(request.args)
    except TableQueryError:
        viewer, denied = _viewer()  # 권한 없는 사람에게는 400 대신 404 · 401 그대로
        return denied if denied else _fail(400, BAD_QUERY)
    return _read(lambda db, viewer: table_page(db, viewer, query, today=get_today_kst()))


@brain_api_bp.route("/table/export.csv", methods=["GET"])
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


@brain_api_bp.route("/items/<path:key>", methods=["GET"])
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


@brain_api_bp.route("/items/<path:key>/usage", methods=["GET"])
def brain_item_usage(key: str) -> tuple[Any, int]:
    """지식 카드 '쓰인 곳'(설계서 2026-11-14-foms-graft 3.8) — ERP 읽기 스위치가 꺼진 사람에게는 지금 길(카드) 그대로."""
    if not _erp_on():
        return brain_item(f"{key}/usage")
    return _read(lambda db, viewer: _usage_or_card(db, viewer, key))


@brain_api_bp.route("/type-map", methods=["GET"])
def brain_type_map() -> tuple[Any, int]:
    """유형 지도(화면 7)."""
    return _read(type_map)


@brain_api_bp.route("/releases", methods=["GET"])
def brain_releases() -> tuple[Any, int]:
    """판 목록(화면 6)."""
    page = request.args.get("page", type=int) or 1
    return _read(lambda db, viewer: release_page(db, viewer, page=page))


@brain_api_bp.route("/releases/<int:number>", methods=["GET"])
def brain_release_diff(number: int) -> tuple[Any, int]:
    """판 차이 요약(화면 6) — 볼 수 있는 바뀜이 없으면 404."""
    return _read(lambda db, viewer: release_diff(db, viewer, number))


@brain_api_bp.route("/around", methods=["GET"])
def brain_around() -> tuple[Any, int]:
    """이웃 찾기(화면 9 · 뇌 보기) — 꼴 밖 물음은 400(권한 없는 사람에게는 404 · 401 그대로)."""
    try:
        query = parse_around(request.args)
    except AroundQueryError:
        viewer, denied = _viewer()
        return denied if denied else _fail(400, BAD_QUERY)
    return _read(lambda db, viewer: search_around(db, viewer, query, today=get_today_kst()))


@brain_api_bp.route("/points", methods=["GET"])
def brain_points_api() -> tuple[Any, int]:
    """뇌 보기 바탕 점 — 볼 수 있는 · 유효 기간 안 항목만."""
    return _read(lambda db, viewer: brain_points(db, viewer, today=get_today_kst()))


@brain_api_bp.route("/quality", methods=["GET"])
def brain_quality() -> tuple[Any, int]:
    """연결 개수 규칙 품질 수 — 볼 수 있는 것만 센다. 관리자만 — 팀장은 404(설계서 2026-12-14-brain-quality-admin-only)."""
    return _read(lambda db, viewer: quality_counts(db, viewer, today=get_today_kst()) if viewer.is_admin else None)


@brain_api_bp.route("/ontology", methods=["GET"])
def brain_ontology() -> tuple[Any, int]:
    """온톨로지 탭 왼쪽 목록 — 수는 볼 수 있는 것만. ERP 읽기가 켜진 사람에게만 ``erp`` 칸."""
    erp = _erp_on()
    return _read(lambda db, viewer: ontology_summary(db, viewer, today=get_today_kst(), erp=erp, exam=cq_exam(db)))


@brain_api_bp.route("/ontology/erp/<kind>", methods=["GET"])
def brain_ontology_erp(kind: str) -> tuple[Any, int]:
    """ERP 물건 종류 상세 — 모르는 종류는 404. ERP 읽기가 꺼진 사람에게는 없는 주소와 같은 답(지금 그대로)."""
    if getattr(g, "current_user", None) is not None and not _erp_on():
        abort(404)
    return _read(lambda db, viewer: ontology_erp_type(kind[:40]))


@brain_api_bp.route("/ontology/types/<item_type>", methods=["GET"])
def brain_ontology_type(item_type: str) -> tuple[Any, int]:
    """온톨로지 탭 오른쪽 상세 — 모르는 종류는 404."""
    return _read(lambda db, viewer: ontology_type(db, viewer, item_type[:40], today=get_today_kst()))
