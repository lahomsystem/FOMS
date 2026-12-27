"""바뀐 칸 하나를 앞의 값으로 되돌린다."""

from __future__ import annotations

import copy
from typing import Any

from sqlalchemy.orm.attributes import flag_modified

from foms.areas.order_rules.service.diff_values import get_path
from foms.areas.order_rules.service.field_change_writer import ledger_text, record_field_changes
from foms.areas.order_rules.service.sync_columns import sync_erp_flat_columns
from models import OrderFieldChange

#: 값을 다시 적는 것만으로 되돌려도 다른 값이 어긋나지 않는 경로. 모두 글자 값이다.
#:
#: 뺀 것과 까닭:
#: ``totals.*`` · ``payment.*`` = 계산해 내는 값이거나 따로 확인하는 값, ``parties.*`` = 개인정보,
#: ``site.address_*`` = 전체 주소와 상세 주소를 합쳐 쓰는 규칙이 있음, ``notes`` = 긴 글(대개 잘림),
#: ``items.*`` = 품목 번호가 밀림, ``workflow.stage`` = 단계 이동 규칙과 따라오는 일이 있음,
#: ``flags.urgent`` · ``shipment.as_pending`` = 참/거짓, ``shipment.as_billing`` = 묶음 값.
RESTORABLE_PATHS: frozenset[str] = frozenset({
    "schedule.measurement.date",
    "schedule.measurement.time",
    "schedule.construction.date",
    "schedule.construction.time",
    "schedule.as_visit.date",
    "schedule.as_visit.time",
    "flags.urgent_reason",
    "assignments.owner_team",
    "shipment.sales_delivery",
    "shipment.construction_time",
    "shipment.construction_workers",
    "shipment.trip",
})

#: 바뀐 기록에서 길어서 잘린 값에 붙이는 표시(``structured_diff._clip``).
TRUNCATION_MARK = "…"


class RestoreRejected(Exception):
    """이 바뀐 기록은 안전하게 되돌릴 수 없다.

    Attributes:
        message: 화면에 보일 글.
        status_code: HTTP 상태 번호(자리나 값이 문제면 400, 그 뒤에 또 바뀌었으면 409).
    """

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _is_truncated(value: str | None) -> bool:
    """기록된 값이 길어서 잘렸는지 본다."""
    return isinstance(value, str) and value.endswith(TRUNCATION_MARK)


def write_path(sd: dict[str, Any], path: str, value: str | None) -> None:
    """점 경로에 문자열 값을 쓴다(중간 dict 는 만들어 준다).

    ``value`` 가 ``None`` 이면 빈 문자열을 쓴다 — 키를 지우지 않는 것은 diff 가 ``None``·``''``·
    키 부재를 같은 빈값으로 보기 때문이고, 모양을 흔들지 않는 쪽이 안전하기 때문이다.

    :param sd: 수정할 ``structured_data`` 사본.
    :param path: 점 경로.
    :param value: 쓸 문자열(빈값이면 ``None``).
    """
    parts = path.split(".")
    node: Any = sd
    for part in parts[:-1]:
        nxt = node.get(part)
        if not isinstance(nxt, dict):
            nxt = {}
            node[part] = nxt
        node = nxt
    node[parts[-1]] = "" if value is None else value


def plan_restore(row: OrderFieldChange, sd: dict[str, Any]) -> dict[str, Any]:
    """바뀐 기록 한 줄을 어떻게 되돌릴지 정한다. 저장은 하지 않는다.

    :param row: 되돌릴 바뀐 기록.
    :param sd: 주문의 지금 ``structured_data``.
    :return: ``{'path', 'before', 'after', 'current'}``.
    :raises RestoreRejected: 되돌리면 안 되는 까닭이 하나라도 있을 때.
    """
    path = row.path or ""
    if (row.path_template or path) not in RESTORABLE_PATHS:
        raise RestoreRejected("이 항목은 되돌리기를 지원하지 않습니다.", 400)
    if _is_truncated(row.before_value) or _is_truncated(row.after_value):
        raise RestoreRejected("기록된 값이 잘려 있어 되돌릴 수 없습니다.", 400)

    current = get_path(sd, path)
    if current is not None and not isinstance(current, str):
        raise RestoreRejected("문자열 항목만 되돌릴 수 있습니다.", 400)

    current_text = ledger_text(current, path)
    if current_text != row.after_value:
        raise RestoreRejected(
            "이 변경 이후 값이 또 바뀌어 되돌릴 수 없습니다. 최신 이력에서 다시 시도하세요.",
            409,
        )
    if current_text == row.before_value:
        raise RestoreRejected("이미 그 값입니다.", 409)

    return {
        "path": path,
        "before": row.before_value,
        "after": row.after_value,
        "current": current_text,
    }


def describe_restorability(row: OrderFieldChange, sd: dict[str, Any]) -> dict[str, Any]:
    """화면이 되돌리기 단추를 켤지 끌지 정할 값을 만든다. 예외를 던지지 않는다.

    :param row: 바뀐 기록 한 줄.
    :param sd: 주문의 지금 ``structured_data``.
    :return: ``{'restorable': bool, 'reason': str | None}``.
    """
    try:
        plan_restore(row, sd)
    except RestoreRejected as rejected:
        return {"restorable": False, "reason": rejected.message}
    return {"restorable": True, "reason": None}


def apply_restore(
    session: Any,
    order: Any,
    row: OrderFieldChange,
    *,
    actor_user_id: int,
    change_set_id: str,
) -> dict[str, Any]:
    """잠긴 주문에 되돌리기를 적용한다(주문을 잠그고 고치는 흐름 안에서만 부른다).

    쓰기를 라우트가 아니라 이 파일에 두는 것은, 주문을 고치는 코드를 파일마다 나눠 적어 두는
    검사가 있기 때문이다.

    잠근 뒤 :func:`plan_restore` 를 **다시** 부른다. 기다리는 동안 다른 저장이 같은 칸을 고쳤을
    수 있어, 요청을 받았을 때의 판정만 믿으면 그 고침을 덮어쓰게 된다.

    :param session: 트랜잭션 세션(커밋은 부르는 쪽 몫).
    :param order: ``FOR UPDATE`` 로 잠근 :class:`~models.Order`.
    :param row: 되돌릴 바뀐 기록 한 줄.
    :param actor_user_id: 되돌리는 사람.
    :param change_set_id: 이번 되돌리기의 묶음 id.
    :return: 적용한 안(``plan_restore`` 가 돌려준 값).
    :raises RestoreRejected: 잠근 뒤 다시 판정해 거절됐을 때.
    """
    sd = copy.deepcopy(order.structured_data or {})
    confirmed = plan_restore(row, sd)
    write_path(sd, confirmed["path"], confirmed["before"])
    order.structured_data = sd
    flag_modified(order, "structured_data")
    sync_erp_flat_columns(order, sd)
    # 되돌리기도 바꾼 것이다. 같은 기록에 남겨야 다음 사람이 되짚을 수 있다.
    record_field_changes(
        session,
        [{
            "path": confirmed["path"],
            "before": confirmed["after"],
            "after": confirmed["before"],
            "op": "set" if confirmed["before"] is not None else "clear",
        }],
        order_id=order.id,
        actor_user_id=actor_user_id,
        change_set_id=change_set_id,
    )
    session.flush()
    return confirmed
