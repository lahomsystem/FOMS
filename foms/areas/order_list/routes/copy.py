"""고른 주문을 복사하는 주소."""

from foms.areas.order_list.service.copy_request import copy_orders_response
from foms.core.auth import login_required
from foms.web.auth import role_required


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def copy_orders():
    """선택 주문을 새 주문번호로 복사."""
    return copy_orders_response()
