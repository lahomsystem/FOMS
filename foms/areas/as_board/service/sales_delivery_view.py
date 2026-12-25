"""영업 택배 줄에 보일 값을 만든다."""

from __future__ import annotations

from typing import Any

from foms.areas.as_board.queries.linked_orders import _batch_load_ref_measurement_snapshot
from foms.areas.as_board.service.dates import _md_dow
from foms.areas.as_board.service.link_drift import _freelancer_ref_reader, _ref_label, _short_md
from foms.services.orders.sales_delivery_link import (
    derive_display_state as sd_derive_display_state,
    evaluate_drift as sd_evaluate_drift,
    read_link as sd_read_link,
    read_method as sd_read_method,
)

#: 영업 전달 배정 셀에서 빨강 테두리 + 조치 버튼을 내는 드리프트 상태.
#: 이 축에는 `both_moved` 가 없다 — 전달 건 자체에는 날짜가 없고 기준 실측일만 움직인다.
_SD_DRIFT_WARN_STATES = ("ref_moved", "ref_gone")


def _collect_sales_delivery_ref_ids(rows) -> set[int]:
    """행들의 sales_delivery_link 가 참조하는 기준 실측 주문 id 집합(중복 제거).

    Args:
        rows: structured_data 가 이미 dict 로 정규화된 Order 리스트.

    Returns:
        ref_order_id 집합(링크 없거나 형식이 이상하면 제외).
    """
    ref_ids: set[int] = set()
    for r in rows:
        link = sd_read_link(r.structured_data)
        ref_id = link.get("ref_order_id") if link else None
        if isinstance(ref_id, int):
            ref_ids.add(ref_id)
    return ref_ids


def _sales_delivery_chip(link: dict | None, ref_info: dict[str, Any] | None) -> dict | None:
    """칩 렌더용 축약 링크 dict(표시 파생 필드 포함). 링크가 없으면 None.

    Args:
        link: `sales_delivery_link.read_link` 결과.
        ref_info: `_batch_load_ref_measurement_snapshot` 의 해당 항목(없어도 됨).

    Returns:
        `{ref_order_id, ref_date, ref_date_display, ref_manager, ref_customer_name,
        status, delivered_by, delivered_at}` 또는 None.
    """
    if not link:
        return None
    return {
        "ref_order_id": link.get("ref_order_id"),
        "ref_date": link.get("ref_date"),
        "ref_date_display": _md_dow(link.get("ref_date")),
        "ref_manager": link.get("ref_manager") or "",
        "ref_customer_name": (ref_info or {}).get("customer_name") or "",
        "status": link.get("status"),
        "delivered_by": link.get("delivered_by") or "",
        "delivered_at": link.get("delivered_at") or "",
    }


def _delivery_drift(
    sd: dict | None, link: dict | None, ref_info: dict[str, Any] | None
) -> dict[str, Any]:
    """기준 실측일이 바뀌었는지 가린 결과에 화면에 보일 이름과 날짜를 얹는다.

    Args:
        sd: 주문 문서. 보는 사람에게 배정을 가려야 하면 None.
        link: 배정 링크. 없거나 가려야 하면 None.
        ref_info: 기준 실측 주문의 고객명과 실측일(없어도 됨).

    Returns:
        `sales_delivery_link.evaluate_drift` 결과에 표시 값 다섯을 더한 dict.
    """
    # 기준 주문이 지워졌거나 찾을 수 없으면 실측일이 없는 것으로 본다(ref_gone).
    ref_current = ref_info.get("measurement_date") if ref_info and not ref_info.get("missing") else None
    drift = sd_evaluate_drift(sd, ref_current)
    drift["ref_customer_name"] = (ref_info or {}).get("customer_name") if link else None
    drift["ref_label"] = _ref_label(drift.get("ref_order_id"), drift.get("ref_customer_name"))
    drift["ref_date_md"] = _short_md(drift.get("ref_date"))
    drift["ref_current_date_md"] = _short_md(drift.get("ref_current_date"))
    drift["ref_current_date_display"] = _md_dow(drift.get("ref_current_date"))
    return drift


def _fill_delivery_fields(row: Any, ref_snapshot: dict[int, dict[str, Any]], can_read: Any) -> None:
    """한 줄에 영업 전달 배정 4필드를 단다. ``can_read`` 가 있으면 못 읽는 기준 주문의 배정을 가린다."""
    sd = row.structured_data
    link = sd_read_link(sd)
    hidden = link is not None and can_read is not None and not can_read(link.get("ref_order_id"))
    if hidden:
        link = None
    ref_info = ref_snapshot.get(link.get("ref_order_id")) if link else None
    drift = _delivery_drift(None if hidden else sd, link, ref_info)
    row.sales_delivery_state = sd_derive_display_state(sd)
    row.sales_delivery_link = _sales_delivery_chip(link, ref_info)
    row.sales_delivery_drift = drift
    row.sales_delivery_method = sd_read_method(sd)


def apply_sales_delivery_display_fields(rows, db: Any, *, viewer: Any = None) -> dict[str, int]:
    """행마다 영업 전달 배정 4필드를 부착하고, 요약 pill 집계를 반환한다.

    부착 필드: `sales_delivery_state`(unassigned|assigned|delivered|parcel),
    `sales_delivery_link`(칩용 축약 dict), `sales_delivery_drift`, `sales_delivery_method`.
    집계는 **렌더된 행에서만** 센다 — 탭 카운트 SQL 을 건드리지 않는다(기존 정규식 계약이
    탭 마크업을 고정한다).

    Args:
        rows: structured_data 가 이미 dict 로 정규화된 Order 리스트.
        db: SQLAlchemy 세션.
        viewer: 화면을 보는 사람. 켜진 프리랜서면 못 읽는 기준 실측 주문(다른 주문)의 칸 — 번호 · 고객명 ·
            담당 · 실측일 · 일정 변경 — 을 비운다. 내 AS 건의 배정 상태(배정 · 전달완료 · 택배)는 그대로 둔다.
            그 밖은 거르지 않는다.

    Returns:
        `{"unassigned", "assigned", "delivered", "parcel", "drift"}` 건수 dict.
        `drift` 는 조치가 필요한(ref_moved/ref_gone) 배정 행 수다.
    """
    can_read = _freelancer_ref_reader(viewer)
    ref_ids = _collect_sales_delivery_ref_ids(rows)
    if can_read is not None:
        ref_ids = {ref_id for ref_id in ref_ids if can_read(ref_id)}
    ref_snapshot = _batch_load_ref_measurement_snapshot(ref_ids, db)
    summary = {"unassigned": 0, "assigned": 0, "delivered": 0, "parcel": 0, "drift": 0}
    for r in rows:
        _fill_delivery_fields(r, ref_snapshot, can_read)
        state = r.sales_delivery_state
        if state in summary:
            summary[state] += 1
        if state == "assigned" and r.sales_delivery_drift.get("state") in _SD_DRIFT_WARN_STATES:
            summary["drift"] += 1
    return summary
