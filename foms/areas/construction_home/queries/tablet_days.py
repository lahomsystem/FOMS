"""태블릿 첫 화면의 날마다 집 수와 그날 주문을 DB 에서 읽는다."""

from __future__ import annotations

from typing import Any, Iterable

from sqlalchemy import case, distinct, exists, func, literal, literal_column, or_, select, union_all

from foms.areas.construction_home.schemas.days import (
    DAY_ROWS_CAP,
    REMAKE_KIND,
    UNDATED_KEY,
    _DayRow,
    _PAIR_JOIN,
    _PAIR_KIND,
    _PAIR_KIND_REMAKE,
    _PAIR_ORDER,
    schedule_kinds,
)
from foms.areas.construction_home.schemas.stages import CONSTRUCTION_ACTIVE_STAGE_CODES
from foms.services.common.partner_order_filter import partner_order_clause
from foms.services.erp_permissions import (
    _current_dialect_name,
    _json_string_token_condition,
    build_mine_sql_filter,
    mine_membership_clause,
)
from foms.services.orders.remake_state import enabled as remake_enabled
from foms.services.partners.schedule_request import REQUEST_DATE_EXPR, partner_request_on
from foms.services.shipment.main_installers import MAIN_INSTALLERS_KEY
from models import Order, OrderScheduleDate

_ONE, _ZERO = literal_column("1"), literal_column("0")


def _day_pairs(days: list[str], *, with_kinds: bool = False) -> Any:
    """그 날들의 (주문, 날짜) 묶음 — 일정 줄을 주문 번호로만 이어 종류 짝을 보고 겹침을 없앤다(주문 조건은 바깥에서).

    쿼리 A · B 가 같은 꼴을 쓴다: 작은 묶음(색인 ``(kind, date, order_id)`` + 주문 번호 색인)을 먼저 만들고 바깥에서
    주문 조건(``scope_conditions``)을 건다 — 계획기가 주문 표 전체 훑기를 고르지 않는다.
    ``with_kinds``(쿼리 B)면 그 (주문, 날짜)에 짝이 맞은 시공 줄 · AS 방문 줄이 있는지도 싣는다(줄 종류의 근거).
    """
    remake = remake_enabled()
    cols = [OrderScheduleDate.order_id.label("oid"), OrderScheduleDate.date.label("day")]
    if with_kinds:
        # 1 · 0 은 글자 그대로 싣는다(바인딩 값으로 두면 CASE 두 갈래가 모두 매개변수라 PG 가 형을 못 정할 수 있다).
        # 재방문 줄(스위치 켜짐)은 그날 시공 줄로 센다 — 처음 시공일과 다른 재방문 날에도 시공 줄로 뜬다.
        cons_kind = OrderScheduleDate.kind.in_(("construction", REMAKE_KIND)) if remake else OrderScheduleDate.kind == "construction"
        cols += [func.max(case((cond, _ONE), else_=_ZERO)).label(label)
                 for cond, label in ((cons_kind, "has_cons"), (OrderScheduleDate.kind == "as_visit", "has_as"))]
        cols.append(_ZERO.label("is_wish"))
    stmt = select(*cols).join(_PAIR_ORDER, _PAIR_JOIN).where(
        OrderScheduleDate.kind.in_(schedule_kinds()), OrderScheduleDate.date.in_(days),
        _PAIR_KIND_REMAKE if remake else _PAIR_KIND)
    stmt = stmt.group_by(OrderScheduleDate.order_id, OrderScheduleDate.date) if with_kinds else stmt.distinct()
    # 협력사 희망일 갈래(출고 탭과 같은 판정 ``partner_request_on``): 우리 시공일 줄이 없는 협력사 주문을 희망일 그 날에 넣는다.
    # 시공 줄이 하나라도 생기면 이 갈래에서 빠지므로 두 갈래가 겹치지 않는다(시공일이 이긴다). 줄 종류는 시공 줄 · 희망 표식 1.
    wish_cols = [Order.id.label("oid"), REQUEST_DATE_EXPR.label("day")]
    if with_kinds:
        wish_cols += [_ONE.label("has_cons"), _ZERO.label("has_as"), _ONE.label("is_wish")]
    wish = select(*wish_cols).where(partner_request_on(days))
    return union_all(stmt, wish).subquery()


def scope_conditions(*, user: Any, mine_only: bool, partner_org: str, worker: str) -> list[Any]:
    """쿼리 A · B 가 함께 쓰는 주문 조건 목록(전부 AND).

    단계는 거르지 않는다 — 출고팀이 시공일을 잡았으면(일정 줄 또는 협력사 희망일) 접수 · 실측 · 도면 · 고객컨펌 ·
    생산 · 시공 · 완료 어느 단계든 그 날에 든다(사장님 2026-12-17). 생산에 아직 안 넘어간 집은 줄에 "도면 대기"로 보인다.
    어느 날 무슨 줄로 드는지는 일정 줄 종류 짝(AS 방문일은 늘, 시공일은 본 흐름이 열렸을 때만)이 정한다.

    Args:
        user: 로그인 사용자(mine 판정용 — 이 함수 안에서만 속성을 읽는다).
        mine_only: 시공팀 · 켜진 프리랜서 · ``?mine=1`` 이면 True(라우트가 정한다).
        partner_org: ``partner_filter_value`` 결과('' = 전부).
        worker: 고른 시공자 이름('' = 전체).
    """
    conds: list[Any] = [
        Order.active_filter(),
        Order.is_erp_order.is_(True),
        partner_order_clause(partner_org),
    ]
    if mine_only:
        mine = build_mine_sql_filter(user) if user is not None else []
        clause = mine_membership_clause(mine, scope_conds=list(conds)) if mine else None
        conds.append(clause if clause is not None else Order.id == -1)
    name = str(worker or "").strip()
    if name:
        dialect = _current_dialect_name()
        # 지금 시공자 칸 또는 본 시공자 칸(AS 접수가 앞 칸을 비워도 본 시공 기사로 고른다 — 설계서 2026-12-15 §2.2).
        conds.append(or_(
            _json_string_token_condition(Order.structured_data["shipment"]["construction_workers"], name, dialect_name=dialect),
            _json_string_token_condition(Order.structured_data["shipment"][MAIN_INSTALLERS_KEY], name, dialect_name=dialect),
        ))
    return conds


def undated_conditions(conds: list[Any]) -> list[Any]:
    """날짜 미정 집(D43 a51) = 첫 화면 조건 + 시공대기 · 시공중 단계 + 시공 일정 줄 없음.

    생산 단계 · 완료 단계 집은 들지 않는다. AS 상태여도 시공 단계면 든다(본 흐름이 열려 있다).
    mine · 협력사 · 사람 칸은 ``conds`` 그대로.
    """
    no_date = ~exists().where(OrderScheduleDate.order_id == Order.id, OrderScheduleDate.kind == "construction")
    return list(conds) + [Order.erp_stage_code.in_(CONSTRUCTION_ACTIVE_STAGE_CODES), no_date]


def count_houses_by_date(db: Any, conds: list[Any], dates: Iterable[str], *, with_undated: bool = False) -> dict[str, int]:
    """쿼리 A — 날짜마다 집 수(주문 단위 — 같은 날 일정 줄이 여럿이거나 시공 · AS 방문 둘 다여도 1).

    ``with_undated`` 면 날짜 미정 집 수를 같은 문장에 UNION ALL 로 붙여 ``UNDATED_KEY`` 열쇠로 돌려준다(쿼리 수 그대로).
    """
    days = sorted(set(dates))
    if not days:
        return {}
    pairs = _day_pairs(days)
    stmt = (
        select(pairs.c.day.label("d"), func.count(distinct(Order.id)).label("n"))
        .select_from(pairs)
        .join(Order, Order.id == pairs.c.oid)
        .where(*conds)
        .group_by(pairs.c.day)
    )
    if with_undated:
        undated = select(literal(UNDATED_KEY).label("d"), func.count(Order.id).label("n")).where(*undated_conditions(conds))
        stmt = union_all(stmt, undated)
    return {str(d): int(n) for d, n in db.execute(stmt).all()}


def fetch_undated_orders(db: Any, conds: list[Any], cap: int | None = None) -> list[Any]:
    """날짜 미정 집 줄(주문 번호 순) — ``cap`` + 1 개까지 받아 넘침을 안다(남은 수는 세지 않는다)."""
    cap = DAY_ROWS_CAP if cap is None else cap
    return db.query(Order).filter(*undated_conditions(conds)).order_by(Order.id.asc()).limit(cap + 1).all()


def fetch_day_orders(db: Any, conds: list[Any], dates: Iterable[str], cap: int | None = None) -> list[_DayRow]:
    """쿼리 B — 날짜들의 그날 줄(주문 · 날짜 · 줄 종류), 날짜 · 주문 번호 순으로 합쳐 ``cap``(기본 ``DAY_ROWS_CAP``) 까지."""
    cap = DAY_ROWS_CAP if cap is None else cap
    days = sorted(set(dates))
    if not days:
        return []
    pairs = _day_pairs(days, with_kinds=True)
    rows = (
        db.query(Order, pairs.c.day, pairs.c.has_cons, pairs.c.has_as, pairs.c.is_wish)
        .join(pairs, pairs.c.oid == Order.id)
        .filter(*conds)
        .order_by(pairs.c.day.asc(), Order.id.asc())
        .limit(cap)
        .all()
    )
    return [_DayRow(order, str(day), has_cons=bool(cons), has_as=bool(as_), is_wish=bool(wish))
            for order, day, cons, as_, wish in rows]
