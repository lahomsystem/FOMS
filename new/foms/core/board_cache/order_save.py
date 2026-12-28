"""주문 한 건을 저장하기 전과 뒤를 견주어, 비울 목록 묶음을 고른다."""

from __future__ import annotations

import datetime
import json
import re
from collections.abc import Iterable, Mapping
from typing import Any, Final

from foms.core.board_cache.families import (
    ALL_DASHBOARD_FAMILIES,
    DASHBOARD_FAMILY_CONSTRUCTION,
    DASHBOARD_FAMILY_DRAWING,
    DASHBOARD_FAMILY_HISTORY,
    DASHBOARD_FAMILY_MEASUREMENT,
    DASHBOARD_FAMILY_ORDERS,
    DASHBOARD_FAMILY_PRODUCTION,
    DASHBOARD_FAMILY_SHIPMENT,
    stage_code_to_dashboard_family,
)
from foms.services.datetime_kst import get_today_kst
from foms.services.erp_order_flags import is_erp_draft_structured_data

#: 시공 숫자판(summary_counts)이 세는 단계. 정본은
#: ``construction_read_model.CONSTRUCTION_ALL_STAGE_CODES`` — 계약 테스트가 같음을 고정한다.
CONSTRUCTION_SUMMARY_STAGE_CODES: Final[frozenset[str]] = frozenset(
    {"CONSTRUCTION", "시공", "CONSTRUCTING", "COMPLETED", "완료", "AS_WAIT", "CS"}
)

#: 생산 숫자판(summary_counts)이 세는 단계. 정본은
#: ``production_read_model.PRODUCTION_BASE_STAGE_CODES`` — 계약 테스트가 같음을 고정한다.
PRODUCTION_SUMMARY_STAGE_CODES: Final[frozenset[str]] = frozenset(
    {"고객컨펌", "생산", "시공", "CONFIRM", "PRODUCTION", "CONSTRUCTION"}
)

#: 실측 패널·실측 기본 목록·출고 패널이 담는 날짜 창(오늘 ~ 오늘+14일, KST). 정본은
#: ``measurement_dashboard_filters.parse_measurement_dashboard_filters`` 와 출고 대시보드.
DASHBOARD_DATE_WINDOW_DAYS: Final[int] = 14

#: 도메인 탭이 없고 orders 탭(주문접수)에만 나타나는 단계. 그 밖의 미매핑 단계는 broad.
_ORDERS_ONLY_STAGE_CODES: Final[frozenset[str]] = frozenset({"", "RECEIVED"})
#: 실측 화면의 지방/자가실측 집계가 읽는 주문 칸.
_MEASUREMENT_FLAGS: Final[tuple[str, ...]] = (
    "is_regional",
    "is_self_measurement",
    "measurement_completed",
    "regional_sales_order_upload",
    "regional_blueprint_sent",
    "regional_order_upload",
)
_ISO_DATE_PREFIX_RE = re.compile(r"^(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})")


def _as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _norm_stage(value: Any) -> str:
    """단계 값 정규화(대문자·공백·JSON 따옴표 제거). 없으면 빈 문자열."""
    return str(value or "").strip().strip('"').strip().upper()


def _norm_date(raw: str) -> str:
    """한 자리 달·일과 빗금 날짜를 ``YYYY-MM-DD`` 로 맞춘다. 날짜 꼴이 아니면 원문."""
    m = _ISO_DATE_PREFIX_RE.match(raw)
    if not m:
        return raw
    return f"{int(m.group(1)):04d}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"


def _date_tuple(*raws: Any) -> tuple[str, ...]:
    """콤마 다중 날짜를 포함한 값들 → 정규화된 날짜 정렬 튜플(중복 제거)."""
    out: set[str] = set()
    for raw in raws:
        for chunk in str(raw or "").split(","):
            chunk = chunk.strip()
            if chunk:
                out.add(_norm_date(chunk))
    return tuple(sorted(out))


def _frozen(value: Any) -> str:
    """비교용 정본 문자열. 저장 전 스냅샷이 뒤의 제자리 수정에 끌려가지 않게 값을 굳힌다."""
    return json.dumps(value, sort_keys=True, ensure_ascii=False, default=str)


def _any_date_in_window(dates: Iterable[str], today: datetime.date) -> bool:
    """날짜 중 하나라도 오늘~오늘+14일 창에 들면 True(날짜 꼴이 아니면 건너뛴다)."""
    end = today + datetime.timedelta(days=DASHBOARD_DATE_WINDOW_DAYS)
    for value in dates:
        try:
            day = datetime.date.fromisoformat(value[:10])
        except (TypeError, ValueError):
            continue
        if today <= day <= end:
            return True
    return False


def _remake_visit_dates(sd: Any) -> list[Any]:
    """재시공 건마다 재방문 날짜."""
    cycles = _as_dict(_as_dict(sd).get("remake")).get("cycles")
    return [_as_dict(c.get("visit")).get("date") for c in (cycles if isinstance(cycles, list) else [])
            if isinstance(c, dict)]


def order_dashboard_cache_axes(order: Any) -> dict[str, Any]:
    """주문 1건에서 대시보드 캐시 소속·내용을 가르는 값만 떠 둔 스냅샷.

    저장 **전**(잠근 직후)과 **후**에 한 번씩 떠서 :func:`dashboard_families_for_order_save`
    에 넘긴다. 값은 문자열로 굳혀 두므로 저장 도중 structured_data 를 제자리에서 고쳐도
    전 스냅샷은 변하지 않는다.

    축과 근거(캐시 compute 가 읽는 값):
      * core — status·삭제·ERP 여부·초안. 모든 family 기준 쿼리의 active/draft 필터.
      * stages — ``erp_stage_code``·``workflow.stage``. 단계 family·시공/생산 숫자판 범위.
      * measurement_dates/measurement_flags — 실측 패널·목록 소속(날짜)과 지방/자가실측 집계
        (``measurement_read_model.compute_measurement_panel_assembly``).
      * shipment_dates — 출고 패널 소속(시공일·AS 방문일, ``shipment/dashboard.py`` panel_query).
      * loading_date — 상차 예정일(``shipping_scheduled_date``). 바뀌면 출고 family.
      * drawing — 도면 큐 소속(``build_drawing_queue_filter`` 의 도면 상태·도면 담당).
      * identity — 과거 이력 검색·'내 것' 필드(``erp_order_dashboard_search_predicate``·
        ``build_mine_sql_filter``). history page_rows 는 단계 무관 전체 주문의 검색 결과다.
    """
    sd = _as_dict(getattr(order, "structured_data", None))
    raw_items = sd.get("items")
    items = [it for it in raw_items if isinstance(it, dict)] if isinstance(raw_items, list) else []
    return {
        "core": _core(order, sd),
        "stages": (
            _norm_stage(getattr(order, "erp_stage_code", None)),
            _norm_stage(_as_dict(sd.get("workflow")).get("stage")),
            str(getattr(order, "remake_status", None) or ""),  # 재시공 칩이 읽는다
        ),
        "measurement_dates": _date_tuple(
            getattr(order, "measurement_date", None),
            getattr(order, "erp_measurement_date", None),
            _schedule(sd, "measurement").get("date"),
            *[it.get("measurement_date") for it in items],
        ),
        "measurement_flags": _frozen(tuple(getattr(order, name, None) for name in _MEASUREMENT_FLAGS)),
        "shipment_dates": _date_tuple(
            getattr(order, "scheduled_date", None),
            getattr(order, "erp_construction_date", None),
            _schedule(sd, "construction").get("date"),
            _schedule(sd, "as_visit").get("date"),
            *_remake_visit_dates(sd),  # 출고 표 · 폰 첫 화면이 읽는다
            *[it.get("construction_date") for it in items],
        ),
        # 시공일과 같은 날로 바뀌어도 놓치지 않게 shipment_dates 에 섞지 않고 따로 둔다.
        "loading_date": _date_tuple(getattr(order, "shipping_scheduled_date", None)),
        "drawing": _drawing(sd),
        "identity": _identity(order, sd, items[0] if items else {}),
    }


def _schedule(sd: dict[str, Any], kind: str) -> dict[str, Any]:
    return _as_dict(_as_dict(sd.get("schedule")).get(kind))


def _core(order: Any, sd: dict[str, Any]) -> str:
    status = str(getattr(order, "status", "") or "")
    return _frozen((
        status,
        getattr(order, "deleted_at", None) is not None,
        bool(getattr(order, "is_erp_order", False)),
        status.upper() == "DRAFT" or is_erp_draft_structured_data(sd),
    ))


def _drawing(sd: dict[str, Any]) -> str:
    assignments = _as_dict(sd.get("assignments"))
    return _frozen((
        sd.get("drawing_status"),
        _as_dict(sd.get("drawing")).get("status"),
        sd.get("drawing_assignees"),
        assignments.get("drawing_assignees"),
        assignments.get("drawing_assignee_user_ids"),
    ))


def _identity(order: Any, sd: dict[str, Any], first_item: dict[str, Any]) -> str:
    parties = _as_dict(sd.get("parties"))
    customer = _as_dict(parties.get("customer"))
    manager = _as_dict(parties.get("manager"))
    buyer = _as_dict(parties.get("buyer"))
    site = _as_dict(sd.get("site"))
    measurement = _schedule(sd, "measurement")
    return _frozen((
        *[getattr(order, name, None) for name in ("customer_name", "phone", "address", "product", "manager_name")],
        customer.get("name"),
        customer.get("phone"),
        manager.get("name"),
        str(manager.get("names") or ""),  # 담당이 여럿인 주문
        _as_dict(parties.get("orderer")).get("name"),
        buyer.get("name"),
        buyer.get("phone"),
        site.get("address_full"),
        site.get("address_main"),
        first_item.get("product_name"),
        first_item.get("name"),
        measurement.get("date"),
        measurement.get("time"),
        _schedule(sd, "construction").get("date"),
        _as_dict(_as_dict(sd.get("workflow")).get("current_quest")).get("owner_person"),
        _as_dict(sd.get("shipment")).get("construction_workers"),
        _as_dict(sd.get("assignments")).get("sales_assignee_user_ids"),
    ))


def dashboard_families_for_order_save(
    before: Mapping[str, Any] | None,
    after: Mapping[str, Any] | None,
    *,
    today: datetime.date | None = None,
) -> tuple[str, ...]:
    """저장 전/후 스냅샷 → 비워야 할 family 튜플(정의 순서). broad 면 7개 전부.

    규칙(과소무효화보다 과무효화가 안전):
      * 스냅샷이 없거나 core(status·삭제·ERP·초안)가 바뀌면 → 전부(탭 소속 자체가 바뀐다).
      * 전/후 단계 중 매핑도 orders 전용도 아닌 값이 있거나, 단계가 바뀌었는데 한쪽이 매핑
        없는 단계면 → 전부(어느 탭인지 모른다. dashboard_families_for_mutation_intent 와 같은 규칙).
      * 그 밖: orders + 전/후 단계 family(단계가 바뀌었으면 history 도), 그리고
        - measurement: 실측일·지방/자가실측 값이 바뀌었거나, 전/후 실측일이 날짜 창 안.
        - shipment: 시공일·AS 방문일이 바뀌었거나, 전/후 그 날짜가 날짜 창 안.
        - construction / production: 전/후 단계가 그 숫자판이 세는 단계.
        - drawing: 도면 상태·도면 담당이 바뀜.
        - history: 검색·'내 것' 필드가 바뀜.

    Args:
        before: 저장 전 :func:`order_dashboard_cache_axes` (없으면 None → broad).
        after: 저장 후 스냅샷.
        today: 날짜 창 기준일(테스트 주입용). 생략하면 KST 오늘.

    Returns:
        무효화할 family 튜플.
    """
    if not before or not after or before.get("core") != after.get("core"):
        return ALL_DASHBOARD_FAMILIES
    families = _stage_families(before.get("stages", ()), after.get("stages", ()))
    if families is None:
        return ALL_DASHBOARD_FAMILIES
    day = today or get_today_kst()
    if _dates_touched(before, after, "measurement_dates", "measurement_flags", day):
        families.add(DASHBOARD_FAMILY_MEASUREMENT)
    if _dates_touched(before, after, "shipment_dates", "loading_date", day):
        families.add(DASHBOARD_FAMILY_SHIPMENT)
    if before.get("drawing") != after.get("drawing"):
        families.add(DASHBOARD_FAMILY_DRAWING)
    if before.get("identity") != after.get("identity"):
        families.add(DASHBOARD_FAMILY_HISTORY)
    return tuple(f for f in ALL_DASHBOARD_FAMILIES if f in families)


def _stage_families(before: Iterable[str], after: Iterable[str]) -> set[str] | None:
    """전/후 단계 때문에 비울 family. 어느 탭이 바뀔지 모르면 None(전부 비운다)."""
    stages = {*before, *after}
    moved = set(before) != set(after)
    families = {DASHBOARD_FAMILY_ORDERS}
    for stage in stages:
        family = stage_code_to_dashboard_family(stage)
        if family is not None:
            families.add(family)
        elif moved or stage not in _ORDERS_ONLY_STAGE_CODES:
            return None
    if moved:
        # 과거 이력의 단계 필터 결과가 바뀐다.
        families.add(DASHBOARD_FAMILY_HISTORY)
    if stages & CONSTRUCTION_SUMMARY_STAGE_CODES:
        families.add(DASHBOARD_FAMILY_CONSTRUCTION)
    if stages & PRODUCTION_SUMMARY_STAGE_CODES:
        families.add(DASHBOARD_FAMILY_PRODUCTION)
    return families


def _dates_touched(
    before: Mapping[str, Any], after: Mapping[str, Any], dates: str, extra: str, day: datetime.date
) -> bool:
    """날짜나 함께 보는 값이 바뀌었거나, 전/후 날짜가 화면이 담는 날짜 창에 드는지."""
    old, new = before.get(dates, ()), after.get(dates, ())
    return old != new or before.get(extra) != after.get(extra) or _any_date_in_window((*old, *new), day)
