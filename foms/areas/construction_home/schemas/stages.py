"""시공 화면이 보는 단계 묶음 · 한 번에 읽는 줄 수 · 기다리는 단계의 이름표."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Query

from foms.services.orders.erp_policy_constants import STAGE_NAME_TO_CODE

CONSTRUCTION_DASHBOARD_PAGE_SIZE = 50
CONSTRUCTION_BROWSE_CAP = 300
CONSTRUCTION_SEARCH_CAP = 500

#: 시공 화면에 드는 단계 코드. 화면에 보이는 단계(construction_display_stage)와 짝이 맞아야 한다:
#: 시공대기 · 시공중은 ACTIVE, 시공완료는 DONE.
CONSTRUCTION_ACTIVE_STAGE_CODES = ['CONSTRUCTION', '시공', 'CONSTRUCTING']
CONSTRUCTION_DONE_STAGE_CODES = ['COMPLETED', '완료', 'AS_WAIT', 'CS']
CONSTRUCTION_ALL_STAGE_CODES = CONSTRUCTION_ACTIVE_STAGE_CODES + CONSTRUCTION_DONE_STAGE_CODES


def capped_list_total(list_query: Query, *, cap: int) -> int:
    """줄을 읽지 않고 수만 센다. ``cap`` 을 넘으면 ``cap`` 이다."""
    return min(int(list_query.order_by(None).count()), cap)


def list_sort_for_stage(f_stage: str, sort: str = '', sort_dir: str = 'asc') -> dict[str, str]:
    """목록 정렬 — 시공완료 칩은 정렬을 고르지 않았으면 시공일 최근순이다.

    접수 최신순이면 오래전에 접수해 어제 끝낸 집이 뒤쪽으로 밀려 완료 내역에서 안 보인다.
    사람이 머리 칸을 눌러 고른 정렬은 그대로 둔다.
    """
    if f_stage == "시공완료" and not sort:
        return {"sort": "construction_date", "sort_dir": "desc"}
    return {"sort": sort, "sort_dir": sort_dir}


#: 생산에 아직 안 넘어간 단계(주문접수 · 실측 · 도면 · 고객컨펌 — 이름 · 코드 둘 다, 옛 주문은 이름으로 적혀 있다).
#: 출고팀이 시공일을 잡았으면 여기 머문 집도 시공 화면에 "도면 대기"로 보인다.
DRAWING_WAIT_STAGE_CODES: tuple[str, ...] = tuple(
    v for name in ("주문접수", "실측", "도면", "고객컨펌") for v in (name, STAGE_NAME_TO_CODE[name]))
DRAWING_WAIT_LABEL = "도면 대기"

#: 시공일만 잡히면 PC 목록에 더하는 단계 — 생산 전(도면 대기 · 실측 대기) + 생산.
PC_WAIT_STAGE_CODES: tuple[str, ...] = DRAWING_WAIT_STAGE_CODES + ("생산", STAGE_NAME_TO_CODE["생산"])

#: 그 가운데 실측 전(주문접수 · 실측)에 머문 집은 "실측 대기"로 보인다 — 시작 막힘 · 색은 "도면 대기"와 같다.
MEASURE_WAIT_STAGE_CODES: tuple[str, ...] = tuple(
    v for name in ("주문접수", "실측") for v in (name, STAGE_NAME_TO_CODE[name]))
MEASURE_WAIT_LABEL = "실측 대기"

#: 생산 전에 머문 집 줄에 붙는 단계 글 둘 — 같은 갈래(시작 막힘 · 노랑 바탕 · drawwait)로 다룬다.
WAIT_LABELS: tuple[str, ...] = (DRAWING_WAIT_LABEL, MEASURE_WAIT_LABEL)


def wait_label_for_stage(stage_code: Any) -> str:
    """생산 전 단계 코드(이름 · 코드 둘 다) → 줄 단계 글. 접수 · 실측 = 실측 대기, 도면 · 고객컨펌 = 도면 대기, 그 밖 = 빈 글."""
    code = str(stage_code or "").strip().upper()
    if code in MEASURE_WAIT_STAGE_CODES:
        return MEASURE_WAIT_LABEL
    return DRAWING_WAIT_LABEL if code in DRAWING_WAIT_STAGE_CODES else ""


def construction_stage_badge_modifier(stage: str | None) -> str:
    """줄에 보이는 단계 글(``시공중`` · ``시공완료`` 따위)에 맞는 단계 표시의 CSS 꼬리 이름을 준다."""
    label = (stage or "").strip()
    if label == "시공완료":
        return "--completed"
    return "--construction"
