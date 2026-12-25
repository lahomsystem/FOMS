"""실측 날짜가 아직 없는 주문을 DB 에서 찾는다."""

from __future__ import annotations

from typing import Any, Iterable

from sqlalchemy import and_, or_
from sqlalchemy.orm import Query, Session, selectinload

from foms.areas.measure.queries.scope import measurement_dashboard_order_clause, only_mine
from foms.services.erp_dashboard_search import erp_measurement_main_search_predicate
from foms.services.erp_policy import STAGE_LABELS
from models import Order

# 모집단을 id 내림차순 keyset 으로 훑을 때의 배치 크기(메모리 평탄화 용도).
MEASUREMENT_UNDATED_SCAN_BATCH = 500

# 폭주 방지용 최후 backstop — 정상 운영에서는 도달하지 않는다.
# **정렬 상한이 아니다**: 모집단 전체를 배치로 다 훑고, 이 값을 넘길 때만 중단하며
# 그 사실을 scan_capped 로 노출한다. 예전처럼 `id DESC LIMIT n` 을 파이썬 판정보다
# 먼저 걸면 상한 예산을 '날짜가 이미 있는' 최신 주문이 다 먹어, 정작 목표 집합인
# 오래 방치된 '실측일 미정' 주문이 통째로 사라진다(캡 먼저 → 필터 나중 함정).
MEASUREMENT_UNDATED_SCAN_LIMIT = 50000

# 파이썬 판정이 끝난 뒤 적용하는 표시 상한.
MEASUREMENT_UNDATED_DISPLAY_CAP = 300

# 실측이 이미 끝났거나 종료된 status (진행 중이면 목록에 남긴다).
# 포함(=목록 대상): RECEIVED / MEASURE / SELF_MEASUREMENT / ON_HOLD / NULL / 미지값
_EXCLUDED_STATUS_VALUES: frozenset[str] = frozenset({
    'DRAWING', 'CONFIRM', 'PRODUCTION', 'CONSTRUCTION', 'CS', 'COMPLETED',
    'MEASURED', 'REGIONAL_MEASURED', 'SELF_MEASURED',
    'SCHEDULED', 'SHIPPED_PENDING',
    'AS', 'AS_RECEIVED', 'AS_COMPLETED', 'DELETED',
})

# erp_stage_code 는 workflow.stage 원문 복사라 코드와 한글 라벨이 섞여 들어온다
# (`erp_sync_columns.py`: `order.erp_stage_code = stage if isinstance(stage, str) else None`).
_EXCLUDED_STAGE_CODES: tuple[str, ...] = (
    'DRAWING', 'CONFIRM', 'PRODUCTION', 'CONSTRUCTION', 'CS', 'COMPLETED',
    'AS', 'AS_RECEIVED', 'AS_COMPLETED',
)

# 한글 라벨은 손으로 적지 않고 STAGE_LABELS 에서 파생한다 — 정책 쪽 라벨이 바뀌면
# 이 목록만 낡아 완료 단계 주문이 '실측일 미정' 목록에 되살아나기 때문.
_EXCLUDED_STAGE_BASE: tuple[str, ...] = _EXCLUDED_STAGE_CODES + tuple(
    STAGE_LABELS[code] for code in _EXCLUDED_STAGE_CODES if code in STAGE_LABELS
)


def _with_json_quoted_variants(values: Iterable[str]) -> list[str]:
    """SQL IN 절용으로 원문과 JSON 따옴표 변형(`"X"`)을 함께 돌려준다.

    `models.py` 의 `dashboard_active_filter` 가 completed_stages 를 두 형태로 넣는 것과
    같은 이유다 — 동기화 경로에 따라 따옴표가 붙은 값이 실데이터에 존재한다.

    파라미터:
        values: 제외 대상 원문 값들.
    반환값:
        중복이 제거된 정렬 리스트.
    """
    variants: set[str] = set()
    for value in values:
        text = str(value)
        variants.add(text)
        variants.add(f'"{text}"')
    return sorted(variants)


EXCLUDED_STAGE_SQL_VALUES: list[str] = _with_json_quoted_variants(_EXCLUDED_STAGE_BASE)


def measurement_undated_clause() -> Any:
    """실측일 미정 목록의 SQL 모집단(상위집합) 조건.

    날짜 축은 절대 건드리지 않는다 — '추후통보' 텍스트 건이 빠지기 때문.
    상태·단계 축만 좁히고, 최종 판정은 파이썬(`is_measurement_undated`)이 한다.

    반환값:
        주문 표 한 곳 안의 SQLAlchemy 불리언 조건(다른 조회가 칸 하나로 함께 물을 수도 있다).
    """
    return and_(
        Order.active_filter(),
        measurement_dashboard_order_clause(),
        # NULL 통과 필수: SQL NOT IN 은 NULL 행을 탈락시킨다.
        or_(
            Order.status.is_(None),
            ~Order.status.in_(_EXCLUDED_STATUS_VALUES),
        ),
        # erp_stage_code 는 비ERP·미동기 주문에서 영원히 NULL 이다.
        or_(
            Order.erp_stage_code.is_(None),
            ~Order.erp_stage_code.in_(EXCLUDED_STAGE_SQL_VALUES),
        ),
    )


def apply_measurement_undated_sql_scope(query: Query) -> Query:
    """실측일 미정 목록의 SQL 모집단(상위집합)을 좁힌다(조건은 :func:`measurement_undated_clause`).

    파라미터:
        query: `db.query(Order)` 기반 쿼리.
    반환값:
        필터가 적용된 쿼리.
    """
    return query.filter(measurement_undated_clause())


def _build_measurement_undated_query(
    db: Session,
    *,
    search_q: str,
    current_user: Any,
    mine_filter_active: bool,
) -> Query:
    """SQL 모집단 쿼리를 조립한다(검색어·mine·selectinload 포함).

    파라미터:
        db: SQLAlchemy 세션.
        search_q: 검색어(빈 문자열이면 미적용).
        current_user: 로그인 사용자.
        mine_filter_active: True 면 내 담당 OR 절을 적용한다.
    반환값:
        정렬·상한이 아직 적용되지 않은 쿼리.
    """
    query = apply_measurement_undated_sql_scope(db.query(Order))

    term = (search_q or '').strip()
    if term:
        query = query.filter(erp_measurement_main_search_predicate(f'%{term}%'))

    query = only_mine(query, current_user, mine_filter_active and current_user)

    # extract_all_measurement_dates 가 schedule_dates 관계를 읽는다 — N+1 방지 필수.
    return query.options(selectinload(Order.schedule_dates))


def read_next_undated(query: Query, before_id: int | None, size: int) -> list[Order]:
    """번호가 큰 주문부터 ``size`` 건씩, ``before_id`` 보다 작은 것만 읽는다."""
    if before_id is not None:
        query = query.filter(Order.id < before_id)
    return query.order_by(Order.id.desc()).limit(size).all()
