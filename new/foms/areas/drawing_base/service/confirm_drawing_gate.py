"""도면 때문에 다음 단계를 막을지 가리는 규칙."""

from __future__ import annotations

from typing import Any, Iterable, NamedTuple, Optional

from foms.services.orders.erp_policy_constants import STAGE_NAME_TO_CODE

__all__ = [
    "DRAWING_GATED_COMMANDS",
    "DRAWING_STATUS_CODE",
    "GateBlock",
    "PER_DRAWING_STAGES",
    "confirm_exit_block",
    "drawing_revision_in_progress",
    "effective_drawing_status",
    "is_confirm_stage",
    "last_revision_request",
    "normalize_stage_code",
    "per_drawing_stage",
    "production_block_reason",
    "production_drawing_badge",
    "production_start_block",
    "revision_in_flight_block",
    "revision_request_target_keys",
    "revision_status_block",
    "stage_override_drawing_warning",
    "targeted_revision_request",
]

#: 영업의 수정 요청이 가리킨 도면만 막는 단계(고객 컨펌 단계의 요청은 지금처럼 통째로 막는다).
PER_DRAWING_STAGES: tuple[str, ...] = ("PRODUCTION", "CONSTRUCTION")

#: 막았을 때의 오류 코드(``admin_override.GATE_DRAWING_STATUS`` 와 같은 글자).
DRAWING_STATUS_CODE = "DRAWING_STATUS"

#: 단계를 옮기는 처리가 줄을 잠근 채로 도면을 한 번 더 확인하는 명령(한 겹 더 막는 것).
DRAWING_GATED_COMMANDS: frozenset[str] = frozenset({"CUSTOMER_CONFIRM", "PRODUCTION_START"})
_REVISION_IN_FLIGHT = ("RETURNED", "TRANSFERRED")

_SALES_REASONS = {
    "RETURNED": "도면 수정 요청이 진행 중입니다. 수정본을 받아 [고객컨펌 완료]를 누르세요.",
    "TRANSFERRED": "새로 전달된 도면의 고객컨펌이 아직 끝나지 않았습니다. 도면을 확인하고 [고객컨펌 완료]부터 눌러 주세요.",
}
_SALES_REASON_DEFAULT = "고객컨펌 완료 기록이 없습니다. 도면 전달과 [고객컨펌 완료]를 먼저 해 주세요."

_PRODUCTION_REASONS = {
    "RETURNED": "도면 수정 중이라 아직 제작을 시작할 수 없어요. 영업 담당({names})이 새 도면의 고객컨펌을 마치면 시작할 수 있어요.",
    "TRANSFERRED": "새 도면이 도착했지만 영업 담당({names})이 아직 고객컨펌을 마치지 않았어요. 마치면 시작할 수 있어요.",
}
_PRODUCTION_REASON_DEFAULT = "고객컨펌 완료 기록이 없어 제작을 시작할 수 없어요. 영업 담당({names})에게 고객컨펌 완료를 요청해 주세요."

_BADGE_TITLES = {
    "RETURNED": "도면 수정요청이 진행 중입니다. 새 도면의 고객컨펌이 끝날 때까지 옛 도면으로 만들지 마세요.",
    "TRANSFERRED": "수정된 도면이 도착했지만 영업 담당이 아직 고객컨펌을 마치지 않았습니다.",
}
_STATUS_WORDS = {"RETURNED": "수정 중", "TRANSFERRED": "수령 전"}
_PRODUCTION_AND_AFTER = ("PRODUCTION", "CONSTRUCTION", "CS", "COMPLETED")


class GateBlock(NamedTuple):
    """막힌 판정. 코드, 영업에게 보일 까닭, 그때의 도면 상태를 담는다."""

    code: str
    reason: str
    drawing_status: str


def normalize_stage_code(raw: Any) -> str:
    """단계 값(영문 코드 · 한글 이름)을 영문 코드로 맞춘다. 운영 자료에는 '고객컨펌' 같은 한글 값도 있다."""
    text = str(raw or "").strip()
    return STAGE_NAME_TO_CODE.get(text, text)


def is_confirm_stage(raw: Any) -> bool:
    """고객컨펌 단계인가(영문·한글 모두)."""
    return normalize_stage_code(raw) == "CONFIRM"


def effective_drawing_status(sd: Any, default: str = "NONE") -> str:
    """도면 상태를 정하는 한 곳 — 최상위 ``drawing_status`` 우선, 없으면 중첩 ``drawing.status``.

    빈 문자열은 없음으로 본다. 대문자로 돌려준다. 둘 다 없으면 ``default``.
    """
    if not isinstance(sd, dict):
        return default
    top = str(sd.get("drawing_status") or "").strip().upper()
    if top:
        return top
    drawing = sd.get("drawing")
    nested = drawing.get("status") if isinstance(drawing, dict) else None
    return str(nested or "").strip().upper() or default


def confirm_exit_block(sd: Any) -> Optional[GateBlock]:
    """고객 컨펌에서 생산으로 넘겨도 되는 상태인지 본다. CONFIRMED 면 None, 아니면 막힌 까닭."""
    status = effective_drawing_status(sd)
    if status == "CONFIRMED":
        return None
    reason = _SALES_REASONS.get(status, _SALES_REASON_DEFAULT)
    return GateBlock(DRAWING_STATUS_CODE, reason, status)


def per_drawing_stage(sd: Any) -> bool:
    """도면별 막힘을 보는 단계인가 — 주문 ``workflow.stage`` 가 생산 · 시공(영문 · 한글 모두)."""
    workflow = sd.get("workflow") if isinstance(sd, dict) else None
    stage = workflow.get("stage") if isinstance(workflow, dict) else None
    return normalize_stage_code(stage) in PER_DRAWING_STAGES


def last_revision_request(sd: Any) -> Optional[dict[str, Any]]:
    """전달 이력의 마지막 영업 수정 요청 줄(``REQUEST_REVISION``) — 열린 영업 요청은 한 주문에 늘 하나."""
    history = sd.get("drawing_transfer_history") if isinstance(sd, dict) else None
    for item in reversed(history if isinstance(history, list) else []):
        if isinstance(item, dict) and str(item.get("action") or "").upper() == "REQUEST_REVISION":
            return item
    return None


def revision_request_target_keys(request: Any) -> tuple[str, ...]:
    """요청 줄이 가리킨 도면 저장 key(``target_drawing_keys`` · 옛 한 칸 ``target_drawing_key``). 차례를 지키고 빈 값은 버린다."""
    if not isinstance(request, dict):
        return ()
    raw = request.get("target_drawing_keys")
    keys = raw if isinstance(raw, list) else [request.get("target_drawing_key")]
    return tuple(dict.fromkeys(k.strip() for k in keys if isinstance(k, str) and k.strip()))


def targeted_revision_request(sd: Any) -> Optional[dict[str, Any]]:
    """생산 · 시공 단계의 RETURNED 에서 영업 요청이 지금 도면 **일부**만 가리키면 그 요청 줄(도면별로 막는다), 아니면 None(통째로 막는다).

    통째로 막는 것은 이렇다("도면을 안 고른 요청은 지금처럼 전체"). 고객 컨펌 등 다른 단계, 요청 줄 없음, 대상 없음,
    대상 key 가 지금 도면에 없음(어느 도면인지 못 가림), 대상이 지금 도면 전부(도면이 1장인 주문은 서버가 그 장을 저절로
    고르고, 협력사 요청은 늘 전부이므로 '안 고른 요청'으로 본다). 판정은 key 로만 한다(요청부터 수정본까지 지금 도면
    목록은 바뀌지 않는다).
    """
    if effective_drawing_status(sd) != "RETURNED" or not per_drawing_stage(sd):
        return None
    request = last_revision_request(sd)
    keys = set(revision_request_target_keys(request))
    files = sd.get("drawing_current_files") if isinstance(sd, dict) else None
    current = {str(f.get("key") or "").strip() for f in files if isinstance(f, dict)} - {""} if isinstance(files, list) else set()
    if not keys or not keys <= current or keys == current:
        return None
    return request


def revision_status_block(sd: Any) -> Optional[GateBlock]:
    """도면 상태가 수정 중(RETURNED)이거나 수령 전(TRANSFERRED)인지 본다. 대상이 몇 장이든 따지지 않는다.

    ERP 보드 단계 칸의 "도면 수정 중 · 도면 작업실 열기"(``board_state_display``)는 영업 요청이 걸려 있는 동안 지금처럼
    보인다(통째 판정을 좁힌 것 때문에 그 화면이 바뀌지 않게 한다). 생산 쪽을 막는 것은 :func:`revision_in_flight_block` 이다.
    """
    status = effective_drawing_status(sd)
    if status not in _REVISION_IN_FLIGHT:
        return None
    return GateBlock(DRAWING_STATUS_CODE, _SALES_REASONS[status], status)


def revision_in_flight_block(sd: Any) -> Optional[GateBlock]:
    """도면을 고치는 중인지 본다(RETURNED · TRANSFERRED 만 막는다). **주문 통째**의 판정이며 생산 단계의 제작 시작과 표시에 쓴다.

    생산 · 시공 단계에서 영업 요청이 도면 일부만 가리키면(:func:`targeted_revision_request`) 통째가 아니므로 None 이다.
    그 도면만 막는 판정은 ``foms.services.orders.drawing_fix`` 가 한다.
    """
    block = revision_status_block(sd)
    if block is not None and block.drawing_status == "RETURNED" and targeted_revision_request(sd) is not None:
        return None
    return block


def drawing_revision_in_progress(sd: Any) -> bool:
    """주문 **통째**가 "도면 고치는 중"인지 본다. 제작 시작 (a) 와 생산 보드 표시가 쓰는 판정이다(도면별은 ``drawing_fix``)."""
    return revision_in_flight_block(sd) is not None


def production_drawing_badge(sd: Any) -> Optional[dict[str, str]]:
    """생산 화면(PC 보드 · 모바일) 카드 표시. 없으면 None. 판정은 :func:`revision_in_flight_block` 이다."""
    block = revision_in_flight_block(sd)
    if block is None:
        return None
    label = "도면 수정 중" if block.drawing_status == "RETURNED" else "도면 수정 중 · 확정 대기"
    return {
        "label": label,
        "title": _BADGE_TITLES[block.drawing_status],
        "drawing_status": block.drawing_status,
    }


def production_start_block(stage_raw: Any, sd: Any) -> Optional[GateBlock]:
    """[제작 시작] 이 도면 때문에 막히는지 본다. 제작 시작 주소와 같이 단계로 갈라 화면과 서버가 같은 답을 낸다.

    생산 단계(돌고 있는 작업이 없는 제작 대기)는 (a) :func:`revision_in_flight_block`, 옛 고객 컨펌
    길은 (b) :func:`confirm_exit_block`(허락하는 상태만 통과). 그 밖의 단계는 막지 않는다.
    """
    stage = normalize_stage_code(stage_raw)
    if stage == "PRODUCTION":
        return revision_in_flight_block(sd)
    if stage == "CONFIRM":
        return confirm_exit_block(sd)
    return None


def production_block_reason(block: GateBlock, sales_names: Iterable[str] = ()) -> str:
    """생산팀에게 보일 막힘 문구(제작 시작 (a) · (b) 가 함께 쓴다). 이름이 없으면 "영업 담당"만 남긴다."""
    names = ", ".join(n for n in (str(x or "").strip() for x in sales_names) if n)
    template = _PRODUCTION_REASONS.get(block.drawing_status, _PRODUCTION_REASON_DEFAULT)
    text = template.format(names=names)
    return text.replace("영업 담당()", "영업 담당")


def stage_override_drawing_warning(sd: Any, to_stage: Any) -> Optional[str]:
    """단계를 억지로 바꿀 때의 경고. 옮길 단계가 생산 뒤인데 도면이 CONFIRMED 가 아니면 한 줄을 준다."""
    if normalize_stage_code(to_stage) not in _PRODUCTION_AND_AFTER:
        return None
    status = effective_drawing_status(sd)
    if status == "CONFIRMED":
        return None
    word = _STATUS_WORDS.get(status, "기록 없음")
    return f"도면이 아직 확정되지 않았어요(지금 상태: {word}). 옛 도면으로 생산될 수 있어요."
