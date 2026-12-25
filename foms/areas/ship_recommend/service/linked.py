"""추천 줄에 붙은 상태와 AS 이력을 채운다."""

from __future__ import annotations

from typing import Any

from flask import render_template

from foms.areas.ship_recommend.queries.orders import _load_orders_map, _worker_name_map
from foms.areas.ship_recommend.service.nearby_items import (
    get_order_display_customer_name,
)
from foms.services.orders.as_log import build_as_timeline_view


def _render_asrec_timelines(db, as_order_ids: list[int]) -> dict[int, str]:
    """추천된 AS 주문의 읽기 전용 AS 타임라인 HTML을 배치 렌더한다.

    id 를 먼저 중복 제거하므로 같은 AS 가 여러 출고 타깃에 추천되어도 조회는 1회,
    렌더는 id 당 1회다(호출부가 dict 에서 같은 문자열을 재사용한다).

    Args:
        db: DB 세션.
        as_order_ids: 추천에 등장한 AS 주문 id(중복 포함 가능).

    Returns:
        ``{as_order_id: 타임라인 HTML}``. 삭제/미존재 주문은 키가 없다.
    """
    uniq = sorted({int(aid) for aid in as_order_ids})
    if not uniq:
        return {}
    as_orders = _load_orders_map(db, uniq)  # 배치 1회 (Order.id.in_ + active_filter)
    html_by_id: dict[int, str] = {}
    for aid in uniq:
        order = as_orders.get(aid)
        if order is None:
            continue
        sd = order.structured_data if isinstance(order.structured_data, dict) else {}
        html_by_id[aid] = render_template(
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
    render_timeline: bool = False,
) -> None:
    """추천 rec 에 연결 상태와 AS 타임라인 HTML을 채우고 legacy 본문 키를 제거한다.

    타임라인은 후보 풀/타깃 캐시가 아니라 여기서 만든다 — 실제 추천된 AS 만
    대상이라 요청당 배치 1회 조회로 끝나고 값이 항상 DB 기준 최신이다.
    legacy ``as_content_html``/``as_content_text`` 는 타임라인 legacy 앵커에 이미
    포함되므로 payload 에서 뺀다(중복 표시·응답 비대 방지). 후보 풀 DTO 는 그대로다
    (그 값들은 캐시 지문·검색에 쓰인다).

    Args:
        targets_payload: target 행 목록. 각 행의 ``recommendations`` 를 in-place 수정한다.
        link_as_to_shipment: AS→출고 역인덱스(연결/취소 가능 판정용).
        db: 타임라인 렌더용 DB 세션. ``render_timeline`` 이 True 일 때만 쓴다.
        render_timeline: 모달로 나가는 응답만 True. prewarm 은 조회·렌더를 전부 건너뛴다.

    Returns:
        None (in-place).
    """
    timelines: dict[int, str] = {}
    if render_timeline and db is not None:
        timelines = _render_asrec_timelines(
            db,
            [
                int(rec["as_order_id"])
                for tgt in targets_payload
                for rec in (tgt.get("recommendations") or [])
            ],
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
            if render_timeline:
                rec["as_timeline_html"] = timelines.get(aid, "")
            rec.pop("as_content_html", None)
            rec.pop("as_content_text", None)


def _worker_names(name_by_id: dict[int, str], worker_ids: list) -> list[str]:
    """crew worker_id 목록을 순서대로 이름으로 바꾼다(없는 id 는 뺀다)."""
    ids = [int(w) for w in worker_ids if w is not None]
    return [name_by_id[i] for i in ids if i in name_by_id]


def _build_linked_schedules_for_targets(
    db,
    shipment_ids: list[int],
    link_map: dict[int, int],
) -> dict[int, list[dict[str, Any]]]:
    """각 출고 target 의 연결된 AS 추천 목록을 출고 Order snapshot 에서 만든다.

    추천 snapshot 은 canonical 하게 출고 Order ``sd.shipment.recommendations``(as_order_id
    keyed list)에 보존되므로, 각 출고건의 snapshot 을 읽어 연결 AS 표시 정보를 만든다.
    ``link_map`` 은 하위호환 시그니처 유지용(미사용).

    Args:
        db: DB 세션.
        shipment_ids: 출고 대상 주문 id 목록.
        link_map: (미사용) AS→출고 역인덱스.

    Returns:
        ``{shipment_id: [{as_order_id, customer_name, applied_date, applied_workers, ...}]}``.
    """
    ships = _load_orders_map(db, shipment_ids)
    per_ship_recs: dict[int, list[dict[str, Any]]] = {}
    as_ids: list[int] = []
    for sid in shipment_ids:
        ship = ships.get(sid)
        sd = ship.structured_data if ship and isinstance(ship.structured_data, dict) else {}
        recs = [
            r for r in ((sd.get("shipment") or {}).get("recommendations") or [])
            if isinstance(r, dict) and r.get("as_order_id") is not None
        ]
        per_ship_recs[sid] = recs
        as_ids.extend(int(r["as_order_id"]) for r in recs)
    as_orders = _load_orders_map(db, as_ids)
    name_by_id = _worker_name_map(
        db,
        [
            wid
            for recs in per_ship_recs.values()
            for rec in recs
            for wid in (rec.get("applied_crew_ids") or [])
        ],
    )
    by_shipment: dict[int, list[dict[str, Any]]] = {sid: [] for sid in shipment_ids}
    for sid in shipment_ids:
        for rec in per_ship_recs.get(sid, []):
            aid = int(rec["as_order_id"])
            as_order = as_orders.get(aid)
            if not as_order:
                continue
            by_shipment[sid].append(
                {
                    "as_order_id": aid,
                    "customer_name": get_order_display_customer_name(as_order),
                    "as_info_id": rec.get("as_cycle_id"),
                    "applied_date": str(rec.get("applied_visit_date") or ""),
                    "applied_workers": _worker_names(name_by_id, rec.get("applied_crew_ids") or []),
                    "can_cancel_link": True,
                }
            )
    return by_shipment
