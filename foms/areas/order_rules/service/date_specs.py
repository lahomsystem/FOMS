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
from foms.services.orders.drawing_confirm_partial import is_item_cancelled
from foms.services.orders.remake_state import schedule_rows as remake_schedule_rows
from models import OrderScheduleDate

logger = logging.getLogger(__name__)

#: 시공일 변경 이벤트 재진입 가드 키(``Session.info``).
_CONSTRUCTION_EVENT_GUARD = "foms_construction_date_event_in_flush"

#: 트랜잭션 단위 시공일 이벤트 합치기 상태 키(``Session.info``).
_CONSTRUCTION_EVENT_STATE = "foms_construction_date_event_state"

#: 커밋 뒤 비울 대시보드 family 모음(``Session.info``). 값은 family 문자열 집합, ``"*"`` 는 전부.
_DASHCACHE_DATES_KEY = "foms_dashcache_order_dates"

#: 이번 트랜잭션에서 주문의 탭 소속 축(status·삭제·ERP·단계·초안)이 바뀌었는가(``Session.info``).
_DASHCACHE_MEMBERSHIP_KEY = "foms_dashcache_order_membership_changed"
_DASHCACHE_ALL = "*"

#: 탭 소속을 가르는 평면 컬럼 — 모든 family 기준 쿼리의 active/draft 필터와 단계 범위.
_MEMBERSHIP_COLUMNS = ("status", "deleted_at", "is_erp_order", "erp_stage_code")


def _normalize_date_str(s: Any) -> Any:
    """Normalize a date-like string into ``YYYY-MM-DD`` when possible."""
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


def collect_order_schedule_date_specs(order: Any) -> list[dict[str, Any]]:
    """Build the normalized schedule-date payloads for a single order."""
    specs: list[dict[str, Any]] = []

    m_dates = set()
    is_erp_order = is_erp_order_record(order)
    sd = (
        order.structured_data
        if is_erp_order and isinstance(getattr(order, "structured_data", None), dict)
        else {}
    )
    beta_m = (sd.get("schedule") or {}).get("measurement") or {}
    beta_measurement_raw = beta_m.get("date") if isinstance(beta_m, dict) else None

    def _looks_like_yyyymmdd(raw: Any) -> bool:
        normalized = _normalize_date_str(str(raw or "").strip())
        return bool(re.match(r"^\d{4}-\d{2}-\d{2}$", str(normalized or "")))

    has_beta_measurement_date = any(
        _looks_like_yyyymmdd(d)
        for d in str(beta_measurement_raw or "").split(",")
    )

    legacy_m = getattr(order, "measurement_date", None)
    if legacy_m and not (is_erp_order and has_beta_measurement_date):
        for d in str(legacy_m).split(","):
            if d.strip():
                nd = _normalize_date_str(d.strip())
                specs.append(
                    {
                        "kind": "measurement",
                        "date": nd,
                        "source": "legacy_column",
                        "item_index": None,
                    }
                )
                m_dates.add(nd)

    if is_erp_order and sd:
        if isinstance(beta_m, dict):
            bmd = beta_m.get("date")
            if bmd:
                for d in str(bmd).split(","):
                    if d.strip():
                        nd = _normalize_date_str(d.strip())
                        if nd not in m_dates:
                            specs.append(
                                {
                                    "kind": "measurement",
                                    "date": nd,
                                    "source": "beta_schedule",
                                    "item_index": None,
                                }
                            )
                            m_dates.add(nd)

        for idx, it in enumerate(sd.get("items") or []):
            if isinstance(it, dict) and not is_item_cancelled(it):  # 취소 품목 날짜는 동기화 안 함
                imd = it.get("measurement_date")
                if imd:
                    for d in str(imd).split(","):
                        if d.strip():
                            nd = _normalize_date_str(d.strip())
                            if nd not in m_dates:
                                specs.append(
                                    {
                                        "kind": "measurement",
                                        "date": nd,
                                        "source": "beta_item",
                                        "item_index": idx,
                                    }
                                )
                                m_dates.add(nd)

    as_visit_dates = set()
    if isinstance(getattr(order, "structured_data", None), dict):
        sd = order.structured_data
        schedule = sd.get("schedule") or {}
        as_visit = schedule.get("as_visit") or {}
        visit_date = (as_visit.get("date") or "").strip() if isinstance(as_visit, dict) else ""
        if visit_date:
            for d in visit_date.split(","):
                if d.strip():
                    nd = _normalize_date_str(d.strip())
                    if nd not in as_visit_dates:
                        specs.append(
                            {
                                "kind": "as_visit",
                                "date": nd,
                                "source": "structured_schedule",
                                "item_index": None,
                            }
                        )
                        as_visit_dates.add(nd)

    # 재시공 재방문(설계서 2026-12-16-remake-one-item §5) — 열린 건은 remake_visit, 닫힌 건은 remake_done(정산만 읽음).
    # 시공일 칸에는 얹지 않는다.
    for remake_kind, remake_day in remake_schedule_rows(getattr(order, "structured_data", None)):
        specs.append({"kind": remake_kind, "date": _normalize_date_str(remake_day),
                      "source": "structured_remake", "item_index": None})

    c_dates = set()
    legacy_c = getattr(order, "scheduled_date", None)
    if legacy_c:
        for d in str(legacy_c).split(","):
            if d.strip():
                nd = _normalize_date_str(d.strip())
                specs.append(
                    {
                        "kind": "construction",
                        "date": nd,
                        "source": "legacy_column",
                        "item_index": None,
                    }
                )
                c_dates.add(nd)

    if is_erp_order and sd:
        s_date = None
        sc = sd.get("schedule") or {}
        if isinstance(sc, dict):
            cd = sc.get("construction") or {}
            if isinstance(cd, dict):
                s_date = (cd.get("date") or "").strip() or None

        if s_date:
            for d in s_date.split(","):
                if d.strip():
                    nd = _normalize_date_str(d.strip())
                    if nd not in c_dates:
                        specs.append(
                            {
                                "kind": "construction",
                                "date": nd,
                                "source": "beta_schedule",
                                "item_index": None,
                            }
                        )
                        c_dates.add(nd)

        for idx, it in enumerate(sd.get("items") or []):
            if isinstance(it, dict) and not is_item_cancelled(it):  # 취소 품목 날짜는 동기화 안 함
                icd = it.get("construction_date")
                if icd:
                    for d in str(icd).split(","):
                        if d.strip():
                            nd = _normalize_date_str(d.strip())
                            if nd not in c_dates:
                                specs.append(
                                    {
                                        "kind": "construction",
                                        "date": nd,
                                        "source": "beta_item",
                                        "item_index": idx,
                                    }
                                )
                                c_dates.add(nd)

    return specs


def _schedule_date_signature(rows: Any) -> tuple[tuple[str, str, str, Any], ...]:
    """Return the comparable schedule-date relationship signature."""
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
    """Resolve ``{item_index: active identity UUID}`` for item-scoped schedule specs.

    ITEM-ID-00: schedule rows carry a stable ``item_id`` UUID, not the positional
    ``item_index``. Since ``sync_order_dates`` wholesale-replaces ``schedule_dates``,
    it must repopulate ``item_id`` from :class:`~models.OrderItemIdentity` on rebuild,
    otherwise a backfilled link would be lost on the next order edit. Returns an empty
    map for a not-yet-persisted order (no id → no registry rows yet) or when no spec is
    item-scoped. Uses ``no_autoflush`` so the read cannot re-enter this before_flush.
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
    """Extract dates from an order and refresh ``schedule_dates`` only when changed."""
    if db_session is None:
        db_session = get_db()

    specs = collect_order_schedule_date_specs(order)
    if _schedule_date_signature(getattr(order, "schedule_dates", [])) == _spec_signature(specs):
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


def _dates_from_rows(rows: Any, kind: str) -> set[str]:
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


def _construction_dates_from_rows(rows: Any) -> set[str]:
    """일정 row 목록에서 정규화된 시공일 집합을 뽑는다(:func:`_dates_from_rows` 래퍼).

    Args:
        rows: ``OrderScheduleDate`` 유사 객체 목록(``kind``·``date`` 속성 필요).

    Returns:
        정규화된 시공일 문자열 집합. 시공일이 없으면 빈 집합.
    """
    return _dates_from_rows(rows, "construction")


def _committed_is_draft(order: Any) -> bool:
    """이번 flush **직전**(마지막 flush/로드 시점) 주문이 ERP 드래프트였는지 본다.

    드래프트 승격(PUT 이 ``status='DRAFT'`` → 단계 코드로 바꾸는 경로)은 실측일 집합이
    그대로라 날짜 비교로는 안 보인다. 그래서 SQLAlchemy 속성 기록에서 옛 값을 읽는다.

    Args:
        order: flush 대상 주문(영속 상태).

    Returns:
        옛 ``status`` 가 ``'DRAFT'`` 이거나 옛 ``structured_data.meta.draft`` 가 True 면 True.
        ERP 주문이 아니거나 신규 주문이면 False.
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


def _order_membership_changed(order: Any) -> bool:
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
    if _committed_is_draft(order) != is_erp_order_draft(order):
        return True
    sd_hist = attrs.structured_data.history
    old_values = list(sd_hist.deleted) or list(sd_hist.unchanged)
    if not sd_hist.has_changes() or not old_values:
        # 옛 값을 기록에서 못 읽으면(만료 뒤 재대입) 단계 비교를 하지 않는다 — 단계 전이는
        # 단계 코드 컬럼(sync_erp_flat_columns)과 MUT-CACHE-01 리스너가 따로 잡는다.
        return False
    return _workflow_stage(old_values[0]) != _workflow_stage(getattr(order, "structured_data", None))
