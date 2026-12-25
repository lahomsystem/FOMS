"""주문이 생산에 들어온 뒤 바뀐 것(시공일 · 도면 · 품목 취소 …)과 취소된 주문을 사람마다 '확인 전 / 확인함'으로 가른다."""

from __future__ import annotations

import datetime
from typing import Any

from foms.areas.production_base.queries.production_read_model import (
    fetch_production_current_run_ids,
)
from foms.areas.production_base.schemas.defect_board import WINDOW_DAYS
from foms.areas.production_base.service.change_entered_at import (
    DOWNSTREAM_STAGES,
    INNER_MOVE_EVENT_TYPES,
    STAGE_MOVE_EVENT_TYPES,
    entered_by_traces,
)
from foms.areas.production_base.service.change_entry_time import (
    before_second,
    parse_entry_time,
)
from foms.areas.production_base.service.change_items import (
    DRAWING_FIX_LINE_LABELS,
    _drawing_fix_item,
    _factory_change_item,
)
from foms.areas.production_base.service.change_tag import (
    REVISION_REQUEST_LABEL,
    revision_targets,
    successor_idents,
    transfer_targets,
)
from foms.areas.production_base.service.item_cancel_tag import (
    ITEM_CANCEL_EVENT,
    cancel_line,
)
from foms.areas.production_base.service.production_dashboard_display import (
    _production_first_item,
    _production_product_label,
    _production_stage_label_from_stage,
)
from foms.areas.production_base.service.separate_rows import drop_unmade_outsource
from foms.services.common.partner_order_filter import partner_order_clause
from foms.services.datetime_kst import format_datetime_kst, get_today_kst
from foms.services.erp_display import _ensure_dict
from foms.services.erp_permissions import is_order_related_to_user
from foms.services.orders.drawing_fix_marks import written_by_current_stage_move
from foms.services.orders.drawing_transfer_plan import changed_detail
from foms.services.shipment_change_alerts import _dates_to_md
from models import Order, OrderEvent

PROD_STAGES: frozenset[str] = frozenset(
    {"고객컨펌", "CONFIRM", "생산", "PRODUCTION", "시공", "CONSTRUCTION"}
)

#: 취소된 주문을 보여 주는 날 수. '불량' 탭과 같은 값이고 오늘을 넣어 센다.
_TOMBSTONE_DAYS = WINDOW_DAYS
_KST_TZ = datetime.timezone(datetime.timedelta(hours=9))

#: 도면의 공장이 바뀐 사건. ``drawing_factory.SHEET_FACTORY_EVENT`` 와 같은 값이어야 한다. 그 모듈이 생산 모듈을 부르므로 가져오면
#: 서로 물고 돌아 글자로 적는다.
SHEET_FACTORY_CHANGE_EVENT = "DRAWING_SHEET_FACTORY_CHANGED"

_RELEVANT_EVENT_TYPES = (
    "PRODUCTION_CHANGE_ACK",
    *STAGE_MOVE_EVENT_TYPES,
    *INNER_MOVE_EVENT_TYPES,  # 넘어온 기록이 없는 주문에서 생산 안의 단계 이동이 있었는지 본다
    "CONSTRUCTION_DATE_CHANGED",
    SHEET_FACTORY_CHANGE_EVENT,
    *DRAWING_FIX_LINE_LABELS,
    ITEM_CANCEL_EVENT,  # 확정 뒤 품목 취소
)

#: 바뀐 것을 찾을 때 읽는 이벤트 종류. 다른 모듈은 이 이름으로 쓴다.
PRODUCTION_CHANGE_EVENT_TYPES = _RELEVANT_EVENT_TYPES


def is_hotfix_transfer(entry: Any) -> bool:
    """도면 이력 한 줄이 '바로 반영'인지. 생산 · 시공 단계에서 도면팀이 영업 확인 없이 최종으로 보낸 전달이다.

    시공 화면의 도면 칸(``drawing_glance``)도 같은 판정을 쓴다.
    """
    return (isinstance(entry, dict) and str(entry.get("action") or "").strip().upper() == "TRANSFER"
            and bool(entry.get("hotfix")))


def compute_window_start(
    order: Order, events: list[OrderEvent], user_id: int | None
) -> datetime.datetime | None:
    """바뀐 것을 어느 때부터 볼지 사람마다 정한다(naive UTC). 창의 시작은 여기서만 계산한다.

    생산 · 시공 단계면 생산으로 넘어온 때와 본인이 마지막으로 확인한 때 가운데 늦은 쪽이다. 넘어온 기록이 없으면 남은 흔적으로 짐작한다
    (``change_entered_at.entered_by_traces``). ``erp_stage_updated_at`` 은 제작 완료 · 취소 · 수정 제작 때도 바뀌어, 그 값을 쓰면 그
    전의
    변경이 사라지므로 견주지 않는다.
    그 밖의 단계는 본인 확인 → 생산 단계로 간 ``STAGE_CHANGED`` → ``erp_stage_updated_at`` → ``created_at`` 차례로 찾는다.

    ``user_id`` 가 None 이면 확인한 적이 없는 것으로 본다. 아무 시각도 없으면 None.
    """
    if getattr(order, "erp_stage_code", None) not in DOWNSTREAM_STAGES:
        return _window_before_floor(order, events, user_id)
    entered = _production_entry_floor(order, events) or entered_by_traces(order, events)
    return max((t for t in (entered, _last_ack_time(events, user_id)) if t is not None), default=None)


def _production_entry_floor(order: Order, events: list[OrderEvent]) -> datetime.datetime | None:
    """지금 생산 · 시공 단계인 주문이 마지막으로 생산에 들어온 시각. 그 전에 바뀐 것은 알리지 않는다.

    생산 · 시공 밖에서 안으로 들어온 단계 이동만 센다. 지금 컨펌 단계면 None 이다.
    """
    if getattr(order, "erp_stage_code", None) not in DOWNSTREAM_STAGES:
        return None
    times = []
    for e in events:
        if e.event_type not in STAGE_MOVE_EVENT_TYPES or e.created_at is None:
            continue
        payload = e.payload if isinstance(e.payload, dict) else {}
        if payload.get("to") in DOWNSTREAM_STAGES and payload.get("from") not in DOWNSTREAM_STAGES:
            times.append(e.created_at)
    return max(times) if times else None


def _last_ack_time(events: list[OrderEvent], user_id: int | None) -> datetime.datetime | None:
    """본인이 마지막으로 [확인했어요]를 누른 시각(naive UTC). 없으면 None."""
    ack_times = [
        e.created_at
        for e in events
        if e.event_type == "PRODUCTION_CHANGE_ACK"
        and e.created_at is not None
        and user_id is not None
        and e.created_by_user_id == user_id
    ]
    return max(ack_times) if ack_times else None


def _window_before_floor(
    order: Order, events: list[OrderEvent], user_id: int | None
) -> datetime.datetime | None:
    """생산 · 시공이 아닌 단계의 창 시작. 본인 확인 → 생산 단계로 간 이동 → ``erp_stage_updated_at`` → ``created_at``."""
    acked_at = _last_ack_time(events, user_id)
    if acked_at is not None:
        return acked_at

    entry_times: list[datetime.datetime] = []
    for e in events:
        if e.event_type != "STAGE_CHANGED" or e.created_at is None:
            continue
        payload = e.payload if isinstance(e.payload, dict) else {}
        if payload.get("to") in PROD_STAGES and payload.get("from") not in PROD_STAGES:
            entry_times.append(e.created_at)
    if entry_times:
        return max(entry_times)

    if getattr(order, "erp_stage_updated_at", None) is not None:
        return order.erp_stage_updated_at
    return getattr(order, "created_at", None)


def _build_change_lists(
    events: list[OrderEvent],
    sd: dict[str, Any],
    entry_window: datetime.datetime | None,
    ack_window: datetime.datetime | None,
    acked_at: datetime.datetime | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """한 주문의 변경을 한 번만 읽어 전체(``history``, 생산 진입 뒤)와 확인 전(``alerts``, 본인 확인 뒤)으로 가른다.

    * 창의 시작과 같은 때의 변경은 앞의 것으로 본다. 다만 지금 단계를 만든 쓰기가 함께 남긴 줄(``same_write``)은 뒤의 것이고,
      본인이 실제로 확인한 때(``acked_at``)로만 조용해진다. 창의 시작이 바로 그 쓰기의 시각일 수 있어서다.
    * 도면 이력은 초까지만 적히므로 창도 초까지 잘라 견주고, 같은 초면 뒤의 것으로 본다. 안 그러면 들어온 그 초의 변경이 사라진다.

    항목마다 ``at`` · ``by_id`` · ``by_name`` 을 실어 누가 언제 바꿨는지 보인다. 두 목록은 같은 dict 를 나눠 쓰므로 고치지 않는다.

    Returns:
        ``(alerts, history)``.
    """
    alerts: list[dict[str, Any]] = []
    history: list[dict[str, Any]] = []

    def _classify(ts: datetime.datetime, item: dict[str, Any], same_write: bool = False, whole_second: bool = False) -> None:
        if whole_second:  # 도면 이력은 초 단위로 견준다
            before, seen = before_second(ts, entry_window), before_second(ts, ack_window)
        else:
            before = entry_window is not None and (ts < entry_window or (ts == entry_window and not same_write))
            seen_until = acked_at if same_write else ack_window
            seen = seen_until is not None and ts <= seen_until
        if before:
            return
        item["at"] = ts
        history.append(item)
        if not seen:
            alerts.append(item)

    for e in events:
        if e.event_type != "CONSTRUCTION_DATE_CHANGED" or e.created_at is None:
            continue
        payload = e.payload if isinstance(e.payload, dict) else {}
        _from_md = _dates_to_md(payload.get("from"))
        _to_md = _dates_to_md(payload.get("to"))
        _classify(
            e.created_at,
            {
                "kind": "construction_date",
                "label": "시공일 변경",
                "detail": f"{_from_md} → {_to_md}",
                "from_md": _from_md,
                "to_md": _to_md,
                "by_id": e.created_by_user_id,
                "by_name": "",
            },
        )

    moved = successor_idents(sd)  # 직접 올린 파일로 바뀐 도면은 옛 열쇠를 지금 열쇠로 잇는다
    for e in events:
        fix_item = _drawing_fix_item(e, moved) if e.created_at is not None else None
        if fix_item is not None:
            _classify(e.created_at, fix_item, written_by_current_stage_move(e.payload, (sd.get("workflow") or {}).get("stage")))

    for e in events:
        if e.event_type != SHEET_FACTORY_CHANGE_EVENT or e.created_at is None:
            continue
        factory_item = _factory_change_item(e)
        if factory_item is not None:
            _classify(e.created_at, factory_item)

    for e in events:  # 확정 뒤 품목 취소
        cancel_item = cancel_line(e.payload, sd, e.created_by_user_id) if e.event_type == ITEM_CANCEL_EVENT and e.created_at else None
        if cancel_item is not None:
            _classify(e.created_at, cancel_item)

    dth = sd.get("drawing_transfer_history")
    for entry in dth if isinstance(dth, list) else []:
        ts = parse_entry_time(entry)
        if ts is None:
            continue
        action = str((entry.get("action") or "")).strip().upper()
        if action == "TRANSFER":
            # 바로 반영은 영업 확인 없이 최종이 된 것이라 따로 알아보게 적는다
            label = "도면 바뀜(바로 반영)" if is_hotfix_transfer(entry) else "도면 재전달"
        elif action == "REQUEST_REVISION":
            label = REVISION_REQUEST_LABEL  # 이 줄만 있으면 카드 표는 "도면 수정 중"이다(change_tag)
        else:
            continue
        note = entry.get("note")
        by_id = entry.get("by_user_id")
        by_name = entry.get("by_user_name")
        # 바뀐 도면 번호와 메모를 적는다. 번호가 없는 옛 줄은 메모만 적는다
        changed = entry.get("changed") if action == "TRANSFER" and isinstance(entry.get("changed"), dict) else None
        # 카드 표를 붙일 도면을 고른다. 어느 도면인지 모르는 옛 줄은 이 값이 없고, 그러면 모든 도면에 붙는다
        targets = revision_targets(entry, sd, moved) if action == "REQUEST_REVISION" else transfer_targets(entry, moved)
        _classify(
            ts,
            {
                "kind": "drawing",
                "label": label,
                "detail": changed_detail(changed, note) if changed is not None
                else (note.strip() if isinstance(note, str) and note.strip() else ""),
                "by_id": by_id if isinstance(by_id, int) else None,
                "by_name": by_name.strip() if isinstance(by_name, str) else "",
                **({"targets": targets} if action == "REQUEST_REVISION" or targets else {}),
            },
            whole_second=True,
        )
    return alerts, history


def collect_production_change_alerts(
    db: Any, orders: list[Order], user_id: int | None, *, with_ack_time: bool = False
) -> dict[int, dict[str, Any]]:
    """주문들의 변경을 한 번에 모은다. 이벤트는 쿼리 한 번, 도면 이력은 이미 읽은 ``structured_data`` 에서 읽는다.

    ``user_id`` 가 None 이면 확인한 적이 없는 것으로 본다. ``with_ack_time`` 이면 본인이 마지막으로 확인한 시각 ``acked_at`` 을 더한다.

    Returns:
        ``{order_id: {'alerts': [확인 전], 'history': [생산 진입 뒤 전체][, 'acked_at']}}``.
    """
    result: dict[int, dict[str, Any]] = {}
    ids = [o.id for o in orders if getattr(o, "id", None) is not None]
    if not ids:
        return result

    events_by_order: dict[int, list[OrderEvent]] = {}
    rows = (
        db.query(OrderEvent)
        .filter(
            OrderEvent.order_id.in_(ids),
            OrderEvent.event_type.in_(_RELEVANT_EVENT_TYPES),
        )
        .all()
    )
    for ev in rows:
        events_by_order.setdefault(ev.order_id, []).append(ev)

    for o in orders:
        if getattr(o, "id", None) is None:
            continue
        events = events_by_order.get(o.id, [])
        # 앞은 확인과 상관없는 창, 뒤는 본인이 확인한 창이다. 뒤가 앞보다 이르지 않다
        entry_window = compute_window_start(o, events, None)
        ack_window = compute_window_start(o, events, user_id)
        sd = _ensure_dict(getattr(o, "structured_data", None))
        acked_at = _last_ack_time(events, user_id)
        alerts, history = _build_change_lists(events, sd, entry_window, ack_window, acked_at)
        result[o.id] = {"alerts": alerts, "history": history}
        if with_ack_time:
            result[o.id]["acked_at"] = acked_at
    return result


def production_tombstone_criteria() -> list[Any]:
    """최근 14일 안에 취소된 생산 단계 ERP 주문을 고르는 조건. 화면과 304 판정 지문이 같은 조건을 써야 한다.

    14일은 오늘을 넣어 한국 날짜로 센다. ``deleted_at`` 은 UTC 글이라 하한도 한국 0시를 UTC 글로 바꿔 견준다. 한국 날짜 글과 그대로
    견주면 0 ~ 9시에 지운 주문이 하루 일찍 빠진다. 칸에 함수를 씌우지 않아 색인을 쓸 수 있다.
    """
    first_day = get_today_kst() - datetime.timedelta(days=_TOMBSTONE_DAYS - 1)
    start = datetime.datetime.combine(first_day, datetime.time(0), tzinfo=_KST_TZ)
    cutoff = start.astimezone(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    return [
        Order.status == "DELETED",
        Order.deleted_at.isnot(None),
        Order.deleted_at >= cutoff,
        Order.is_erp_order.is_(True),
        Order.erp_stage_code.in_(sorted(PROD_STAGES)),
    ]


def production_tombstone_orders(db: Any, user: Any, erp_mine_only: bool, partner_org: str = '') -> list[Any]:
    """취소된 주문 후보를 한 번 읽는다. 협력사로 거르고, ``erp_mine_only`` 면 내 주문만 남긴다.

    '바뀐 것'과 날짜 탭의 '취소' 묶음(``cancel_rows``)이 같은 결과를 나눠 쓴다.
    """
    found = db.query(Order).filter(*production_tombstone_criteria()).filter(partner_order_clause(partner_org)).all()
    found = drop_unmade_outsource(db, found)  # 시작 전에 취소된 외주 시공 주문은 만들지 않은 것이라 뺀다
    if erp_mine_only and user:
        found = [o for o in found if is_order_related_to_user(o, user)]
    return found


def collect_production_tombstones(
    db: Any, user: Any, erp_mine_only: bool, partner_org: str = '', orders: list[Any] | None = None
) -> list[dict[str, Any]]:
    """최근 14일 안에 취소된 생산 단계 주문의 카드 목록. 본인이 확인한 것은 뺀다(남이 확인한 것은 남는다).

    ``orders`` 로 :func:`production_tombstone_orders` 의 결과를 받으면 다시 읽지 않는다.

    Returns:
        ``[{'id','customer_name','bucket','deleted_md','product_label'}, ...]``.
    """
    candidates = orders if orders is not None else production_tombstone_orders(db, user, erp_mine_only, partner_org)
    if not candidates:
        return []

    user_id = getattr(user, "id", None)
    ids = [o.id for o in candidates]
    ack_markers_by_order: dict[int, set[str]] = {}
    if user_id is not None:
        ack_rows = (
            db.query(OrderEvent)
            .filter(
                OrderEvent.order_id.in_(ids),
                OrderEvent.event_type == "PRODUCTION_CHANGE_ACK",
                OrderEvent.created_by_user_id == user_id,
            )
            .all()
        )
        for ev in ack_rows:
            payload = ev.payload if isinstance(ev.payload, dict) else {}
            marker = payload.get("deleted_at")
            if isinstance(marker, str):
                ack_markers_by_order.setdefault(ev.order_id, set()).add(marker)

    # 취소돼도 회차는 남아 있어 제작대기 · 제작중을 가를 수 있다
    run_ids = fetch_production_current_run_ids(db, candidates)
    tombstones: list[dict[str, Any]] = []
    for o in candidates:
        # 이 취소를 본인이 확인했으면 뺀다. 시각을 견주지 않고 취소 시각 글이 같은지만 본다
        if str(o.deleted_at) in ack_markers_by_order.get(o.id, ()):
            continue
        sd = _ensure_dict(o.structured_data)
        _first, items = _production_first_item(sd)
        tombstones.append(
            {
                "id": o.id,
                "customer_name": (((sd.get("parties") or {}).get("customer") or {}).get("name")) or "-",
                "bucket": _production_stage_label_from_stage(
                    o.erp_stage_code or "", o.id in run_ids
                ),
                # 한국 날짜로 바꿔야 0 ~ 9시에 취소한 주문이 하루 앞으로 보이지 않는다
                "deleted_md": _dates_to_md(format_datetime_kst(o.deleted_at, "%Y-%m-%d") or ""),
                "product_label": _production_product_label(items),
            }
        )
    return tombstones
