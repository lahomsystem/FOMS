"""출고 일정판에 올릴 주문을 DB 에서 읽는다."""

from sqlalchemy import inspect
from sqlalchemy.orm import load_only
from sqlalchemy.orm.attributes import set_committed_value

from foms.areas.ship_assign.service.order_days import (
    is_as_order,
    shipment_dashboard_order_scope,
)
from foms.services.erp_dashboard_search import erp_order_dashboard_search_predicate
from foms.services.erp_display import _ensure_dict
from foms.services.erp_permissions import is_order_related_to_user
from foms.services.partners.schedule_request import (
    pending_request_orders,
    request_text,
    wish_day_request,
)
from models import Order, OrderScheduleDate

# 출고 목록 행(패널 · 목록 fallback 쿼리 공용)이 읽는 Order 칼럼 — 빠지면 행마다 칼럼 하나씩 지연 로드(N+1)가 난다.
# structured_data 는 64KB JSONB 라 패널에선 빼고 _hydrate_structured_data 로 필요한 행만 배치 주입한다.
# 폰이 98문 · 태블릿 37문이던 원인이었다. 아래 뒤쪽 칼럼을 읽는 곳 —
#   partner_org_id      : 이 라우트 unpaid_order_ids 대상 고르기
#   is_self_measurement : dashboard_main.html 고객 칸 '자가실측' 표시
#   product             : dashboard_main.html · tablet_ship_grid.html 품목 칸, 모바일 큐 product_subtitle 폴백
#   received_date · measurement_completed · lat · lng : 모바일 큐 행 빌더(erp_mobile_order_display.build_mobile_queue_order_row)
#   erp_stage_code      : 줄 종류 판정(schedule_row_kind — AS 상태 주문의 본 흐름이 열렸는가) · 패널 집계
#   is_regional · shipping_scheduled_date : 별도 시공 '지방 상차' 판정(separate_install — 지방 주문 + 상차 예정일)
#                         · 패널 집계 · 줄 판정
_SHIPMENT_ROW_COLUMNS = (
    Order.id, Order.scheduled_date, Order.as_received_date, Order.as_completed_date,
    Order.status, Order.is_erp_order,
    Order.customer_name, Order.manager_name, Order.phone, Order.address,
    Order.measurement_date, Order.mutation_version,
    Order.partner_org_id, Order.is_self_measurement, Order.product,
    Order.received_date, Order.measurement_completed, Order.lat, Order.lng,
    Order.erp_stage_code, Order.is_regional, Order.shipping_scheduled_date,
)


def _shipment_dashboard_order_scope():
    """출고 대시보드 상단 패널·목록에 포함되는 주문 범위."""
    return shipment_dashboard_order_scope()


def _hydrate_structured_data(db, orders: list) -> None:
    """structured_data 미로드 주문들에 배치 1쿼리로 JSONB를 주입한다(N+1·dirty 없음).

    panel_query가 load_only에서 structured_data를 deferred 처리하므로, 실제로
    structured_data가 필요한 부분집합(선택된 rows·집계 miss·mine_only·AS 파생)에만
    이 헬퍼로 채운다. `id IN (...)` 단일 배치 쿼리로 id→structured_data를 얻어
    set_committed_value로 committed(clean) 상태로 주입한다 → flush 시 UPDATE가 남지
    않아 dirty가 아니며 읽기 전용 라우트 계약을 보존한다. 이미 로드된 주문(fallback
    rows_query 경로 등)은 `inspect().unloaded` 검사로 건너뛴다.

    Args:
        db: SQLAlchemy 세션.
        orders: Order 객체 리스트(일부는 structured_data가 deferred 미로드일 수 있음).

    Returns:
        None. 대상 주문의 structured_data 속성을 in-place로 채운다.
    """
    need = [o for o in orders if 'structured_data' in inspect(o).unloaded]
    if not need:
        return
    id_map = dict(
        db.query(Order.id, Order.structured_data)
        .filter(Order.id.in_([o.id for o in need]))
        .all()
    )
    for o in need:
        set_committed_value(o, 'structured_data', id_map.get(o.id))


def _preload_schedule_dates(db, orders: list) -> None:
    """일정 줄이 안 실린 AS 상태 주문에 배치 1쿼리로 일정 줄을 싣는다(N+1 없음).

    줄 종류 판정(``attach_shipment_row_kinds``)은 본 흐름이 열린 AS 주문의 일정 줄을 읽는다. 패널 · 날짜 쿼리는
    일정 줄을 함께 싣지만 협력사 희망일 줄(``_partner_pending_orders``)은 주문만 읽어 와 주문마다 지연 로드가 난다.
    대상이 없으면 쿼리를 쓰지 않는다.
    """
    need = [o for o in orders if is_as_order(o) and 'schedule_dates' in inspect(o).unloaded]
    if not need:
        return

    by_order: dict[int, list] = {}
    for line in db.query(OrderScheduleDate).filter(OrderScheduleDate.order_id.in_([o.id for o in need])).all():
        by_order.setdefault(line.order_id, []).append(line)
    for o in need:
        set_committed_value(o, 'schedule_dates', by_order.get(o.id, []))


def _erp_order_search_filter(query, q):
    """고객·연락처·담당·주소·품목·주문번호·ERP 노출 필드·structured_data 전반."""
    if not q or not q.strip():
        return query
    term = f'%{q.strip()}%'
    return query.filter(
        erp_order_dashboard_search_predicate(
            term,
            include_structured_data_blob=True,
        )
    )


def _partner_pending_orders(scoped_orders_query, dates: list[str], current_user, mine_only: bool) -> list[tuple]:
    """dates 에 희망 시공일이 든 시공일 없는 협력사 주문 (주문, 희망일, 제작 완료 뒤 포함) — 그날 건수 · 자수 · 목록에.

    협력사는 주문 · 실측까지만 하고 시공은 우리가 한다. 내 담당만(mine · 시공팀)이면
    패널과 같은 ``is_order_related_to_user`` 로 거른다. 목록 칸 표시용으로 ``partner_request_text`` 를 붙인다.
    """
    pairs = pending_request_orders(scoped_orders_query, dates)
    if mine_only and current_user:
        pairs = [(o, day) for o, day in pairs if is_order_related_to_user(o, current_user)]
    for order, _day in pairs:
        sd = _ensure_dict(order.structured_data)
        order.partner_request_text = request_text(wish_day_request(sd, order.erp_stage_code or ""))
    return pairs


def construction_orders_on(db, day: str) -> list[Order]:
    """그날 시공 일정이 있는 주문을 주문마다 한 번씩만 읽는다. 자수를 셀 때 쓰는 칼럼만 싣는다."""
    return (
        db.query(Order)
        .filter(Order.active_filter())
        .filter(_shipment_dashboard_order_scope())
        .join(OrderScheduleDate, Order.id == OrderScheduleDate.order_id)
        .filter(
            OrderScheduleDate.kind == 'construction',
            OrderScheduleDate.date == day,
        )
        # 주문 번호로만 겹침을 지워 큰 JSON 을 견주지 않는다. Postgres 는 DISTINCT ON 의 칼럼이 ORDER BY 맨 앞에 와야 한다.
        .order_by(Order.id)
        .distinct(Order.id)
        # scheduled_date 는 자수를 셀 때 시공일을 찾느라 읽는다. 빠지면 주문마다 한 번씩 더 읽는다.
        .options(load_only(Order.id, Order.structured_data, Order.is_erp_order, Order.scheduled_date))
        .all()
    )
