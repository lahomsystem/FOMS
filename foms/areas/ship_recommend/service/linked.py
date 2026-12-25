"""추천 줄에 붙은 상태와 AS 이력을 채운다."""

from __future__ import annotations

from typing import Any, Callable

from foms.areas.ship_recommend.queries.orders import _load_orders_map, _worker_name_map
from foms.areas.ship_recommend.service.nearby_items import (
    get_order_display_customer_name,
)
from foms.services.orders.as_log import build_as_timeline_view
from models import Order


def _render_asrec_timelines(db, as_order_ids: list[int], render: Callable[..., str]) -> dict[int, str]:
    """추천된 AS 의 이력을 한꺼번에 그린다.

    같은 AS 가 여러 출고 줄에 나와도 한 번만 읽고 한 번만 그린다. 지운 주문은 결과에서 빠진다.

    Args:
        db: 세션.
        as_order_ids: AS 주문 번호. 겹쳐도 된다.
        render: 틀 이름과 값을 받아 HTML 을 주는 함수.
    """
    uniq = sorted({int(aid) for aid in as_order_ids})
    if not uniq:
        return {}
    as_orders = _load_orders_map(db, uniq)  # 몇 건이든 한 번에 읽는다.
    html_by_id: dict[int, str] = {}
    for aid in uniq:
        order = as_orders.get(aid)
        if order is None:
            continue
        sd = order.structured_data if isinstance(order.structured_data, dict) else {}
        html_by_id[aid] = render(
            "shipment/partials/asrec_timeline_partial.html",
            order_id=aid,
            view=build_as_timeline_view(sd, recent_limit=8),
        )
    return html_by_id


def _enrich_recommendations(
    targets_payload: list[dict[str, Any]],
    link_as_to_shipment: dict[int, int],
    *,
    db=None,
    render: Callable[..., str] | None = None,
) -> None:
    """추천 줄에 연결 상태와 AS 이력을 채운다. 받은 목록을 그 자리에서 고친다.

    이력은 저장해 둔 추천에서 꺼내지 않고 여기서 읽는다. 그래서 늘 지금 값이고, 실제로 추천된 AS 만
    읽는다. 옛 본문 칸(``as_content_html`` · ``as_content_text``)은 이력에 이미 들어 있어 답에서 뺀다.

    Args:
        targets_payload: 출고 줄 목록. 줄마다 ``recommendations`` 가 있다.
        link_as_to_shipment: AS 주문 번호로 그 AS 가 붙은 출고 주문 번호를 찾는 표.
        db: 이력을 읽을 세션. ``render`` 가 있을 때만 쓴다.
        render: AS 이력을 그리는 함수. 없으면 이력을 읽지도 그리지도 않는다.
    """
    timelines: dict[int, str] = {}
    if render is not None and db is not None:
        timelines = _render_asrec_timelines(
            db,
            [
                int(rec["as_order_id"])
                for tgt in targets_payload
                for rec in (tgt.get("recommendations") or [])
            ],
            render,
        )
    for tgt in targets_payload:
        sid = int(tgt["order_id"])
        for rec in tgt.get("recommendations") or []:
            aid = int(rec["as_order_id"])
            linked = link_as_to_shipment.get(aid)
            rec["linked_from_shipment_order_id"] = (
                linked if linked is not None and linked != sid else None
            )
            rec["can_cancel_link"] = bool(linked is not None and linked == sid)
            if render is not None:
                rec["as_timeline_html"] = timelines.get(aid, "")
            rec.pop("as_content_html", None)
            rec.pop("as_content_text", None)


def _worker_names(name_by_id: dict[int, str], worker_ids: list) -> list[str]:
    """작업자 번호를 차례대로 이름으로 바꾼다. 없는 번호는 뺀다."""
    ids = [int(w) for w in worker_ids if w is not None]
    return [name_by_id[i] for i in ids if i in name_by_id]


def _linked_snapshots(ship: Order | None) -> list[dict[str, Any]]:
    """출고 주문에 적힌 AS 연결 기록. AS 주문 번호가 없는 기록은 뺀다."""
    sd = ship.structured_data if ship and isinstance(ship.structured_data, dict) else {}
    return [
        rec for rec in ((sd.get("shipment") or {}).get("recommendations") or [])
        if isinstance(rec, dict) and rec.get("as_order_id") is not None
    ]


def _linked_row(rec: dict[str, Any], as_order: Order, name_by_id: dict[int, str]) -> dict[str, Any]:
    """출고 줄에 이미 붙은 AS 한 줄."""
    return {
        "as_order_id": int(rec["as_order_id"]),
        "customer_name": get_order_display_customer_name(as_order),
        "as_info_id": rec.get("as_cycle_id"),
        "applied_date": str(rec.get("applied_visit_date") or ""),
        "applied_workers": _worker_names(name_by_id, rec.get("applied_crew_ids") or []),
        "can_cancel_link": True,
    }


def _build_linked_schedules_for_targets(
    db,
    shipment_ids: list[int],
    link_map: dict[int, int],
) -> dict[int, list[dict[str, Any]]]:
    """출고 주문마다 이미 붙은 AS 목록. 출고 주문에 적힌 연결 기록에서 만든다.

    Args:
        db: 세션.
        shipment_ids: 출고 주문 번호.
        link_map: 쓰지 않는다. 옛 코드와 부르는 꼴을 맞추려고 둔다.
    """
    ships = _load_orders_map(db, shipment_ids)
    snapshots = {sid: _linked_snapshots(ships.get(sid)) for sid in shipment_ids}
    every = [rec for recs in snapshots.values() for rec in recs]
    as_orders = _load_orders_map(db, [int(rec["as_order_id"]) for rec in every])
    name_by_id = _worker_name_map(db, [wid for rec in every for wid in (rec.get("applied_crew_ids") or [])])
    return {
        sid: [
            _linked_row(rec, as_orders[int(rec["as_order_id"])], name_by_id)
            for rec in recs
            if int(rec["as_order_id"]) in as_orders
        ]
        for sid, recs in snapshots.items()
    }
