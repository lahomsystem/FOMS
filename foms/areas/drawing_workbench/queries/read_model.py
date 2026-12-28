"""작업판 목록에 올릴 주문을 DB 에서 고른다."""

from __future__ import annotations

import logging
from typing import Any

from sqlalchemy import and_, exists, func, or_

from foms.areas.drawing_as.service.drawing import AS_DRAWING_STATUS_KEY
from foms.areas.drawing_as.service.drawing import OPEN_STATUSES as AS_DRAWING_OPEN_STATUSES
from foms.areas.drawing_base.service.factory import DRAWING_FIX_KEY
from foms.services.orders.order_mutation_policy import normalize_team
from foms.services.production.ship_dates import window_condition
from models import Order, OrderConstructionAttempt

logger = logging.getLogger(__name__)

# 한 번에 읽는 주문 수의 위쪽 한계. 도면 목록이 이만큼 되면 무언가 잘못된 것이다.
DRAWING_WORKBENCH_SEED_CAP = 1000

# workflow.stage 미러 컬럼(erp_stage_code)의 도면 단계 표기 — 코드/한글 라벨 양쪽.
DRAWING_STAGE_CODES = ('DRAWING', '도면')

# 도면 단계를 지난 뒤 새 도면이 와서 영업 고객컨펌 완료를 기다리는(TRANSFERRED) 단계 — 코드/한글.
# 생산 단계에 다시 보낸 도면은 [제작 시작]을 막는데, 목록에서 빠지면 영업이 확정할
# 곳을 못 찾는다. 시공이 지난 옛 주문은 넣지 않는다.
POST_DRAWING_RECEIPT_STAGE_CODES = ('CONFIRM', '고객컨펌', 'PRODUCTION', '생산')

# 고객컨펌 단계 — 코드/한글(생산 넘김 배지 모집단).
CONFIRM_STAGE_CODES = ('CONFIRM', '고객컨펌')

# 시공이 끝난 단계(완료 주문 AS 도면) — 코드/한글.
# 검색어가 있을 때만 이 단계 주문을 모집단에 더한다(AS 도면 시작할 주문 찾기). 평소 목록은 그대로다.
AS_DRAWING_STAGE_CODES = ('CS', 'COMPLETED', '완료')


def _drawing_status_exprs() -> tuple[Any, Any]:
    """행 판정이 읽는 두 키(``sd['drawing']['status']`` / ``sd['drawing_status']``) 식.

    Returns:
        (중첩 키 식, flat 키 식). 각각을 **단순 동등 비교**로만 쓴다 — coalesce 로 합치면
        부분 인덱스 predicate 와 식이 어긋나 Seq Scan 으로 추락하기 쉽다.
    """
    return (
        Order.structured_data[('drawing', 'status')].as_string(),
        Order.structured_data['drawing_status'].as_string(),
    )


def count_confirmed_drawing_orders(base_query: Any) -> int:
    """수령확정(``CONFIRMED``) 도면 주문 수를 base scope 안에서 센다.

    기본 목록은 노이즈를 줄이려고 컨펌 주문을 모집단에서 뺀다(``include_confirmed=False``).
    그러면 화면 행만으로 세는 '완료' 타일이 **항상 0** 이 되어, 도면팀 입장에서는 수령확정한
    주문이 화면에서 통째로 사라진 것처럼 보인다. 타일 숫자는 목록 필터와 무관한 전체 큐
    기준이므로 여기서 따로 센다.

    Args:
        base_query: 목록과 같은 base scope(active·ERP·mine) 가 적용된 ``Order`` 쿼리.

    Returns:
        컨펌 상태 주문 수. 목록 행 판정(``effective_drawing_status``)과 같은 순서로 읽는다 —
        최상위 ``drawing_status`` 가 있으면 그 값, 비었을 때만 중첩 ``drawing.status``.
        두 키 중 하나라도 ``CONFIRMED`` 면 세던 옛 식은 최상위가 ``RETURNED`` 인데 중첩이
        ``CONFIRMED`` 로 남은 주문을 수정요청과 완료 양쪽에 이중으로 셌다.
    """
    nested, flat = _drawing_status_exprs()
    return base_query.filter(
        or_(
            flat == 'CONFIRMED',
            and_(or_(flat.is_(None), flat == ''), nested == 'CONFIRMED'),
        )
    ).count()


def later_stage_conditions(nested: Any, flat: Any, *, include_confirmed: bool) -> list[Any]:
    """도면 단계를 지난 주문 가운데 도면팀 할 일이 남은 것을 고르는 조건들.

    단계는 색인이 있는 미러 컬럼으로 먼저 좁힌다.
    """
    as_statuses = list(AS_DRAWING_OPEN_STATUSES) + (['CONFIRMED'] if include_confirmed else [])
    return [
        # 다시 보낸 도면을 영업이 아직 받지 않은 주문.
        and_(
            Order.erp_stage_code.in_(POST_DRAWING_RECEIPT_STAGE_CODES),
            or_(nested == 'TRANSFERRED', flat == 'TRANSFERRED'),
        ),
        # 고객컨펌 단계의 확정 주문. 최종 도면을 올리고 생산으로 넘길 일이 남았다(협력사 거르기는 줄 판정이 한다).
        and_(
            Order.erp_stage_code.in_(CONFIRM_STAGE_CODES),
            or_(nested == 'CONFIRMED', flat == 'CONFIRMED'),
        ),
        # 완료 주문의 AS 도면 차수. 차수는 늘 AS 접수에 묶이므로 AS 상태의 부분 색인으로 먼저 좁힌다.
        and_(
            Order.as_axis_status.isnot(None),
            Order.structured_data[AS_DRAWING_STATUS_KEY].as_string().in_(as_statuses),
        ),
    ]


def build_drawing_queue_filter(*, include_confirmed: bool = False, as_search_clause: Any = None) -> Any:
    """도면 작업실 목록에 들 수 있는 주문을 넉넉히 고르는 조건. 정확한 판정은 줄 거르기가 한다.

    도면 전달과 수령 확정은 단계를 바꾸지 않는다. 그래서 수정 요청(RETURNED)을 단계로 대신하면, 도면 단계를 지난 주문에
    들어온 수정 요청이 목록에서 사라진다. 상태 두 칸을 ``or`` 로 함께 보는 것도 빠뜨리지 않기 위해서다.

    Args:
        include_confirmed: 수령 확정한 주문도 넣을지(``?include_confirmed=1``).
        as_search_clause: 검색어 조건. 있으면 시공이 끝난 주문 가운데 검색에 맞는 것을 더한다.

    Returns:
        도면 단계 · 수정 요청 · 단계가 지난 할 일을 ``or`` 로 묶은 조건.
    """
    nested, flat = _drawing_status_exprs()
    conditions = [
        # 미러 컬럼이 어긋나도 원본으로 잡히도록 단계 두 칸을 함께 본다. 하나만 보면 어긋난 주문이 목록에서 사라진다.
        Order.erp_stage_code.in_(DRAWING_STAGE_CODES),
        Order.structured_data[('workflow', 'stage')].as_string().in_(DRAWING_STAGE_CODES),
    ]
    for status in ['RETURNED'] + (['CONFIRMED'] if include_confirmed else []):
        conditions.append(nested == status)
        conditions.append(flat == status)
    conditions.extend(later_stage_conditions(nested, flat, include_confirmed=include_confirmed))
    if as_search_clause is not None:
        conditions.append(and_(Order.erp_stage_code.in_(AS_DRAWING_STAGE_CODES), as_search_clause))
    return or_(*conditions)


def sees_unassigned_in_mine(user: Any) -> bool:
    """'내 것만'을 켜도 도면 담당이 없는 주문까지 봐야 하는 사람인지. 담당을 정하는 도면팀이 그렇다."""
    return bool(user) and user.role != 'ADMIN' and normalize_team(user.team) == 'DRAWING'


def is_unassigned_for(user: Any, document: Any, assignee_ids: Any) -> bool:
    """도면 담당이 없어서 이 사람의 '내 것만'에 드는 주문인지."""
    return not assignee_ids and not document.get('drawing_assignees') and sees_unassigned_in_mine(user)


def unassigned_queue_filter():
    """도면 담당을 아직 안 정한 도면 작업실 주문(SQL)."""
    paths = (('assignments', 'drawing_assignee_user_ids'), ('assignments', 'drawing_assignees'), ('drawing_assignees',))
    values = [Order.structured_data[path].as_string() for path in paths]
    return and_(build_drawing_queue_filter(), *[or_(value.is_(None), value.in_(('', '[]'))) for value in values])


def with_unassigned(user: Any, mine_clause: Any | None) -> Any | None:
    """'내 것만' 조건(SQL)에 담당이 없는 주문을 더한다. 도면팀이 아니거나 조건이 없으면 그대로 돌려준다."""
    if mine_clause is None or not sees_unassigned_in_mine(user):
        return mine_clause
    return or_(mine_clause, unassigned_queue_filter())


def fetch_drawing_seed_order_ids(
    orders_query: Any,
    *,
    cap: int = DRAWING_WORKBENCH_SEED_CAP,
    include_confirmed: bool = False,
    as_search_clause: Any = None,
) -> list[int]:
    """도면 모집단으로 선스코프한 뒤 접수순으로 cap 까지 뽑는다.

    Args:
        orders_query: active/ERP/mine 스코프가 적용된 ``Order`` 쿼리.
        cap: 폭주 가드 상한(모집단 선스코프 후 적용).
        include_confirmed: 컨펌 주문 포함 여부.
        as_search_clause: 검색어 SQL 술어(:func:`build_drawing_queue_filter`).

    Returns:
        접수 최신순 주문 id 목록.
    """
    rows = (
        orders_query.filter(build_drawing_queue_filter(
            include_confirmed=include_confirmed, as_search_clause=as_search_clause))
        .order_by(Order.created_at.desc())
        .with_entities(Order.id)
        .limit(cap)
        .all()
    )
    ids = [int(row[0]) for row in rows]
    if len(ids) >= cap:
        # 한계에 닿으면 목록에서 주문이 빠질 수 있으니 기록을 남긴다.
        logger.warning(
            "drawing workbench seed cap reached (cap=%s, include_confirmed=%s) — 목록 누락 가능",
            cap,
            include_confirmed,
        )
    return ids


# --------------------------------------------------------------------------- #
# '생산 중' 칸
# --------------------------------------------------------------------------- #
#: 생산 단계 · 시공 단계 미러 컬럼 값(코드/한글). 모집단 = 생산 전부 + 시공일이 오늘(KST)이거나 뒤이고 시공 방문이 안 열린 시공 대기.
PRODUCTION_TAB_STAGE_CODES = ('PRODUCTION', '생산')
CONSTRUCTION_WAIT_STAGE_CODES = ('CONSTRUCTION', '시공')

#: 나머지(요청 · 고치는 중이 아닌) 주문 상한 — 요청 · 고치는 중 주문은 상한 없이 먼저 모두 든다(잘리지 않음).
PRODUCTION_TAB_CAP = 1000


def build_production_tab_filter(today: str) -> Any:
    """'생산 중' 칸 모집단 술어(SQL) — 생산 단계 전부 ∪ (시공 단계 ∧ 시공일 ≥ 오늘 ∧ 열린 시공 방문 없음).

    단계는 색인 있는 미러 컬럼(``erp_stage_code``), 시공일은 미러 컬럼(``erp_construction_date`` — 'YYYY-MM-DD' 글이라 글 비교가
    날짜 비교와 같다), 시공 시작은 ``order_construction_attempts.is_current`` 줄(부분 유일 색인 — 주문당 0/1). 시공일이 지난 것 ·
    시공을 시작한 것은 빠진다(검색으로 찾는다). PostgreSQL · SQLite 모두 같은 SQL(JSON 연산 없음).

    Args:
        today: 오늘(KST) 'YYYY-MM-DD'.
    """
    started = exists().where(and_(OrderConstructionAttempt.order_id == Order.id, OrderConstructionAttempt.is_current.is_(True)))
    return or_(
        Order.erp_stage_code.in_(PRODUCTION_TAB_STAGE_CODES),
        and_(Order.erp_stage_code.in_(CONSTRUCTION_WAIT_STAGE_CODES), Order.erp_construction_date >= today, ~started),
    )


def _production_flagged_filter() -> Any:
    """요청 · 고치는 중 후보(상위집합) — 영업 수정 요청(RETURNED, 두 상태 키) 또는 ``drawing_fix`` 칸이 있는 주문.

    ``drawing_fix`` 는 풀린 뒤에도 ``log`` 로 남으므로 상위집합이다 — 열린 요청 · 고치는 중인지는 행 판정(파이썬)이 가른다.
    JSONB ``?`` 대신 ``->>`` 의 NULL 여부로 본다(SQLite 시험 · PostgreSQL 운영 같은 뜻). 단계 술어가 색인으로 먼저 좁힌다.
    """
    nested, flat = _drawing_status_exprs()
    return or_(nested == 'RETURNED', flat == 'RETURNED', Order.structured_data[DRAWING_FIX_KEY].as_string().isnot(None))


def fetch_production_tab_order_ids(orders_query: Any, *, today: str, cap: int = PRODUCTION_TAB_CAP) -> dict[str, Any]:
    """'생산 중' 칸 주문 id — SQL 두 번(① 요청 · 고치는 중 후보 전부 ② 나머지 시공일 순 ``cap`` 건). 캡에 닿으면 경고 로그 + 수 한 번 더.

    Args:
        orders_query: active/ERP/mine/협력사 스코프가 적용된 ``Order`` 쿼리.
        today: 오늘(KST) 'YYYY-MM-DD'.
        cap: ② 상한.

    Returns:
        ``{"order_ids": [...], "hidden": N}`` — ① 다음 ② (겹치면 한 번), ``hidden`` = 캡 때문에 안 보이는 주문 수(캡에 안 닿으면 0).
    """
    population = build_production_tab_filter(today)
    flagged = [int(row[0]) for row in orders_query.filter(population, _production_flagged_filter())
               .with_entities(Order.id).order_by(Order.id).all()]
    rest = [int(row[0]) for row in orders_query.filter(population).with_entities(Order.id)
            .order_by(Order.erp_construction_date.is_(None), Order.erp_construction_date, Order.id).limit(cap).all()]
    ids = list(dict.fromkeys(flagged + rest))
    hidden = 0
    if len(rest) >= cap:
        hidden = max(0, int(orders_query.filter(population).count()) - len(ids))
        logger.warning("drawing workbench production tab cap reached (cap=%s, hidden=%s) — 목록 아래 안내", cap, hidden)
    return {"order_ids": ids, "hidden": hidden}


def production_tab_count_column(orders_query: Any, *, today: str) -> Any:
    """'생산 중' 칸 숫자 식 — 모집단 수 스칼라 하위 질의(바깥과 묶지 않는다, ``orders_query`` 범위 = 내 것만 · 협력사 거르개)."""
    return (orders_query.filter(build_production_tab_filter(today)).with_entities(func.count(Order.id))
            .statement.correlate(None).scalar_subquery())


def hydrate_with_production_count(orders_query: Any, order_ids: list[int], *, today: str) -> tuple[list[Order], int]:
    """하이드레이트 + '생산 중' 칸 숫자를 **한 문장**으로(캐시 밖).

    칸 숫자는 5분 캐시(seed 블롭)에 두지 않는다 — 생산 · 시공 단계 쓰기(제작 완료 · 시공 시작 · 시공일 · [수정 시작] 등)는
    도면 캐시 갈래를 지우지 않아 숫자가 낡고 줄 수와 어긋났다. 하이드레이트 문장에 스칼라 하위 질의로 실어 요청마다 새
    값이면서 쿼리 수는 그대로다. 줄이 하나도 없으면(빈 큐) 숫자만 한 번 센다.

    Returns:
        ``(주문 목록 — order_ids 순서, 모집단 수)``.
    """
    count_col = production_tab_count_column(orders_query, today=today)
    rows = orders_query.filter(Order.id.in_(order_ids)).add_columns(count_col).all() if order_ids else []
    if not rows:
        return [], int(orders_query.session.query(count_col).scalar() or 0)
    by_id = {int(order.id): order for order, _count in rows}
    return [by_id[i] for i in order_ids if i in by_id], int(rows[0][1] or 0)


# --------------------------------------------------------------------------- #
# 새 판 '생산 넘어감' 칸
# --------------------------------------------------------------------------- #
#: 판이 싣는 '생산 넘어감' 주문 상한 — 출고일 창 후보로 좁힌 뒤의 폭주 가드(닿으면 경고 로그).
BOARD_PRODUCTION_CAP = 300

#: 출고일 계산(``ship_dates.ship_fields``)이 읽는 ``structured_data`` 칸 — 시공일 전부(``all_construction_dates``:
#: ``schedule`` · 제품 목록 ``items``/``products``/``product_items``)와 협력사 희망일(``wish_day_request``: ``partner_intake``,
#: 우리 시공일 여부는 ``schedule``). 주문 전체를 읽지 않고 이 칸만 읽는다.
SHIP_SD_KEYS = ("schedule", "items", "products", "product_items", "partner_intake")


def fetch_board_production_rows(
    orders_query: Any, *, today: str, start: str, end: str, cap: int = BOARD_PRODUCTION_CAP,
) -> list[dict[str, Any]]:
    """'생산 중' 칸과 같은 모집단(:func:`build_production_tab_filter`) 가운데 출고일이 ``start``~``end`` 일 수 있는 주문 — SQL 한 번.

    후보는 생산 탭 · 도면 마감 알림과 같은 술어(``ship_dates.window_condition`` — 납작 시공일 · 일정 표 시공일 · 지방 상차
    예정일 · 시공일 없는 협력사 주문)로 넉넉히 고른다. 정확한 날은 판 줄(``workbench_board.production_board_row``)이 다시 센다.
    주문 전체를 하이드레이트하지 않고 판 카드 · 출고일 계산에 쓰는 칸만 읽는다(미러 칸 · ``parties`` · ``drawing_assignees`` ·
    :data:`SHIP_SD_KEYS`).

    Args:
        orders_query: active/ERP/mine/협력사 스코프가 적용된 ``Order`` 쿼리.
        today: 오늘(KST) 'YYYY-MM-DD' — 모집단 술어용.
        start: 출고일 창 시작 'YYYY-MM-DD'(포함).
        end: 출고일 창 끝 'YYYY-MM-DD'(포함).
        cap: 상한.

    Returns:
        납작 시공일 · id 순 ``{id, customer_name, stage, stage_updated_at, parties, drawing_assignees, is_regional,
        loading_date, partner_org_id, sd}`` 목록 — ``sd`` 는 :data:`SHIP_SD_KEYS` 가운데 값이 있는 칸만 담은 dict.
    """
    rows = (
        orders_query.filter(build_production_tab_filter(today), window_condition(start, end))
        .with_entities(Order.id, Order.customer_name, Order.erp_stage_code, Order.erp_stage_updated_at,
                       Order.structured_data['parties'], Order.structured_data['drawing_assignees'],
                       Order.is_regional, Order.shipping_scheduled_date, Order.partner_org_id,
                       *(Order.structured_data[key] for key in SHIP_SD_KEYS))
        .order_by(Order.erp_construction_date, Order.id)
        .limit(cap)
        .all()
    )
    if len(rows) >= cap:
        logger.warning("drawing board b4 production rows cap reached (cap=%s, %s~%s) — 판 누락 가능", cap, start, end)
    keys = ("id", "customer_name", "stage", "stage_updated_at", "parties", "drawing_assignees", "is_regional",
            "loading_date", "partner_org_id")
    out = []
    for row in rows:
        item = dict(zip(keys, row[:len(keys)]))
        item["sd"] = {key: value for key, value in zip(SHIP_SD_KEYS, row[len(keys):]) if value is not None}
        out.append(item)
    return out
