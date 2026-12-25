"""단계의 앞뒤를 가리고 건너뛰어도 되는지 본다."""

from __future__ import annotations

from typing import Any, Optional

from foms.areas.order_rules.service.order_flags import is_erp_order_record
from foms.areas.order_rules.service.policy_constants import STAGE_LABELS, STAGE_NAME_TO_CODE
from models import Order

# 메인 파이프라인만 (AS_*/DELETED/레거시 제외). structured PUT 가드와 동일.
STAGE_FORWARD_RANK: dict[str, int] = {
    "RECEIVED": 0,
    "주문접수": 0,
    "MEASURE": 1,
    "실측": 1,
    "DRAWING": 2,
    "도면": 2,
    "CONFIRM": 3,
    "고객컨펌": 3,
    "PRODUCTION": 4,
    "생산": 4,
    "CONSTRUCTION": 5,
    "시공": 5,
    "CS": 6,
    "COMPLETED": 7,
    "완료": 7,
}

MAIN_PIPELINE_CODES: tuple[str, ...] = (
    "RECEIVED",
    "MEASURE",
    "DRAWING",
    "CONFIRM",
    "PRODUCTION",
    "CONSTRUCTION",
    "CS",
    "COMPLETED",
)

#: 강제 변경이 갈 수 있는 목표 전부(ADMIN-OVERRIDE-01). 메인 8단계는 기존 그대로이고,
#: AS 3종·DELETED 는 **ADMIN + admin_override** 가 있어야 하며 raw stage 쓰기가 아니라
#: 각 축 서비스(as_cycle_service·trash_mirror)를 태운다.
OVERRIDE_TARGET_CODES: tuple[str, ...] = MAIN_PIPELINE_CODES + (
    "AS_RECEIVED",
    "AS",
    "AS_COMPLETED",
    "DELETED",
)

#: 강제 변경 목표 코드 → AS 축(state_axes.read_as_status) 값.
AS_TARGET_TO_AXIS: dict[str, str] = {
    "AS_RECEIVED": "RECEIVED",
    "AS": "IN_PROGRESS",
    "AS_COMPLETED": "COMPLETED",
}
OVERRIDE_ALLOWED_ROLES: frozenset[str] = frozenset({"ADMIN", "MANAGER"})

OVERRIDE_BLOCK_MESSAGE = (
    "단계 역행/건너뛰기는 「단계 강제 변경」에서 사유·확인 후 진행하세요."
)

#: 일반 상태 쓰기(단건·일괄·필드)가 하지 않는 인접 전진 — 전용 버튼만 쓴다(Q1, 2a-2).
DEDICATED_COMMAND_MOVES: frozenset[tuple[str, str]] = frozenset(
    {("DRAWING", "CONFIRM"), ("CONFIRM", "PRODUCTION")}
)

DEDICATED_COMMAND_MESSAGE = (
    "이 단계 이동은 전용 버튼(고객컨펌 완료 / 생산으로 넘기기)으로만 합니다. "
    "관리자는 주문 상세의 그 버튼에서 사유를 적고 진행할 수 있습니다."
)

#: AS overlay 상태 집합. 주문 화면 · 출고판 · 보드의 AS 표시가 이 status 글을 읽는다 — 메인 파이프라인 코드로
#: 덮으면 AS 기록이 살아 있어도 그 표시가 사라진다(2026-08-14 운영 사고: 일괄 완료처리 55건의 AS 표시 증발).
#: 일괄 변경은 그래서 AS 주문을 기본으로 뺀다. 포함해 바꾸면 열린 AS(접수 · 처리 중)는 표시가 남고
#: (:func:`apply_stage_override`), 끝난 AS(완료)의 표시는 본공정 글로 바뀐다.
AS_OVERLAY_STATUSES: frozenset[str] = frozenset({"AS", "AS_RECEIVED", "AS_COMPLETED"})

AS_OVERLAY_BLOCK_MESSAGE = (
    "AS 접수/완료 상태 주문은 일괄 변경에서 제외했습니다. "
    "포함해서 바꾸면 접수 · 처리 중인 AS 표시는 그대로 남고, 완료된 AS 표시는 본공정 상태로 바뀝니다."
)


def as_overlay_status(order: Order) -> str:
    """주문이 AS overlay 상태면 그 status 코드, 아니면 빈 문자열.

    ``workflow.stage`` 가 아니라 **``order.status``** 를 본다 — AS 접수된 주문의
    workflow.stage 는 MEASURE 등 메인 코드로 남아 있어(두 축 분리) stage 만 보면
    AS overlay 를 놓친다.

    Args:
        order: 대상 주문(ORM 또는 status 속성을 가진 객체).

    Returns:
        ``'AS'``/``'AS_RECEIVED'``/``'AS_COMPLETED'`` 중 하나, 아니면 ``''``.
    """
    status = str(getattr(order, "status", None) or "").strip()
    return status if status in AS_OVERLAY_STATUSES else ""


def stage_forward_rank(raw: Any) -> int:
    """workflow.stage / status 전방 순위. 메인 파이프라인 외·미지 = -1."""
    text = str(raw or "").strip()
    if not text:
        return -1
    if text in STAGE_FORWARD_RANK:
        return STAGE_FORWARD_RANK[text]
    mapped = STAGE_NAME_TO_CODE.get(text)
    if mapped and mapped in STAGE_FORWARD_RANK:
        return STAGE_FORWARD_RANK[mapped]
    if text in STAGE_LABELS and text in STAGE_FORWARD_RANK:
        return STAGE_FORWARD_RANK[text]
    return -1


def normalize_main_stage(raw: Any) -> Optional[str]:
    """메인 파이프라인 코드로 정규화. 불가하면 None."""
    text = str(raw or "").strip()
    if not text:
        return None
    if text in MAIN_PIPELINE_CODES:
        return text
    mapped = STAGE_NAME_TO_CODE.get(text)
    if mapped in MAIN_PIPELINE_CODES:
        return mapped
    if text in STAGE_FORWARD_RANK:
        # 한글 라벨 키 → 코드
        for code in MAIN_PIPELINE_CODES:
            if STAGE_FORWARD_RANK.get(code) == STAGE_FORWARD_RANK[text]:
                return code
    return None


def normalize_override_target(raw: Any) -> Optional[str]:
    """강제 변경 목표를 :data:`OVERRIDE_TARGET_CODES` 코드로 정규화한다. 불가하면 None.

    AS 3종·DELETED 는 대문자 코드 그대로만 받고(한글 별칭 없음), 메인 8단계는 기존
    :func:`normalize_main_stage` 가 한글 라벨까지 받아 준다.

    Args:
        raw: 요청의 ``to_stage`` 원값.

    Returns:
        목표 코드, 알 수 없으면 None.
    """
    text = str(raw or "").strip()
    if not text:
        return None
    upper = text.upper()
    if upper in AS_TARGET_TO_AXIS or upper == "DELETED":
        return upper
    return normalize_main_stage(text)


def classify_stage_move(from_stage: Any, to_stage: Any) -> str:
    """이동 모드: same | advance | regress | skip | jump."""
    from_code = normalize_main_stage(from_stage)
    to_code = normalize_main_stage(to_stage)
    if from_code and to_code and from_code == to_code:
        return "same"
    from_rank = stage_forward_rank(from_stage if from_code is None else from_code)
    to_rank = stage_forward_rank(to_stage if to_code is None else to_code)
    if from_rank < 0 or to_rank < 0:
        return "jump"
    if to_rank < from_rank:
        return "regress"
    if to_rank == from_rank + 1:
        return "advance"
    if to_rank > from_rank + 1:
        return "skip"
    return "same"


def requires_privileged_override(from_stage: Any, to_stage: Any) -> bool:
    """ERP 메인 파이프라인끼리 역행·비인접 전진이면 True.

    한쪽이라도 메인 파이프라인 밖(AS_*/레거시)이면 False — 기존 status API 유지.
    """
    from_code = normalize_main_stage(from_stage)
    to_code = normalize_main_stage(to_stage)
    if from_code is None or to_code is None:
        return False
    mode = classify_stage_move(from_code, to_code)
    return mode in ("regress", "skip", "jump")


def requires_dedicated_command(from_stage: Any, to_stage: Any) -> bool:
    """정규화 후(한글 단계값 포함) DRAWING→CONFIRM 또는 CONFIRM→PRODUCTION 이면 True.

    이 두 이동은 도면 수령·고객 컨펌을 확인하는 전용 버튼만 한다. 일반 상태 쓰기로 넘기면
    도면 게이트·퀘스트 게이트를 통째로 건너뛴다(C21 반박 정정 3).
    """
    pair = (normalize_main_stage(from_stage), normalize_main_stage(to_stage))
    return pair in DEDICATED_COMMAND_MOVES


def is_production_complete_move(from_stage: Any, to_stage: Any) -> bool:
    """정규화 후(한글 단계값 포함) PRODUCTION → CONSTRUCTION(= 제작 완료와 같은 이동)이면 True."""
    return (normalize_main_stage(from_stage), normalize_main_stage(to_stage)) == ("PRODUCTION", "CONSTRUCTION")


def current_stage_for_order(order: Order) -> str:
    """ERP면 workflow.stage 우선, 없으면 order.status."""
    status = str(getattr(order, "status", None) or "").strip()
    if not is_erp_order_record(order):
        return status
    sd = getattr(order, "structured_data", None)
    if isinstance(sd, dict):
        wf = sd.get("workflow")
        if isinstance(wf, dict):
            stage = str(wf.get("stage") or "").strip()
            if stage:
                return stage
    return status


def structured_measurement_date(sd: Any) -> str:
    """``schedule.measurement.date`` 원문을 공백 제거해 반환한다(없으면 빈 문자열).

    Args:
        sd: 대상 structured_data(딕셔너리가 아니면 빈 문자열).

    Returns:
        실측일 문자열, 없으면 ``''``.
    """
    if not isinstance(sd, dict):
        return ""
    schedule = sd.get("schedule")
    measurement = schedule.get("measurement") if isinstance(schedule, dict) else None
    if not isinstance(measurement, dict):
        return ""
    return str(measurement.get("date") or "").strip()


def override_pins_stage(sd: Any, stage: str) -> bool:
    """명시적 override 가 지금 단계를 고정하고 있는지 판정한다.

    ``apply_stage_override`` 가 남긴 ``workflow.stage_override`` 표식이
    (1) 지금 단계와 같은 단계를 가리키고 (2) 그때의 실측일 상황이 지금과 같을 때만 참이다.
    단계가 그 뒤로 움직였거나 실측일이 바뀌었으면 표식은 무효다(자동 동기화 재개).

    Args:
        sd: 대상 structured_data.
        stage: 지금 단계 코드(정규화된 메인 파이프라인 코드).

    Returns:
        자동 단계 동기화를 건너뛰어야 하면 True.
    """
    if not isinstance(sd, dict):
        return False
    workflow = sd.get("workflow")
    marker = workflow.get("stage_override") if isinstance(workflow, dict) else None
    if not isinstance(marker, dict):
        return False
    if normalize_main_stage(marker.get("stage")) != normalize_main_stage(stage):
        return False
    return str(marker.get("measurement_date") or "").strip() == structured_measurement_date(sd)
