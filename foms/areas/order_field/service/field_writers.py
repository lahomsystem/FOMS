"""칸 하나를 고치는 일 한 건과, 칸마다 주문 내용에 값을 적는 법."""

from __future__ import annotations

import dataclasses
from typing import Any, Callable

from foms.areas.order_field.service.field_values import (
    as_date_changed,
    coerce_bool_value,
    ensure_path,
)
from foms.areas.order_rules.service.construction_schedule import move_first_date_for_field
from foms.areas.order_rules.service.display_names import (
    normalize_date_to_yyyymmdd as _normalize_date_to_yyyymmdd,
)
from foms.areas.order_rules.service.manager_names import (
    normalize_manager_party,
    normalize_name_list,
)
from foms.areas.order_rules.service.readers import (
    normalize_construction_workers as _normalize_construction_workers_value,
)
from foms.services.datetime_kst import now_utc_naive
from foms.services.erp_shipment_settings import load_erp_shipment_settings
from foms.services.orders.as_assignees import note_assign_on_change
from foms.services.orders.as_availability import as_availability_label, normalize_as_availability
from foms.services.shipment.item_workers import apply_order_workers, is_split
from foms.services.shipment.main_installers import keep_main_on_change
from foms.services.shipment.separate_install import separate_map
from models import Order

Answer = tuple[dict[str, Any], int]

#: ERP 주문이 아니어도 주문 내용에 적는 칸. 시공자 칸은 ERP 주문일 때만 적는다.
_DOC_FIELDS_ON_ANY_ORDER = ("as_visit_date", "as_visit_availability", "as_pending", "as_blueprint", "sales_delivery")


@dataclasses.dataclass
class FieldEdit:
    """칸 하나를 고치는 일 한 건. 앞 단계가 여기에 적은 것을 뒤 단계가 읽는다.

    Attributes:
        db: 이 요청의 DB 세션.
        order: 고칠 주문.
        user: 고치는 사람.
        user_id: 고치는 사람 번호(요청이 준 그대로).
        username: 고치는 사람 아이디.
        data: 요청 본문.
        field: 고칠 칸 이름.
        value: 넣을 값. 다듬은 값으로 바뀔 수 있고, 답과 감사 줄에는 마지막 값이 나간다.
        status_snapshot: 요청이 들어왔을 때의 상태.
        clean_name: 담당자 이름을 다듬는 함수.
        read_key_header: ``Idempotency-Key`` 머리글을 읽는 함수. 단계를 옮길 때에야 부른다.
        override: 성립한 관리자 뚫기. 없으면 None.
        punched: 이 요청이 뚫고 지나간 문의 이름.
        is_erp: ERP 주문인지.
        ledger_base: 단계를 옮기기 전의 주문 내용(상태 칸일 때만). 바뀐 칸 기록의 기준이다.
        transitioned: 단계 전환 함수가 상태를 이미 옮겼는지.
        as_overlay_kept: 열린 AS 가 있어 상태 칸에 그대로 둔 AS 상태 글. 없으면 빈 글.
        doc: 고치는 중인 주문 내용(``structured_data``).
        doc_before: 고치기 전의 주문 내용.
        doc_changed: 주문 내용을 저장해야 하는지.
        old_value: 고치기 전 칸 값.
        as_event: AS 기록에 한 줄 남길 글. 없으면 빈 글.
        cons_change: 생산팀에 알릴 시공일 바뀜 ``(전, 후)``. 없으면 None.
        alerts: 만들어 둔 알림 ``(도면팀 알림, 새로 만들었는지, 생산팀 알림, 새로 만들었는지)``.
    """

    db: Any
    order: Order
    user: Any
    user_id: Any
    username: Any
    data: Any
    field: Any
    value: Any
    status_snapshot: Any
    clean_name: Callable[[Any], str]
    read_key_header: Callable[[], str | None]
    override: Any = None
    punched: list[str] = dataclasses.field(default_factory=list)
    is_erp: bool = False
    ledger_base: dict[str, Any] | None = None
    transitioned: bool = False
    as_overlay_kept: str = ""
    doc: dict[str, Any] = dataclasses.field(default_factory=dict)
    doc_before: dict[str, Any] = dataclasses.field(default_factory=dict)
    doc_changed: bool = False
    old_value: Any = None
    as_event: str = ""
    cons_change: tuple[Any, Any] | None = None
    alerts: tuple[Any, bool, Any, bool] = (None, False, None, False)


def write_into_doc(edit: FieldEdit) -> Answer | None:
    """칸에 맞는 함수를 골라 주문 내용에 값을 적는다. 값이 틀려 거절하면 ``(본문, 상태 번호)`` 를 준다."""
    if not (edit.is_erp or edit.field in _DOC_FIELDS_ON_ANY_ORDER):
        return None
    writer = _WRITERS.get(edit.field)
    if writer is None:
        return None
    refused = writer(edit)
    if refused is None:
        edit.doc_changed = True
    return refused


def _write_flag(edit: FieldEdit) -> None:
    """출고 묶음의 예 · 아니오 칸(AS 대기 · AS 도면 · 영업 배송)."""
    ensure_path(edit.doc, "shipment")[edit.field] = coerce_bool_value(edit.value)


def _write_workers(edit: FieldEdit) -> None:
    """시공자 칸."""
    doc, user = edit.doc, edit.user
    shipment = ensure_path(doc, "shipment")
    workers = _normalize_construction_workers_value(edit.value)
    # 품목마다 시공자를 나눈 주문이면 출고 저장과 같은 규칙으로 품목 칸에 옮긴다.
    sep = separate_map(load_erp_shipment_settings()) if is_split(doc) else None
    if not apply_order_workers(doc, workers, sep):
        shipment["construction_workers"] = workers
    # AS 를 받은 주문에서 시공자를 바꾸면 바꾸기 전 이름을 본 시공자 칸에 남긴다(아직 비었을 때만).
    keep_main_on_change(edit.doc_before, doc)
    # 열린 AS 차수가 있으면 새 기사 이름을 그 차수 기록에 이어 붙인다.
    note_assign_on_change(
        edit.doc_before, doc, at=now_utc_naive().isoformat(),
        by_id=getattr(user, "id", None), by=str(getattr(user, "name", None) or edit.username or ""),
        via="as_tab")


def _write_manager(edit: FieldEdit) -> None:
    """담당자 칸. "홍길동, 김철수" 처럼 여럿이 오면 첫 사람이 대표다."""
    names = normalize_name_list(edit.value)
    clean_value = edit.clean_name(names[0]) if names else ""
    setattr(edit.order, "manager_name", clean_value)
    parties = ensure_path(edit.doc, "parties")
    manager = ensure_path(parties, "manager")
    manager["name"] = clean_value
    manager["names"] = [clean_value, *names[1:]] if clean_value else []
    normalize_manager_party(edit.doc)


def _write_measure_day(edit: FieldEdit) -> None:
    """실측일 칸."""
    schedule = ensure_path(edit.doc, "schedule")
    measurement = ensure_path(schedule, "measurement")
    measurement["date"] = edit.value


def _write_construction_day(edit: FieldEdit) -> None:
    """시공일 칸. 생산팀에 알릴 바뀜이 있으면 적어 둔다."""
    value = edit.value
    schedule = ensure_path(edit.doc, "schedule")
    construction = ensure_path(schedule, "construction")
    old_cons = ((edit.doc_before.get("schedule") or {}).get("construction") or {}).get("date")
    # 날 하나 옮기기가 켜져 있고 새 값이 날 하나면 칸에 보이는 첫 날만 옮긴다(제품 칸도 함께).
    # 꺼져 있거나 빈 값 · 여러 날이면 통째로 쓴다.
    moved = move_first_date_for_field(edit.doc, value)
    if moved is None:
        construction["date"] = value
    # 시공일이 바뀐 일은 저장 직전에 도는 곳에서 한 번만 남긴다. 여기서는 생산팀 알림에 쓸 값만 챙긴다.
    # 날 하나 옮기기에서 날이 그대로면(빈 글) 알림도 없다.
    if old_cons != value and moved != "":
        edit.cons_change = (moved or old_cons, value)


def _write_as_visit_day(edit: FieldEdit) -> Answer | None:
    """AS 방문일 칸. 날짜 꼴이 틀리면 아무것도 쓰지 않고 거절한다."""
    value = edit.value
    trimmed = str(value or "").strip()
    normalized_visit = _normalize_date_to_yyyymmdd(trimmed) if trimmed else None
    # 틀린 날짜를 지나가게 두면 방문일 칸이 비고, 지울 수 없는 AS 기록에 「방문일 확정: None」 이 남는다.
    if trimmed and not normalized_visit:
        return {"success": False, "message": "방문일 형식이 올바르지 않습니다. (YYYY-MM-DD)"}, 400
    schedule = ensure_path(edit.doc, "schedule")
    as_visit = ensure_path(schedule, "as_visit")
    # 방문일은 표의 칸이 아니라 주문 내용에만 있다. 그래서 전 값은 고치기 전 주문 내용에서 읽는다.
    old_visit = ((edit.doc_before.get("schedule") or {}).get("as_visit") or {}).get("date")
    as_visit["date"] = value
    setattr(edit.order, "as_visit_date", normalized_visit)
    if as_date_changed(old_visit, value):
        edit.as_event = f"방문일 확정: {normalized_visit}" if trimmed else "방문일 취소"
    return None


def _write_as_visit_hours(edit: FieldEdit) -> None:
    """AS 방문 가능시간 칸. 값이 틀리면 ``ValueError`` 가 나고, 부르는 쪽이 되감고 409 로 답한다."""
    normalized_avail = normalize_as_availability(edit.value)
    schedule = ensure_path(edit.doc, "schedule")
    as_visit = ensure_path(schedule, "as_visit")
    old_avail = ((edit.doc_before.get("schedule") or {}).get("as_visit") or {}).get("availability")
    if normalized_avail is None:
        as_visit.pop("availability", None)
    else:
        as_visit["availability"] = normalized_avail
    if (old_avail or None) != normalized_avail:
        edit.as_event = (
            f"가능시간: {as_availability_label(normalized_avail)}" if normalized_avail else "가능시간 초기화"
        )
    # 답과 감사 줄에는 다듬은 값이 나간다.
    edit.value = normalized_avail


_WRITERS: dict[str, Callable[[FieldEdit], Answer | None]] = {
    "as_pending": _write_flag,
    "as_blueprint": _write_flag,
    "sales_delivery": _write_flag,
    "construction_workers": _write_workers,
    "manager_name": _write_manager,
    "measurement_date": _write_measure_day,
    "scheduled_date": _write_construction_day,
    "as_visit_date": _write_as_visit_day,
    "as_visit_availability": _write_as_visit_hours,
}
