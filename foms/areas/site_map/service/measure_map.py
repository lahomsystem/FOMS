"""하루치 실측 지도 한 벌을 만든다."""

from foms.areas.site_map.queries.measure_orders import build_measurement_map_query
from foms.areas.site_map.service.geocode_queue import _apply_mine_filter, _enqueue_missing_measurement_geocodes
from foms.areas.site_map.service.snapshot import build_measurement_snapshot
from foms.services.erp_display import self_measurement_four_checks_done


def load_measurement_snapshot(db, req, *, current_user, enqueue):
    """그날 실측할 주문의 목록과 핀. 자가 실측을 모두 마친 주문은 뺀다."""
    orders = build_measurement_map_query(
        db, req.date, req.search, req.manager, req.dashboard, req.limit
    ).all()
    orders = [o for o in orders if not self_measurement_four_checks_done(o)]
    orders = _apply_mine_filter(orders, mine=req.mine, current_user=current_user)
    if enqueue:
        _enqueue_missing_measurement_geocodes(db, orders)
    return build_measurement_snapshot(orders, req.manager)
