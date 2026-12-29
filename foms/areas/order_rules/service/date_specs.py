"""주문 문서에서 일정 날짜를 모은다."""

from __future__ import annotations

import logging
import re
from datetime import datetime
from typing import Any

from sqlalchemy import inspect as sa_inspect

from foms.areas.order_rules.queries.item_identity import resolve_active_item_id
from foms.areas.order_rules.service.order_flags import (
    is_erp_draft_structured_data,
    is_erp_order_draft,
    is_erp_order_record,
)
from foms.core.db import get_db
from foms.services.orders.as_done_visits import DONE_KIND as AS_DONE_KIND, done_visit_days
from foms.services.orders.drawing_confirm_partial import is_item_cancelled
from foms.services.orders.remake_state import schedule_rows as remake_schedule_rows
from models import OrderScheduleDate

logger = logging.getLogger("foms.services.order_date_sync")  # 운영 기록에 남는 이름을 옛것과 같게 둔다

#: 시공일 이벤트를 두 번 남기지 않으려고 ``Session.info`` 에 두는 표시.
CONSTRUCTION_EVENT_GUARD = "foms_construction_date_event_in_flush"

#: 트랜잭션 단위 시공일 이벤트 합치기 상태 키(``Session.info``).
CONSTRUCTION_EVENT_STATE = "foms_construction_date_event_state"

#: 커밋 뒤 비울 대시보드 family 모음(``Session.info``). 값은 family 문자열 집합, ``"*"`` 는 전부.
DASHCACHE_DATES_KEY = "foms_dashcache_order_dates"

#: 주문이 보이는 탭을 가르는 값(status · 삭제 · ERP · 단계 · 초안)이 이번에 바뀌었는지(``Session.info``).
DASHCACHE_MEMBERSHIP_KEY = "foms_dashcache_order_membership_changed"
DASHCACHE_ALL = "*"

#: 탭 소속을 가르는 평면 컬럼 — 모든 family 기준 쿼리의 active/draft 필터와 단계 범위.
_MEMBERSHIP_COLUMNS = ("status", "deleted_at", "is_erp_order", "erp_stage_code")


def _normalize_date_str(s: Any) -> Any:
    """날짜로 읽히는 글을 ``YYYY-MM-DD`` 로 맞춘다."""
    if not s or not isinstance(s, str):
        return s
    s = s.strip()
    if not s:
        return s

    m = re.match(r"^(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})", s)
    if m:
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if 1 <= mo <= 12 and 1 <= d <= 31:
            return f"{y}-{mo:02d}-{d:02d}"

    for fmt in ("%Y-%m-%d", "%Y-%m-%d %H:%M:%S", "%Y/%m/%d", "%Y.%m.%d"):
        try:
            dt = datetime.strptime(s[:19], fmt)
            return dt.strftime("%Y-%m-%d")
        except ValueError:
            continue
    return s


def _split_days(raw: str) -> list[Any]:
    """쉼표로 이은 날짜 글자를 하나씩 나눠 ``YYYY-MM-DD`` 로 다듬는다. 빈 조각은 버린다."""
    return [_normalize_date_str(part.strip()) for part in raw.split(",") if part.strip()]


def _has_full_date(raw: Any) -> bool:
    """``YYYY-MM-DD`` 로 읽히는 날짜가 하나라도 들어 있는가."""
    return any(re.match(r"^\d{4}-\d{2}-\d{2}$", str(day)) for day in _split_days(str(raw or "")))


def _date_spec(kind: str, day: Any, source: str, item_index: int | None = None) -> dict[str, Any]:
    return {"kind": kind, "date": day, "source": source, "item_index": item_index}


def _legacy_column_specs(kind: str, raw: Any) -> list[dict[str, Any]]:
    """주문 칸에 적힌 날짜. 같은 날이 두 번 적혀 있으면 두 줄 그대로 둔다."""
    return [_date_spec(kind, day, "legacy_column") for day in _split_days(str(raw))] if raw else []


def _unseen_specs(
    kind: str, raw: str, source: str, seen: set[Any], item_index: int | None = None
) -> list[dict[str, Any]]:
    """아직 나오지 않은 날짜만 줄로 만들고, 나온 날짜로 ``seen`` 에 적는다."""
    specs = []
    for day in _split_days(raw):
        if day not in seen:
            specs.append(_date_spec(kind, day, source, item_index))
            seen.add(day)
    return specs


def _item_specs(kind: str, items: Any, seen: set[Any]) -> list[dict[str, Any]]:
    """품목마다 적힌 날짜(``measurement_date`` · ``construction_date``). 취소한 품목은 뺀다."""
    specs: list[dict[str, Any]] = []
    for idx, item in enumerate(items or []):
        if not isinstance(item, dict) or is_item_cancelled(item):
            continue
        raw = item.get(f"{kind}_date")
        if raw:
            specs += _unseen_specs(kind, str(raw), "beta_item", seen, idx)
    return specs


def _measurement_specs(order: Any, sd: dict[str, Any]) -> list[dict[str, Any]]:
    """실측일. 주문 문서에 제대로 된 날짜가 있으면 주문 칸의 날짜는 쓰지 않는다."""
    schedule = (sd.get("schedule") or {}).get("measurement") or {}
    raw = schedule.get("date") if isinstance(schedule, dict) else None
    legacy = getattr(order, "measurement_date", None)
    specs = [] if _has_full_date(raw) else _legacy_column_specs("measurement", legacy)
    seen = {spec["date"] for spec in specs}
    if raw:
        specs += _unseen_specs("measurement", str(raw), "beta_schedule", seen)
    return specs + _item_specs("measurement", sd.get("items"), seen)


def _as_visit_specs(structured_data: Any) -> list[dict[str, Any]]:
    """AS 방문일. ERP 주문이 아니어도 읽는다."""
    if not isinstance(structured_data, dict):
        return []
    as_visit = (structured_data.get("schedule") or {}).get("as_visit") or {}
    raw = (as_visit.get("date") or "").strip() if isinstance(as_visit, dict) else ""
    return _unseen_specs("as_visit", raw, "structured_schedule", set())


def _as_done_specs(structured_data: Any) -> list[dict[str, Any]]:
    """지난 AS 방문일. 다시 접수하면 방문일 칸이 비므로 정산이 그 달에서 주문을 찾게 남긴다."""
    return [_date_spec(AS_DONE_KIND, day, "structured_as_done") for day in done_visit_days(structured_data)]


def _remake_specs(structured_data: Any) -> list[dict[str, Any]]:
    """재시공 재방문일. 열린 건은 ``remake_visit``, 닫힌 건은 정산만 읽는 ``remake_done`` 이다."""
    return [
        _date_spec(kind, _normalize_date_str(day), "structured_remake")
        for kind, day in remake_schedule_rows(structured_data)
    ]


def _construction_specs(order: Any, sd: dict[str, Any]) -> list[dict[str, Any]]:
    """시공일. 주문 칸 · 주문 문서 · 품목 차례로 모은다."""
    specs = _legacy_column_specs("construction", getattr(order, "scheduled_date", None))
    seen = {spec["date"] for spec in specs}
    construction = (sd.get("schedule") or {}).get("construction") or {}
    if isinstance(construction, dict):
        raw = (construction.get("date") or "").strip()
        specs += _unseen_specs("construction", raw, "beta_schedule", seen)
    return specs + _item_specs("construction", sd.get("items"), seen)


def collect_order_schedule_date_specs(order: Any) -> list[dict[str, Any]]:
    """주문 하나의 일정 날짜를 실측 · AS 방문 · 재시공 재방문 · 시공 차례로 모은다."""
    is_erp_order = is_erp_order_record(order)
    structured_data = getattr(order, "structured_data", None)
    sd = structured_data if is_erp_order and isinstance(structured_data, dict) else {}
    return [
        *_measurement_specs(order, sd),
        *_as_visit_specs(structured_data),
        *_as_done_specs(structured_data),
        *_remake_specs(structured_data),
        *_construction_specs(order, sd),
    ]


def schedule_date_signature(rows: Any) -> tuple[tuple[str, str, str, Any], ...]:
    """일정 줄이 바뀌었는지 견줄 값을 만든다."""
    return tuple(
        sorted(
            (
                str(getattr(row, "kind", "") or ""),
                str(getattr(row, "date", "") or ""),
                str(getattr(row, "source", "") or ""),
                getattr(row, "item_index", None),
            )
            for row in (rows or [])
        )
    )


def _spec_signature(specs: list[dict[str, Any]]) -> tuple[tuple[str, str, str, Any], ...]:
    return tuple(
        sorted(
            (
                str(spec.get("kind") or ""),
                str(spec.get("date") or ""),
                str(spec.get("source") or ""),
                spec.get("item_index"),
            )
            for spec in specs
        )
    )


def _resolve_item_id_map(order: Any, db_session: Any, specs: list[dict[str, Any]]) -> dict[int, Any]:
    """품목마다 정한 일정에 적을 ``{품목 자리: 품목 번호}`` 를 찾는다.

    일정 줄에는 바뀔 수 있는 자리 말고 바뀌지 않는 품목 번호(``item_id``)도 적는다. ``sync_order_dates`` 가 일정
    줄을 통째로 새로 만들므로 그때마다 :class:`~models.OrderItemIdentity` 에서 다시 찾아 적는다. 아직 저장하지 않은
    주문이거나 품목마다 정한 일정이 없으면 빈 dict 다. 읽는 동안 flush 가 또 돌지 않게 ``no_autoflush`` 를 쓴다.
    """
    order_id = getattr(order, "id", None)
    if order_id is None:
        return {}
    indices = {s["item_index"] for s in specs if s.get("item_index") is not None}
    if not indices:
        return {}

    resolved: dict[int, Any] = {}
    with db_session.no_autoflush:
        for idx in indices:
            resolved[idx] = resolve_active_item_id(db_session, order_id, idx)
    return resolved


def sync_order_dates(order: Any, db_session: Any = None) -> bool:
    """주문에서 날짜를 뽑아, 바뀌었을 때만 ``schedule_dates`` 를 새로 만든다."""
    if db_session is None:
        db_session = get_db()

    specs = collect_order_schedule_date_specs(order)
    if schedule_date_signature(getattr(order, "schedule_dates", [])) == _spec_signature(specs):
        return False

    item_id_map = _resolve_item_id_map(order, db_session, specs)
    order.schedule_dates = [
        OrderScheduleDate(
            kind=spec["kind"],
            date=spec["date"],
            source=spec["source"],
            item_index=spec["item_index"],
            item_id=(
                item_id_map.get(spec["item_index"])
                if spec["item_index"] is not None
                else None
            ),
        )
        for spec in specs
    ]
    return True


def dates_from_rows(rows: Any, kind: str) -> set[str]:
    """일정 row 목록에서 ``kind`` 가 같은 정규화 날짜 집합을 뽑는다.

    Args:
        rows: ``OrderScheduleDate`` 유사 객체 목록(``kind``·``date`` 속성 필요).
        kind: ``"construction"``·``"measurement"`` 등 일정 종류.

    Returns:
        정규화된 날짜 문자열 집합. 해당 종류가 없으면 빈 집합.
    """
    dates: set[str] = set()
    for row in rows or []:
        if str(getattr(row, "kind", "") or "") != kind:
            continue
        normalized = _normalize_date_str(str(getattr(row, "date", "") or "").strip())
        if normalized:
            dates.add(str(normalized))
    return dates


def construction_dates_from_rows(rows: Any) -> set[str]:
    """일정 row 목록에서 정규화된 시공일 집합을 뽑는다(:func:`dates_from_rows` 래퍼).

    Args:
        rows: ``OrderScheduleDate`` 유사 객체 목록(``kind``·``date`` 속성 필요).

    Returns:
        정규화된 시공일 문자열 집합. 시공일이 없으면 빈 집합.
    """
    return dates_from_rows(rows, "construction")


def committed_is_draft(order: Any) -> bool:
    """이번에 저장하기 **전까지** 주문이 ERP 초안이었는지 본다.

    초안을 등록할 때(``status='DRAFT'`` 가 단계 이름으로 바뀔 때)는 실측일이 그대로라 날짜만 견주면 모른다.
    그래서 SQLAlchemy 가 들고 있는 옛 값을 읽는다.

    :param order: 저장하는 주문.
    :return: 옛 ``status`` 가 ``'DRAFT'`` 이거나 옛 ``structured_data.meta.draft`` 가 True 면 True.
        ERP 주문이 아니거나 새 주문이면 False.
    """
    if not is_erp_order_record(order) or getattr(order, "id", None) is None:
        return False

    attrs = sa_inspect(order).attrs
    status_hist = attrs.status.history
    old_status = (list(status_hist.deleted) or list(status_hist.unchanged) or [None])[0]
    if str(old_status or "").upper() == "DRAFT":
        return True
    sd_hist = attrs.structured_data.history
    old_sd = (list(sd_hist.deleted) or list(sd_hist.unchanged) or [None])[0]
    return is_erp_draft_structured_data(old_sd)


def _workflow_stage(structured_data: Any) -> str:
    """structured_data 의 ``workflow.stage`` 원문(없으면 빈 문자열)."""
    if not isinstance(structured_data, dict):
        return ""
    workflow = structured_data.get("workflow")
    return str((workflow or {}).get("stage") or "") if isinstance(workflow, dict) else ""


def order_membership_changed(order: Any) -> bool:
    """이번 flush 에서 주문의 탭 소속을 가르는 값이 바뀌었는가(SQLAlchemy 속성 기록으로 본다).

    status·삭제·ERP 여부·단계 코드·초안 표식·``workflow.stage`` 중 하나라도 바뀌면 True.
    이런 전이와 날짜 변경이 한 트랜잭션에 섞이면 주문이 어느 탭에 새로 나타나거나
    사라지는지 날짜만으로는 모른다 — 커밋 뒤 전부 비운다(예전 동작 그대로).

    Args:
        order: flush 대상 주문(영속 상태).

    Returns:
        소속 축이 바뀌었으면 True. 신규(미영속) 주문이면 False(호출자가 따로 다룬다).
    """
    if getattr(order, "id", None) is None:
        return False

    attrs = sa_inspect(order).attrs
    for name in _MEMBERSHIP_COLUMNS:
        if getattr(attrs, name).history.has_changes():
            return True
    if committed_is_draft(order) != is_erp_order_draft(order):
        return True
    sd_hist = attrs.structured_data.history
    old_values = list(sd_hist.deleted) or list(sd_hist.unchanged)
    if not sd_hist.has_changes() or not old_values:
        # 옛 값을 읽지 못하면 단계를 견주지 않는다. 단계가 바뀐 것은 단계 칸을 맞추는 쪽
        # (sync_erp_flat_columns)과 대시보드 캐시를 비우는 쪽이 따로 잡는다.
        return False
    return _workflow_stage(old_values[0]) != _workflow_stage(getattr(order, "structured_data", None))
