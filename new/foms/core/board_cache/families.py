"""캐시를 함께 비우는 목록 묶음과, 단계 · 일정에 따라 비울 묶음을 고르는 규칙."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any, Final

# family 문자열 = build_dashboard_cache_key(page=...) 의 page 인자와 1:1. 오타 시
# 무효화 누락 → stale 버그이므로 항상 이 상수를 통해서만 참조한다.
DASHBOARD_FAMILY_ORDERS: Final[str] = "orders"
DASHBOARD_FAMILY_MEASUREMENT: Final[str] = "measurement"
DASHBOARD_FAMILY_SHIPMENT: Final[str] = "shipment"
DASHBOARD_FAMILY_CONSTRUCTION: Final[str] = "construction"
DASHBOARD_FAMILY_HISTORY: Final[str] = "history"
DASHBOARD_FAMILY_PRODUCTION: Final[str] = "production"
DASHBOARD_FAMILY_DRAWING: Final[str] = "drawing"

ALL_DASHBOARD_FAMILIES: Final[tuple[str, ...]] = (
    DASHBOARD_FAMILY_ORDERS,
    DASHBOARD_FAMILY_MEASUREMENT,
    DASHBOARD_FAMILY_SHIPMENT,
    DASHBOARD_FAMILY_CONSTRUCTION,
    DASHBOARD_FAMILY_HISTORY,
    DASHBOARD_FAMILY_PRODUCTION,
    DASHBOARD_FAMILY_DRAWING,
)

# 첨부(OrderAttachment) mutation 시 무효화할 family 집합.
#
# 근거(각 family read-model/대시보드가 첨부를 실제로 읽는지 코드로 확정):
#   - orders: dashboard_read_model.compute_orders_attachment_assignee_maps 가
#     OrderAttachment 카운트 집계 + 모바일 큐 미리보기(batch_resolve_queue_attachment_preview_items).
#   - measurement: erp_product_items.build_product_items_for_orders 가 measurement/
#     measure_photo/photo 첨부를 조회, 모바일 큐 행이 첨부 카운트·미리보기 사용.
#   - construction: construction_dashboard_display / construction_read_model 이
#     OrderAttachment 미리보기·카운트 조회.
#   - production: production_read_model.fetch_production_attachment_counts +
#     production_dashboard_display has_media.
#   - drawing: drawing_workbench_display 가 OrderAttachment.thumbnail_key 조회.
#   - shipment: 목록은 첨부를 읽지 않지만 아래 원칙에 따라 포함.
#   - history: history_read_model / history 라우트에 첨부 read 없음 → 제외.
# 애매하면 포함(과무효화 > 과소무효화) 원칙을 따른다.
ATTACHMENT_DASHBOARD_FAMILIES: Final[frozenset[str]] = frozenset(
    {
        DASHBOARD_FAMILY_ORDERS,
        DASHBOARD_FAMILY_MEASUREMENT,
        DASHBOARD_FAMILY_SHIPMENT,
        DASHBOARD_FAMILY_CONSTRUCTION,
        DASHBOARD_FAMILY_PRODUCTION,
        DASHBOARD_FAMILY_DRAWING,
    }
)

# erp_stage_code(=workflow.stage) → 해당 단계 주문이 나타나는 도메인 대시보드 family.
# 값 SSOT: foms.services.orders.erp_policy_constants.STAGE_LABELS /
# STAGE_NAME_TO_CODE(코드=RECEIVED/MEASURE/DRAWING/CONFIRM/PRODUCTION/CONSTRUCTION/
# CS/COMPLETED/AS/AS_RECEIVED/AS_COMPLETED). 매핑 없는 stage는 폴백(broad)로 처리한다.
_STAGE_CODE_TO_FAMILY: Final[dict[str, str]] = {
    "MEASURE": DASHBOARD_FAMILY_MEASUREMENT,
    "DRAWING": DASHBOARD_FAMILY_DRAWING,
    "CONFIRM": DASHBOARD_FAMILY_PRODUCTION,
    "PRODUCTION": DASHBOARD_FAMILY_PRODUCTION,
    "CONSTRUCTION": DASHBOARD_FAMILY_CONSTRUCTION,
    "CS": DASHBOARD_FAMILY_CONSTRUCTION,
    "AS": DASHBOARD_FAMILY_CONSTRUCTION,
    "AS_RECEIVED": DASHBOARD_FAMILY_CONSTRUCTION,
    "AS_COMPLETED": DASHBOARD_FAMILY_HISTORY,
    "COMPLETED": DASHBOARD_FAMILY_HISTORY,
    # 운영 데이터에 한글 stage 값이 실재한다(근거: production_read_model.py 기본 필터가
    # '"고객컨펌"/"생산"/"시공"'과 영문 코드를 이중으로 매칭). 미등록 시 해당 주문은 매번
    # broad 폴백으로 빠져 스코프 무효화 실효가 반감된다. 검증된 값만 등록(그 외 한글
    # stage는 폴백 유지 — 오매핑보다 broad가 안전).
    "고객컨펌": DASHBOARD_FAMILY_PRODUCTION,
    "생산": DASHBOARD_FAMILY_PRODUCTION,
    "시공": DASHBOARD_FAMILY_CONSTRUCTION,
}


def stage_code_to_dashboard_family(stage_code: str | None) -> str | None:
    """erp_stage_code(=workflow.stage) → 도메인 대시보드 family. 미매핑이면 None.

    None 반환은 호출부가 "안전하게 broad" 폴백을 택하라는 신호다(값 미상 = stale 최악).
    """
    if not stage_code:
        return None
    return _STAGE_CODE_TO_FAMILY.get(str(stage_code).strip().upper())


#: 일정 종류(``OrderScheduleDate.kind``) → 그 날짜를 읽는 캐시 family.
#: 근거: 실측일 = 실측 패널·목록, orders/생산 숫자판 D-4(``_erp_alerts`` measurement_d4).
#: 시공일 = 출고 패널, 시공 D-3·생산 D-2 숫자판, orders 숫자판·관제탑. AS 방문일 = 출고 패널
#: (AS 상태 주문), orders 관제탑. 시공 숫자판은 날짜 표시단계를 쓰므로 세 종류 모두에 넣는다.
#: 실측일·시공일 문자열은 과거 이력 검색 대상이기도 하다(``erp_order_dashboard_search_predicate``
#: 의 schedule.*.date) → history. 도면 캐시(접수순 id 목록)는 일정 날짜를 담지 않는다.
_SCHEDULE_KIND_FAMILIES: Final[dict[str, tuple[str, ...]]] = {
    "measurement": (
        DASHBOARD_FAMILY_ORDERS,
        DASHBOARD_FAMILY_MEASUREMENT,
        DASHBOARD_FAMILY_CONSTRUCTION,
        DASHBOARD_FAMILY_HISTORY,
        DASHBOARD_FAMILY_PRODUCTION,
    ),
    "construction": (
        DASHBOARD_FAMILY_ORDERS,
        DASHBOARD_FAMILY_SHIPMENT,
        DASHBOARD_FAMILY_CONSTRUCTION,
        DASHBOARD_FAMILY_HISTORY,
        DASHBOARD_FAMILY_PRODUCTION,
    ),
    "as_visit": (
        DASHBOARD_FAMILY_ORDERS,
        DASHBOARD_FAMILY_SHIPMENT,
        DASHBOARD_FAMILY_CONSTRUCTION,
    ),
    "remake_visit": (
        DASHBOARD_FAMILY_ORDERS,
        DASHBOARD_FAMILY_SHIPMENT,
        DASHBOARD_FAMILY_CONSTRUCTION,
    ),
    # 닫힌 재시공의 재방문 날 — 정산만 읽고 어느 화면 캐시에도 안 실린다.
    "remake_done": (),
}


def dashboard_families_for_schedule_change(
    kinds: Iterable[str], *, item_level: bool = False
) -> tuple[str, ...]:
    """바뀐 일정 종류 → 비워야 할 family 튜플. 모르는 종류가 섞이면 전부.

    Args:
        kinds: 바뀐 ``OrderScheduleDate.kind`` 들.
        item_level: 품목별 날짜(``item_index`` 있는 행)가 바뀌었는가. 품목 날짜는 품목
            dict 안에 있고, 실측 제품 목록 DTO(``measurement_product_items_build``)가 품목
            dict 를 통째로 싣는다 → 실측 family 도 비운다.

    Returns:
        무효화할 family 튜플(정의 순서).
    """
    families: set[str] = set()
    for kind in kinds:
        mapped = _SCHEDULE_KIND_FAMILIES.get(str(kind or ""))
        if mapped is None:
            return ALL_DASHBOARD_FAMILIES
        families.update(mapped)
    if item_level and families:
        families.add(DASHBOARD_FAMILY_MEASUREMENT)
    return tuple(f for f in ALL_DASHBOARD_FAMILIES if f in families)


# session.info 에 쌓는 intent 키. revision.execute_order_mutation 이 채우고,
# after_commit 리스너가 소비(pop)한다. 커밋 실패/롤백 시 소비자가 돌지 않으므로
# 무효화도 일어나지 않는다(정확한 시점 = commit 성공 직후).
MUTATION_CACHE_INTENT_KEY: Final[str] = "foms_dashcache_mutation_intent"


def dashboard_families_for_mutation_intent(intent: Mapping[str, Any]) -> tuple[str, ...]:
    """mutation intent → 무효화할 dashboard family 튜플.

    intent 형태: ``{"broad": bool, "stages": [stage_code|None, ...]}``.

    규칙(과소무효화보다 과무효화가 안전):
      * ``broad`` 표식(삭제/복원 등 전 탭 전이) → 전체 family.
      * 단계가 **바뀐** mutation 인데 before/after 중 매핑 없는 stage가 있으면 → 전체
        (어느 탭으로 갔는지 모르면 stale 이 최악).
      * 그 외 → ``orders`` + 관련된 stage family.

    Args:
        intent: ``execute_order_mutation`` 이 session.info 에 쌓은 intent.

    Returns:
        무효화 대상 family 튜플(중복 제거, 정의 순서 유지).
    """
    if intent.get("broad"):
        return ALL_DASHBOARD_FAMILIES
    stages = list(intent.get("stages") or [])
    mapped = {stage_code_to_dashboard_family(s) for s in stages}
    changed = len({(s or "") for s in stages}) > 1
    if changed and None in mapped:
        return ALL_DASHBOARD_FAMILIES
    families = {DASHBOARD_FAMILY_ORDERS} | {m for m in mapped if m}
    return tuple(f for f in ALL_DASHBOARD_FAMILIES if f in families)
