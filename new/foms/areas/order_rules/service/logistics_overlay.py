"""출고 상태를 단계 위에 겹쳐 보인다."""

from __future__ import annotations

from typing import Any, Optional

from foms.areas.order_rules.service.cs_complete import close_logistics_on_complete
from foms.areas.order_rules.service.order_flags import is_erp_order_record
from foms.areas.order_rules.service.stage_moves import MAIN_PIPELINE_CODES, normalize_main_stage
from foms.areas.order_rules.service.state_axes import LOGISTICS_VALUES, read_logistics, read_state_axes
from foms.areas.order_rules.service.status_constants import STATUS, is_logistics_board_status

#: 완료된 주문에 물류 값을 찍으려 할 때 돌려주는 오류 코드(409).
ORDER_COMPLETED_CODE = "ORDER_COMPLETED"


def _plain_main_order(order: Any) -> bool:
    """ERP 주문이고 본 단계가 본 흐름 코드이며 보류 · AS · 삭제가 걸리지 않았으면 True."""
    if not is_erp_order_record(order):
        return False
    axes = read_state_axes(order)
    return (
        axes.main in MAIN_PIPELINE_CODES
        and axes.hold == "NONE"
        and axes.as_status == "NONE"
        and axes.deleted == "NONE"
    )


def _logistics_write(order: Any, code: Any) -> bool:
    """쓰려는 값이 물류 값(NONE 제외)이고 주문이 그 축을 정식 절차로 다룰 수 있으면 True."""
    text = str(code or "").strip()
    return text in LOGISTICS_VALUES and text != "NONE" and _plain_main_order(order)


def completed_logistics_block(order: Any, code: Any) -> Optional[dict[str, Any]]:
    """완료된 주문에 물류 값을 다시 찍는 쓰기면 거절 본문을, 아니면 None 을 돌려준다.

    보드가 완료 뒤에 '설치예정'을 다시 찍으면 상태가 물류 값으로 계산돼 완료 탭에서 또 빠진다.
    보류 · AS · 삭제가 걸린 주문은 예전 방식 그대로라 여기 걸리지 않는다.
    """
    if not _logistics_write(order, code) or read_state_axes(order).main != "COMPLETED":
        return None
    label = STATUS.get(str(code).strip(), str(code))
    message = f"이미 완료된 주문입니다. '{label}' 상태로 바꿀 수 없습니다."
    return {"success": False, "code": ORDER_COMPLETED_CODE, "error": message, "message": message}


def should_canonicalize_logistics_status(order: Any, code: Any) -> bool:
    """상태 쓰기를 상태 칸에 바로 쓰지 않고 ``SET_LOGISTICS_STATUS`` 전환으로 보낼지 판정한다.

    ERP 주문 · 물류 값(NONE 제외) · 보류 · AS · 삭제 아님 · 완료 아님(완료는 위에서 막는다).
    체크 해제(MEASURED)도 물류 값이라 전환으로 남는다.
    """
    return _logistics_write(order, code) and read_state_axes(order).main != "COMPLETED"


def close_logistics_before_main(db: Any, order: Any, new_status: Any, *, actor_id: Any) -> bool:
    """본 단계 쓰기 앞에서 남은 물류 표시를 정식 전환으로 NONE 으로 닫는다.

    닫았으면 True. 본 흐름 값이 아닌 쓰기(물류 · AS · 보류 · 삭제 · 완료)와 보류 · AS · 삭제가 걸린
    주문은 건드리지 않는다(완료는 CS 완료 서비스가 이미 닫는다). 호출자 트랜잭션을 공유하고, 전환
    오류는 그대로 던진다 — 부르는 쪽이 되감는다.
    """
    if is_logistics_board_status(new_status) or normalize_main_stage(new_status) not in MAIN_PIPELINE_CODES:
        return False
    if not _plain_main_order(order) or read_logistics(order) == "NONE":
        return False
    close_logistics_on_complete(db, order, actor_id)
    return True
