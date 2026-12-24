"""ERP 출고 대시보드 행 보강·정렬·모바일 큐 표시 헬퍼 (Batch 3 shipment 구조-추출, 동작 보존).

`erp_shipment_dashboard()`의 목록 rows 후처리(표시 파생 필드 보강·정렬)와 모바일 v2 큐
카드 행 빌드를 분리한다. recommendation_link/as_content_text/as_material_text/
is_production_approved 판정, 정렬 키, 모바일 큐 메타 조립을 원본과 1:1 동일하게 유지한다(캐시 아님).
쿼리/패널 집계/derived는 shipment_read_model이 담당한다(한 슬라이스 한 경계).
flat 모듈(subpackage __init__ 순환 회피).
"""
from __future__ import annotations

from typing import Any

from foms.services.erp_display import _ensure_dict, manager_display_name
from foms.services.as_content_safety import as_content_html_to_text
from foms.services.shipment.packing_factory import packing_glance
from foms.services.orders.as_content_text import current_as_content_text as shipment_as_content_text
from foms.services.orders.as_log import latest_client_log_text
from foms.services.orders.as_schedule_link import SOURCE_SHIPMENT, read_link
from foms.services.orders.schedule_row_kind import (
    ROW_AS_KEEPS_UNITS_ATTR,
    ROW_AS_VISIT_TEXT_ATTR,
    ROW_AS_VISIT_TOO_ATTR,
    ROW_DAY_ATTR,
    ROW_IS_AS_ATTR,
    SHIPMENT_OPEN_STAGE_CODES,
    as_hides_main_flow,
    as_visit_text,
    is_as_status,
    row_as_visit_text,
    row_as_visit_too,
    row_is_as,
    row_kind,
)
from foms.services.shipment_read_model import shipment_kind_days
from foms.services.shipment_dashboard_helpers import (
    extract_all_construction_dates,
    extract_as_visit_dates,
    is_as_order,
    is_sales_delivery_order,
    visible_spec_units,
    _get_order_construction_date,
)
from foms.services.erp_mobile_order_display import (
    build_mobile_queue_order_row,
    build_mobile_queue_batch_context,
)
from foms.services.orders.drawing_confirm_partial import item_ref
from foms.services.shipment.load_line import load_split_by_item
from foms.services.shipment.as_note import as_note_choices, as_note_text
from foms.services.orders.drawing_factory_items import factory_by_item
from foms.services.shipment.day_load import day_places_refs
from foms.services.shipment.separate_install import as_row_view, judge_order, judge_order_span

__all__ = [
    "attach_shipment_row_kinds",
    "attach_shipment_separate",
    "drop_sales_delivery_as_rows",
    "enrich_shipment_rows",
    "shipment_load_text",
    "sort_shipment_rows",
    "build_shipment_mobile_queue_rows",
]


def attach_shipment_row_kinds(
    rows: list[Any],
    *,
    target_date: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
) -> None:
    """목록 rows 에 그날(또는 기간) 줄 종류를 붙인다 — 시공 줄인가 AS 방문 줄인가, 같은 날 AS 방문도 있는가.

    정렬 · PC 표 · 하루치 출고표 · 폰 카드가 같은 값을 읽는다(``schedule_row_kind.row_is_as``).
    날짜가 필요한 것은 본 흐름이 열렸거나 본 시공자 칸이 적힌 AS 주문뿐이라 그 주문만 일정 줄을 읽는다(그 밖은 추가 조회 없음).
    출고는 도면 · 컨펌 단계도 열림으로 본다(``SHIPMENT_OPEN_STAGE_CODES`` — 날짜 단추 수와 같은 판정이라
    "표 줄 = 단추 + AS 줄"이 맞는다).

    Args:
        rows: 출고 줄 Order 리스트(제자리에서 칸을 붙인다).
        target_date: 하루 보기의 고른 날(``YYYY-MM-DD``).
        date_from: 기간 보기 시작일(``date_to`` 와 같이 줘야 쓴다).
        date_to: 기간 보기 끝일.
    """
    use_range = bool(date_from and date_to)

    def _in_scope(dates: Any) -> set[str]:
        days = {str(d) for d in dates}
        if target_date:
            return days & {str(target_date)}
        if use_range:
            return {d for d in days if str(date_from) <= d <= str(date_to)}
        return days

    for r in rows:
        # 날짜로 가르는 AS 주문 = 본 흐름이 열렸거나 본 시공자 칸이 적힌 주문(닫힌 옛 AS 주문만 날짜와 무관하게 AS 줄).
        dated = is_as_status(r) and not as_hides_main_flow(r, SHIPMENT_OPEN_STAGE_CODES)
        cons_days = _in_scope(extract_all_construction_dates(r)) if dated else set()
        visit_days = _in_scope(extract_as_visit_dates(r)) if dated else set()
        all_cons = cons_days
        cons_days, visit_days = shipment_kind_days(r, cons_days, visit_days)  # AS 로 다시 가는 날은 AS 방문일
        kind = row_kind(r, on_construction_date=bool(cons_days), on_as_visit_date=bool(visit_days),
                        stages=SHIPMENT_OPEN_STAGE_CODES)
        setattr(r, ROW_IS_AS_ATTR, kind.is_as)
        setattr(r, ROW_AS_KEEPS_UNITS_ATTR, kind.is_as and all_cons != cons_days)
        setattr(r, ROW_DAY_ATTR, str(target_date) if target_date else (str(date_from) if use_range else None))
        # "AS 방문도"는 시공과 AS 방문이 같은 날일 때만 — 기간 보기에서 다른 날 방문까지 붙이면 그날 일로 읽힌다.
        same_day = kind.as_visit_too and bool(cons_days & visit_days)
        setattr(r, ROW_AS_VISIT_TOO_ATTR, same_day)
        # 기간 보기에서 다른 날 방문은 날짜를 붙여 알린다("AS 방문 12/14" — 사장님 12-15). 그래야 그날 일로 읽히지 않는다.
        setattr(r, ROW_AS_VISIT_TEXT_ATTR, as_visit_text(
            same_day=same_day, other_days=(visit_days - cons_days) if kind.as_visit_too else ()))


def drop_sales_delivery_as_rows(rows: list[Any]) -> list[Any]:
    """AS 줄로 뜨는 영업/택배 전달 건을 뺀다(사장님 2026-12-16 "영업전달 건은 출고 스케줄에 뜨면 안 돼").

    AS 방문일 줄은 쿼리(:func:`~foms.services.shipment_dashboard_helpers.shipment_as_visit_condition`)가 이미 빼지만,
    본 흐름이 닫힌 옛 AS 주문은 시공일 줄도 AS 줄로 뜬다 — 그 줄까지 여기서 뺀다. 시공 줄(본 흐름이 열린 주문의
    시공일)은 그대로 둔다. ``attach_shipment_row_kinds`` 뒤에 부른다.
    """
    return [r for r in rows if not (row_is_as(r) and is_sales_delivery_order(r))]


def attach_shipment_separate(
    rows: list[Any],
    *,
    sep_map: dict[str, str],
    known: Any,
    today: Any,
    target_date: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
) -> None:
    """목록 rows 에 그날(또는 기간) 별도 시공 판정(``r.shipment_separate``)을 한 번 붙인다 — 쿼리 0.

    표 · 하루치 출고표 · 폰 카드 · 이미지 저장은 이 값만 읽는다(설계서 2026-12-03-separate-install-count §7 끝).
    그날 품목은 줄에 이미 붙은 ``shipment_visible_items`` 를 쓴다(화면 품목과 같은 목록). AS 줄은 배지만 남긴다
    (답 "지금처럼 'AS n'" — :func:`~foms.services.shipment.separate_install.as_row_view`). ``attach_shipment_row_kinds`` 뒤에 부른다.

    Args:
        rows: 출고 줄 Order 리스트(제자리에서 칸을 붙인다).
        sep_map: 별도 시공 상자 지도(``separate_install.separate_map``).
        known: 설정이 아는 이름(``separate_install.known_names``) — '설정에 없는 이름'.
        today: 오늘(KST) — 지방 상차 표 꼬리('함' · '지남').
        target_date: 하루 보기의 고른 날.
        date_from: 기간 보기 시작일(``date_to`` 와 같이 줘야 쓴다).
        date_to: 기간 보기 끝일.
    """
    use_range = bool(date_from and date_to) and not target_date
    for r in rows:
        items, is_as = getattr(r, 'shipment_visible_items', None), row_is_as(r)
        if use_range:
            view = judge_order_span(r, date_from, date_to, sep_map, today=today, known=known, items=items, as_row=is_as)
        else:
            view = judge_order(r, target_date, sep_map, today=today, known=known, items=items, as_row=is_as)
        r.shipment_separate = as_row_view(view) if is_as else view


def _as_recommendation_link(r: Any, sd: Any) -> dict[str, Any] | None:
    """AS 줄의 추천 연결(출고 [×] 단추 재료). 옛 칸 우선, 없으면 기준 일정 링크(출고 [넣기] · AS 탭 매칭).

    Args:
        r: AS 주문 줄.
        sd: 주문 structured_data(dict).

    Returns:
        ``{shipment_order_id, as_order_id, as_info_id, applied_date}`` 또는 None.
    """
    # lazy import: api 레이어 상수(services→api 순환 회피, 원본 패턴 유지)
    from foms.api.shipment.recommendations import SHREC_SOURCE

    sched = sd.get("schedule") if isinstance(sd, dict) else None
    av = sched.get("as_visit") if isinstance(sched, dict) else None
    av = av if isinstance(av, dict) else {}
    sr = av.get("shipment_recommendation")
    if isinstance(sr, dict) and sr.get("source") == SHREC_SOURCE:
        sid_int = _opt_int(sr.get("shipment_order_id"))
        return {
            "shipment_order_id": sid_int,
            "as_order_id": r.id,
            "as_info_id": _opt_int(sr.get("as_info_id")),
            "applied_date": str(sr.get("applied_date") or av.get("date") or ""),
        }
    link = read_link(sd) if isinstance(sd, dict) else None
    if link and link.get("source") == SOURCE_SHIPMENT:
        sid_int = _opt_int(link.get("ref_order_id"))
        if sid_int is not None:
            return {
                "shipment_order_id": sid_int,
                "as_order_id": r.id,
                "as_info_id": None,
                "applied_date": str(av.get("date") or ""),
            }
    return None


def _opt_int(raw: Any) -> int | None:
    """느슨한 int 변환(실패 · None 은 None)."""
    try:
        return int(raw) if raw is not None else None
    except (TypeError, ValueError):
        return None


def enrich_shipment_rows(rows: list[Any]) -> None:
    """목록 rows에 표시용 파생 필드를 in-place 보강한다.

    shipment_as_recommendation_link / as_content_text / as_material_text /
    is_production_approved를 설정한다.
    """
    for r in rows:
        r.shipment_as_recommendation_link = None
        r.structured_data = _ensure_dict(r.structured_data)  # type: ignore[assignment]
        sd = r.structured_data
        r.as_content_text = ""
        r.as_material_text = ""
        # 상차 줄(설계서 2026-11-23 §4-15) — 2공장이 섞인 주문만 "상차 1공장 3개 · 2공장 2개"(고른 상차지 기준), 그 밖 None(지금 화면 그대로).
        # 이미 든 주문 JSON 만 읽는다(쿼리 0). PC 표 · 하루치 출고표 · 폰 카드가 이 값 하나를 같이 읽는다.
        r.shipment_load_text = shipment_load_text(sd, r)
        # 제품 줄 머리 칩(시안 2) — 줄의 그날 품목과 같은 차례. 2공장 장이 없는 주문 · AS 줄은 None(바이트 그대로).
        r.shipment_item_factory = shipment_item_factory(r, sd)
        # 상차지(2026-12-07 상차지 정하기) — 주문이 들르는 상차지 [1] · [2] · [1, 2](AS · 제품 없음은 []) 와 살아 있는 제품 참조 목록.
        # 주문 줄 "전부 여기서 싣기" 단추가 읽는다(템플릿 ``load_all(order_id, places, refs, size)``). 쿼리 0.
        # 줄에 그날 품목(shipment_visible_items)이 붙어 있으면 그 품목만 센다 — 시공일이 나뉜 주문에서 다른 날 제품을 건드리지 않게.
        r.load_places, r.load_refs = day_places_refs(r)

        r.as_note_text = ""
        r.as_note_choices = []
        if is_as_order(r):
            # 출고 화면 AS 내용 칸(2026-12-08) — 출고팀이 적은 글만 보인다(비면 [입력]). 고르기 목록 = 이번 AS 기록.
            r.as_note_text = as_note_text(sd)
            r.as_note_choices = as_note_choices(sd)
            r.as_content_text = shipment_as_content_text(sd)
            r.as_material_text = as_content_html_to_text(
                latest_client_log_text(sd, log_type="material"), already_sanitized=True
            )
            r.shipment_as_recommendation_link = _as_recommendation_link(r, sd)

        r.is_production_approved = False
        quests = sd.get('quests') or []
        production_quest = next((q for q in quests if q.get('stage') in ('PRODUCTION', '생산')), None)

        if production_quest:
            quest_status = production_quest.get('status', 'OPEN')
            if quest_status == 'COMPLETED':
                r.is_production_approved = True
            else:
                team_approvals = production_quest.get('team_approvals') or {}
                required_teams = production_quest.get('required_approvals') or []
                if required_teams:
                    all_approved = all(
                        (team_approvals.get(team, {}).get('approved') if isinstance(team_approvals.get(team), dict) else team_approvals.get(team))
                        for team in required_teams
                    )
                    r.is_production_approved = all_approved


def shipment_item_factory(order: Any, sd: Any, items: Any = None) -> list[dict[int, int]] | None:
    """제품 줄마다 묶인 도면의 공장(시안 2) — 줄에 붙은 그날 품목(``shipment_visible_items``)과 같은 차례의 목록.

    칸마다 ``{공장: 장수}``, 도면이 안 묶인 제품은 빈 ``{}``(칩 없음). 2공장 장이 하나도 없거나 AS 줄이면 None — 1공장뿐인 주문 ·
    AS 줄은 지금 화면 그대로. 쿼리 0(이미 든 주문 JSON). 품목 자리는 ``id()`` 로 찾는다(``item_lines`` 와 같은 방식).

    Args:
        order: 출고 줄 Order(``shipment_visible_items`` 를 붙인 줄, 또는 ``items`` 를 따로 넘긴다).
        sd: 주문 ``structured_data``.
        items: 그날 품목을 직접 넘길 때(옆 시트 라우트). 안 넘기면 줄에 붙은 값.
    """
    if not isinstance(sd, dict) or row_is_as(order):
        return None
    by_item = factory_by_item(sd)
    if not by_item:
        return None
    raw = sd.get("items") if isinstance(sd.get("items"), list) else []
    position = {id(it): i for i, it in enumerate(raw)}
    visible = [it for it in ((items if items is not None else getattr(order, "shipment_visible_items", None)) or [])
               if isinstance(it, dict)]
    out = [by_item.get(item_ref(raw, position[id(it)]), {}) if id(it) in position else {} for it in visible]
    return out if any(out) else None


def _item_factory_lines(order: Any) -> list[dict[str, Any]] | None:
    """폰 카드 제품 칸 줄(``{name, counts}``) — 그날 품목마다. 이름 끝 W 숫자 떼기는 템플릿 ``strip_product_w`` 가 한다. 제품 줄 칩이 없는 주문은 None(카드 그대로)."""
    counts = getattr(order, "shipment_item_factory", None)
    if not counts:
        return None
    visible = [it for it in (getattr(order, "shipment_visible_items", None) or []) if isinstance(it, dict)]
    return [
        {"name": str(it.get("product_name") or "").strip() or "-", "counts": c}
        for it, c in zip(visible, counts)
    ]


def shipment_load_text(sd: Any, order: Any = None) -> str | None:
    """상차 줄 글 — 제품마다 고른 상차지로 센 "상차 1공장 3개 · 2공장 1개"(``load_line.load_split_by_item``, 시공 첫 화면과 같음).

    2공장이 한 번도 안 나오는 주문 · AS 줄은 None. 출고 옆 시트도 이것을 쓴다.
    """
    split = load_split_by_item(order, sd) if isinstance(sd, dict) else None
    return split["text"] if split else None


def _as_seq_for_sort(order: Any, target_date: str | None) -> int:
    """AS 줄 순서(출고 화면에서 정한 ``shipment.as_seq``) — 그 날짜에 정한 값만, 없으면 맨 뒤(999+1)."""
    if not target_date or not row_is_as(order):
        return 1000
    sd = order.structured_data if isinstance(getattr(order, "structured_data", None), dict) else {}
    seq = (sd.get("shipment") or {}).get("as_seq") if isinstance(sd.get("shipment"), dict) else None
    if isinstance(seq, dict) and seq.get("date") == target_date:
        try:
            return int(seq.get("n"))
        except (TypeError, ValueError):
            return 1000
    return 1000


def sort_shipment_rows(rows: list[Any], target_date: str | None = None) -> None:
    """목록 rows를 AS 줄 여부→시공자→(AS 순서)→담당자→id 순으로 in-place 정렬한다(AS 줄 = 줄에 붙은 그날 줄 종류).

    ``target_date`` 를 주면 AS 줄은 같은 시공자 묶음 안에서 그날 정한 AS 순서(``shipment.as_seq``)를 먼저 따른다.
    """
    def get_manager_name_for_sort(order):
        if order.is_erp_order and order.structured_data:
            sd = order.structured_data
            erp_manager = manager_display_name(sd.get('parties'))
            if erp_manager:
                return erp_manager
        return order.manager_name or ''

    def get_construction_worker_key_for_sort(order):
        """시공자별 그룹·정렬용: 첫 번째 유효한 시공자 또는 빈 문자열."""
        if not order.is_erp_order or not order.structured_data:
            return ''
        shipment = (order.structured_data.get('shipment') or {})
        workers = shipment.get('construction_workers') or []
        for w in workers:
            w_str = str(w).strip() if w else ''
            if w_str:
                return w_str
        return ''

    rows.sort(key=lambda o: (
        1 if row_is_as(o) else 0,
        get_construction_worker_key_for_sort(o) or 'ZZZ',
        _as_seq_for_sort(o, target_date),
        get_manager_name_for_sort(o) or 'ZZZ',
        o.id
    ))


def _shipment_meta(order: Any, sd: dict[str, Any], shipment: Any, sep: Any) -> dict[str, Any]:
    """모바일 큐 카드 ``shipment_meta`` — 이미 로드된 주문 JSON 과 줄에 붙은 값만 읽는다(쿼리 0)."""
    drawing_managers = [
        str(value).strip()
        for value in (shipment.get("drawing_managers") or [])
        if str(value or "").strip()
    ]
    if not drawing_managers and shipment.get("drawing_manager"):
        drawing_managers = [str(shipment.get("drawing_manager")).strip()]
    construction_workers = [
        str(value).strip()
        for value in (shipment.get("construction_workers") or [])
        if str(value or "").strip()
    ]
    site_extra = []
    for value in (shipment.get("site_extra") or []):
        if isinstance(value, dict):
            text_value = str(value.get("text") or "").strip()
        else:
            text_value = str(value or "").strip()
        if text_value:
            site_extra.append(text_value)
    # D: 패킹 카운터 파생(추가 쿼리 없음 — 이미 로드된 sd.shipment.packing만). 없으면 present=False.
    _packing = shipment.get("packing")
    _packing_items = _packing.get("items") if isinstance(_packing, dict) else None
    _packing_present = isinstance(_packing_items, list) and len(_packing_items) > 0
    # P6: 출발 보고(상차 완료) 여부 — departed_at 존재 시 카드 라벨을 "출발 보고됨" 배지로 전환.
    _packing_departed = bool(_packing.get("departed_at")) if isinstance(_packing, dict) else False
    return {
        "construction_time": shipment.get("construction_time") or (((sd.get("schedule") or {}).get("construction") or {}).get("time")) or "",
        "drawing_managers": drawing_managers,
        "construction_workers": construction_workers,
        "site_extra": site_extra,
        # 선택 날짜에 출고되는 품목 기준(라우트가 부착한 shipment_visible_items).
        # 미부착이면 전 품목 합 — PC 그리드/KPI와 같은 규칙.
        "spec_units": visible_spec_units(order),
        # 카드 종류 = 그날 줄 종류(본 흐름이 열린 AS 주문의 시공일 카드는 시공 카드).
        "is_as": row_is_as(order),
        "as_visit_too": row_as_visit_too(order),
        "as_visit_text": row_as_visit_text(order),
        "as_content_text": getattr(order, "as_content_text", "") or "",
        "recommendation_link": getattr(order, "shipment_as_recommendation_link", None),
        # 모바일 큐·태블릿 그리드 표시용 파생(추가 쿼리 없음 — 이미 로드된 structured_data/scheduled_date만 사용).
        # primary_date: 대표 시공일(AS 줄은 as_visit 방문일) → 날짜 그룹 헤더 키. schedule_dates
        # 지연로딩을 피하려 SSOT(sd.schedule.*) + scheduled_date 컬럼만 읽는다(N+1 가드 준수).
        "primary_date": (
            str(((sd.get("schedule") or {}).get("as_visit") or {}).get("date") or "")
            if row_is_as(order)
            else (_get_order_construction_date(order) or "")
        ),
        # sales_delivery(영업택배): structured_data.shipment.sales_delivery is True 계약(field_update.py와 동일).
        "sales_delivery": shipment.get("sales_delivery") is True,
        # D: 패킹 진행 파생(패킹 N/M 라벨·배지 SSOT — v2 큐).
        "packing_present": _packing_present,
        "packing_total": len(_packing_items) if _packing_present else 0,
        "packing_checked": (
            sum(1 for it in _packing_items if isinstance(it, dict) and it.get("checked"))
            if _packing_present
            else 0
        ),
        # P6: 출발 보고 완료 여부(카드 라벨을 "출발 보고됨"으로 전환).
        "packing_departed": _packing_departed,
        # 패킹 공장마다(설계서 2026-11-23 '승인 때 고친 것' 6) — 2공장 장이 섞인 주문만 {text, present, …}, 그 밖 None(지금 카드 그대로).
        "packing_split": packing_glance(sd),
        # 협력사 주문 "입금 대기"(설계서 2026-11-03-partner-statement §5.7) — 라우트가 행에 붙인 값(PC 표 · 태블릿과 같은 값).
        "partner_payment_pending": bool(getattr(order, "partner_payment_pending", False)),
        # '잔금 완료' 배지(사장님 2026-12-24) — 라우트가 행에 붙인 값. 볼 수 없는 사람은 None.
        "balance_paid": getattr(order, "balance_paid", None),
        # 상차 줄(§4-15) — enrich_shipment_rows 가 붙인 값. 카드 dl 한 줄은 "상차" 칸 + 뒤 글(load_detail).
        "load_text": getattr(order, "shipment_load_text", None),
        "load_detail": (getattr(order, "shipment_load_text", None) or "")[len("상차 "):],
        # 제품 줄 칩(시안 2) — 카드 제품 칸 줄마다 {공장: 장수}. 2공장 장이 없으면 None(지금 카드 그대로).
        "item_factory": getattr(order, "shipment_item_factory", None),
        "item_factory_lines": _item_factory_lines(order),
        # 상차지(2026-12-07) — enrich_shipment_rows 가 붙인 값(없으면 빈 목록).
        "load_places": list(getattr(order, "load_places", None) or []),
        "load_refs": list(getattr(order, "load_refs", None) or []),
        # 별도 시공 — 별도 카드(청록 테두리) · 같이 든 주문 자수 "(우리 9.0 · 별도 7.0)".
        "separate": bool(sep is not None and sep.separate),
        "split_units": bool(sep is not None and sep.split_units),
        "separate_units": (sep.separate_units if sep is not None else 0.0),
    }


def build_shipment_mobile_queue_rows(
    db, rows: list[Any], current_user, *, mobile_v2_active: bool
) -> list[dict[str, Any]]:
    """모바일 v2 활성 시 목록 rows로 모바일 큐 카드 행을 만든다.

    mobile_v2_active가 False면 빈 리스트를 반환한다(원본 동작 동일).
    """
    mobile_queue_rows: list[dict[str, Any]] = []
    if mobile_v2_active:
        batch_ctx = build_mobile_queue_batch_context(db, rows, drawing_preview_only=True)
        for order in rows:
            row = build_mobile_queue_order_row(db, order, current_user, batch_ctx=batch_ctx)
            sd = order.structured_data if isinstance(order.structured_data, dict) else {}
            shipment = sd.get("shipment") or {}
            row["customer_name"] = row.get("customer_name") or order.customer_name or "-"
            if row["customer_name"] == "-":
                row["customer_name"] = order.customer_name or "-"
            row["phone"] = row.get("phone") if row.get("phone") not in (None, "", "-") else (order.phone or "-")
            row["address"] = row.get("address") if row.get("address") not in (None, "", "-") else (order.address or "-")
            row["manager_name"] = row.get("manager_name") if row.get("manager_name") not in (None, "", "-") else (order.manager_name or "-")
            row["orderer_name"] = row.get("orderer_name") or getattr(order, "orderer_name", None)
            row["product_subtitle"] = row.get("product_subtitle") or (getattr(order, "product", None) or "")
            # 별도 시공(설계서 2026-12-03-separate-install-count §8.1 폰 지금 카드) — 라우트가 줄에 붙인 판정만 읽는다.
            # 카드 위 줄 종류 배지는 공용 카드 매크로가 row["separate_badges"] 로 그린다(다른 화면 줄엔 키가 없어 무변경).
            _sep = getattr(order, "shipment_separate", None)
            if _sep is not None and _sep.badges:
                row["separate_badges"] = [{"k": k, "label": label} for k, label in _sep.badges]
            row["shipment_meta"] = _shipment_meta(order, sd, shipment, _sep)
            mobile_queue_rows.append(row)
    return mobile_queue_rows
