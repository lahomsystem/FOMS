"""AS 접수가 바꾼 칸을 변경 기록에 남긴다.

주문을 잠그고 고치는 거래 안에서만 부른다. 밖에서 부르면 같은 요청이 다시 왔거나 저장이 되돌려졌을 때
주문은 그대로인데 변경 기록만 남는다.
"""

from __future__ import annotations

import copy
from typing import Any, Dict

from foms.areas.as_visits.schemas.register import RegisterJob
from foms.areas.as_visits.service.cycle_register import register_workers_plan
from foms.services.erp_utils import ensure_path
from foms.services.orders.order_field_change_writer import record_field_changes
from foms.services.orders.structured_diff import diff_structured
from foms.services.shipment.item_workers import pop_item_workers


def record_changes(job: RegisterJob, before_sd: Dict[str, Any], after_sd: Dict[str, Any]) -> None:
    """두 주문 문서에서 달라진 칸을 적는다. 달라진 것이 없으면 줄을 만들지 않는다.

    어느 칸을 볼지는 ``diff_structured`` 가 정한다. 여기에 칸을 따로 적으면 감사 화면과 말이 달라진다.
    ``max_changes=-1`` 은 개수를 자르지 않는다는 뜻이다. 화면의 40건 제한은 보기 좋으라고 둔 것이다.
    """
    changes = diff_structured(before_sd, after_sd, max_changes=-1).changes
    if not changes:
        return
    record_field_changes(
        job.db, changes, order_id=job.order_id, actor_user_id=job.user_id,
        change_set_id=job.change_set_id,
    )


def expected_after_register(job: RegisterJob, sd: Dict[str, Any]) -> Dict[str, Any]:
    """새 건을 저장한 뒤의 모습을 미리 그린 사본. 견주는 데만 쓰고 저장하지 않는다.

    ``register_as_cycle`` 은 접수 기록을 남긴 뒤에 접수 내용과 시공자 칸을 쓴다. 그래서 지금 문서만 견주면
    접수 내용이 바뀐 것이 보이지 않는다. 진짜 문서에 미리 쓰면 "같은 내용이 이미 있는가" 판정이 무너진다.
    ``register_as_cycle`` 이 스스로 정하는 다른 칸은 그리지 않는다. 규칙을 흉내 내면 그쪽이 바뀌는 날 기록이 틀린다.
    """
    projected = copy.deepcopy(sd)
    shipment = ensure_path(projected, "shipment")
    shipment["as_content"] = job.values.as_content
    planned_workers = register_workers_plan(
        job.order, shipment, keep=job.options.keep_workers, names=job.values.as_worker_names)
    if planned_workers is not None:
        shipment["construction_workers"] = planned_workers
        pop_item_workers(shipment)  # 품목마다 시공자를 나눈 주문은 품목 칸도 같이 비운다
    return projected
