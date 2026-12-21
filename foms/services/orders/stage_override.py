"""워크플로 단계 강제 변경(역행·건너뛰기) SSOT.

structured PUT 가드·status API 잠금·override API가 동일 rank/mode를 쓴다.
단계 변경은 status/workflow.stage 만 건드리고 도면·이관 이력은 보존한다.

정책: 이 모듈의 :func:`apply_stage_override` 는 **메인 파이프라인 전용**이다.
AS 3종·DELETED 목표(ADMIN-OVERRIDE-01)는 각자 축 서비스가 처리하며
(:mod:`foms.api.orders.stage_override_targets`), 여기서는 목표 분류에 쓰는 상수·판정
(:data:`OVERRIDE_TARGET_CODES`·:data:`AS_TARGET_TO_AXIS`·:func:`normalize_override_target`)만 둔다.
from 이 AS/레거시면 → 메인으로의 jump 는 운영 복구용으로 허용한다.
"""

from __future__ import annotations

from foms.services.datetime_kst import now_utc_naive
from typing import Any, Optional

from sqlalchemy.orm.attributes import flag_modified

from foms.services.erp_order_flags import is_erp_order_record
from foms.services.erp_sync_columns import sync_erp_flat_columns
from foms.services.orders.as_axis_read import open_as_status_text
from foms.services.orders.confirm_drawing_gate import effective_drawing_status, stage_override_drawing_warning
from foms.services.orders.draft_guard import ensure_order_promoted
from foms.services.orders.erp_policy_constants import STAGE_LABELS, STAGE_NAME_TO_CODE
from foms.services.orders.items_construction_gate import close_remaining_items as _close_remaining_items
from foms.services.orders.items_construction_gate import items_gate_blocks, items_open_error
from foms.services.production.factory_marks import clear_date_done
from foms.services.production.factory_marks import clear_factory_marks
from models import Order, OrderEvent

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


def _reopen_completed_stage_quest(
    sd: dict[str, Any], to_code: str, from_code: str, reason: str, at: str
) -> Optional[str]:
    """되돌아간 단계의 COMPLETED quest 1건을 다시 OPEN 으로 돌린다(regress 전용).

    quest 를 그대로 두면 화면은 완료 배지만 그리고 승인 버튼이 없어 막다른 길이 된다
    (2026-09-20 스테이징 #4382). quest.stage 는 코드('MEASURE')와 한글 라벨('실측') 두 가지로
    저장돼 있어 둘 다 별칭으로 본다. 같은 단계 COMPLETED 가 여럿이면 표시 SSOT
    (erp_quest_display) 와 같은 정렬 키로 가장 최근 1건만 되돌린다.

    ``sd`` 는 셸 복사본이라 ``sd["quests"]`` 는 ORM 원본 리스트를 가리킨다 — 원본 리스트·원본
    quest dict 를 제자리에서 바꾸지 않고 새 리스트·새 dict 를 만들어 재대입한다.

    :param sd: 셸 복사된 structured_data(호출자가 ``dict(sd)`` 로 만든 것).
    :param to_code: 되돌아간 단계 코드.
    :param from_code: 떠나온 단계 코드(흔적으로 남긴다).
    :param reason: 강제 변경 사유.
    :param at: 단계 변경 시각(isoformat).
    :returns: 되돌린 quest 의 단계 코드(``to_code``). 되돌린 게 없으면 None.
    """
    aliases = {to_code, STAGE_LABELS.get(to_code, "")} - {""}
    quests = list(sd.get("quests") or [])
    candidates = [
        (i, q) for i, q in enumerate(quests)
        if isinstance(q, dict) and q.get("stage") in aliases
        and str(q.get("status") or "").upper() == "COMPLETED"
    ]
    if not candidates:
        return None
    index, quest = max(
        candidates,
        key=lambda item: str(
            item[1].get("completed_at") or item[1].get("updated_at")
            or item[1].get("created_at") or "1970-01-01T00:00:00"
        ),
    )
    new_quest = {k: v for k, v in quest.items() if k != "completed_at"}
    new_quest.update(
        status="OPEN",
        assignee_approval={},
        team_approvals={},
        updated_at=at,
        reopened_by_override={"at": at, "from_stage": from_code, "reason": reason},
    )
    quests[index] = new_quest
    sd["quests"] = quests
    return to_code


def _reopen_confirmed_drawing(
    sd: dict[str, Any], *, reason: str, user_id: Any, user_name: str, at: str
) -> bool:
    """도면 단계(또는 그 앞)로 되돌릴 때 확정(CONFIRMED) 도면을 '수정 요청됨'(RETURNED)으로 연다(regress 전용).

    확정 그대로 두면 '도면 단계 + 도면 확정' 이라 도면 작업실 기본 목록이 확정 주문으로 보고 빼 버려
    도면팀 눈에서 사라진다(2026-12-22 운영 #6060 — 생산까지 간 주문을 고치려고 도면으로 되돌렸는데 안 보임).
    영업 [수정 요청] 과 같은 모양(``drawing_status=RETURNED`` + 이력 ``REQUEST_REVISION``)으로 남겨
    도면팀이 고쳐 [반영 완료] 뒤 다시 전달 → 영업 받음 → 고객컨펌 → 생산의 평소 흐름을 그대로 타게 한다.

    ``sd`` 는 셸 복사본 — 이력 리스트는 새로 만들어 재대입한다(원본 제자리 수정 금지).

    :returns: 열었으면 True.
    """
    from foms.services.orders.drawing_gate_followups import invalidate_customer_confirmation

    if effective_drawing_status(sd) != "CONFIRMED":
        return False
    sd["drawing_status"] = "RETURNED"
    drawing = sd.get("drawing")
    if isinstance(drawing, dict) and str(drawing.get("status") or "").strip():
        sd["drawing"] = {**drawing, "status": "RETURNED"}
    history = list(sd.get("drawing_transfer_history") or [])
    entry = {
        "action": "REQUEST_REVISION",
        "by_user_id": user_id,
        "by_user_name": user_name or "",
        "at": at.replace("T", " ")[:19],
        "note": f"관리자가 도면 단계로 되돌림 — {reason}",
        "files": [],
        "files_count": 0,
        "target_drawing_keys": None,
        "target_drawing_numbers": None,
        "target_drawing_key": None,
        "target_drawing_number": None,
        "target_idents": None,
        "stage_override": True,
    }
    history.append(entry)
    invalidate_customer_confirmation(sd, entry)
    sd["drawing_transfer_history"] = history
    return True


def apply_stage_override(
    *,
    order: Order,
    to_stage: str,
    reason: str,
    user_id: Any,
    db: Any,
    close_remaining_items: bool = False,
    user_name: str = "",
) -> dict[str, Any]:
    """status + workflow.stage 만 변경하고 STAGE_OVERRIDE 이벤트를 남긴다.

    남은 제품 문지기(제품마다 '시공 끝' 2단계 7절 · N4): 목표가 CS · 완료이고 부분 시공 중이면 막는다.
    ``close_remaining_items=True`` 면 남은 제품을 ``admin_override`` 로 찍고 넘긴다(사유는 이미 필수,
    payload ``items_closed`` 에 찍은 uid). 이 함수는 엔진을 안 타므로 문지기를 여기 둔다.

    열린 AS(접수 · 처리 중)가 걸린 ERP 주문은 단계만 옮기고 ``order.status`` 의 AS 표시는 그대로 둔다
    (``as_overlay_kept`` — 설계서 2026-11-20-multi-item-split-schedule §4.3). 닫힌 AS(완료)는 지금처럼 덮인다.

    _handle_stage_transition 부수효과는 호출하지 않는다. 단, regress 는 되돌아간 단계의
    COMPLETED quest 1건을 OPEN 으로 돌린다(:func:`_reopen_completed_stage_quest`) — 그대로 두면
    승인 버튼 없는 완료 배지만 남아 막다른 길이 된다. advance/skip/jump 는 quest 를 건드리지 않는다.
    drawing_transfer_history 등 운영 JSON은 건드리지 않는다. 예외 둘: 도면 단계 또는 그 앞으로 되돌리면 확정 도면을
    '수정 요청됨'으로 연다(:func:`_reopen_confirmed_drawing` · payload ``drawing_reopened``). 그리고 regress 로 생산 단계 또는 그 앞으로 가면 공장 완료 표지
    (``production.factory_done`` — 설계서 2026-11-23 §4-14)를 지운다(payload ``factories_reopened``). 남겨 두면 생산으로 돌아왔는데
    모든 공장이 '완료'라 [제작 완료] · 공장 완료 단추가 안 나오는 막다른 길이 된다. 앞으로 가는 변경은 건드리지 않는다.

    :returns: {from, to, mode, reason, from_status[, as_overlay_kept][, quest_reopened][, items_closed]}
    :raises ValueError: 검증 실패(메시지 한글)
    :raises DraftNotPromotedError: 아직 승격하지 않은 초안(잠금 아래 백스톱 — 409)
    :raises ItemsConstructionOpen: 남은 제품 시공이 있는데 CS · 완료 목표(409 ``ITEMS_CONSTRUCTION_OPEN``)
    """
    ensure_order_promoted(order)
    to_code = normalize_main_stage(to_stage)
    if to_code is None or to_code not in MAIN_PIPELINE_CODES:
        raise ValueError(
            "메인 파이프라인 단계만 강제 변경할 수 있습니다. "
            "(AS·삭제는 관리자 권한이 필요합니다.)"
        )

    reason_clean = str(reason or "").strip()
    if not reason_clean:
        raise ValueError("사유를 입력하세요.")

    from_raw = current_stage_for_order(order)
    from_code = normalize_main_stage(from_raw) or str(from_raw or "").strip()
    mode = classify_stage_move(from_code, to_code)
    if mode == "same":
        raise ValueError("현재와 동일한 단계로는 변경할 수 없습니다.")
    items_closed: list[str] = []
    # 이미 CS · 완료에서 떠나는 변경(완료 → CS 되돌리기 등)은 쉰다(검수 E2-1 · E2-4).
    if items_gate_blocks(getattr(order, "structured_data", None), to_code, current=from_code):
        if not close_remaining_items:
            raise items_open_error(order)
        items_closed = _close_remaining_items(
            order, user_id=user_id, user_name=user_name, reason=reason_clean, db=db,
        )

    # 덮어쓰기 전 **실제 status** 를 잡아 payload 에 싣는다. from(=workflow.stage) 만
    # 남기면 AS overlay(AS_RECEIVED 등)가 흔적 없이 사라져 사고 후 복구 근거가 없다
    # (2026-08-14: payload from 이 MEASURE 라 AS 상태를 이벤트로 되짚을 수 없었다).
    # 닫힌 AS(완료)를 덮은 흔적도 이 from_status 가 남긴다.
    status_before = str(getattr(order, "status", None) or "").strip()
    # 열린 AS 는 본 흐름 목표 쓰기를 이긴다 — 단계 축이 따로 있는 ERP 주문만(비 ERP 는 상태 글이 곧 단계).
    overlay_kept = open_as_status_text(order) if is_erp_order_record(order) else ""
    # Q5(2a-2): 넘긴 순간의 도면 상태를 항상 남긴다(생산 이후로 미확정 도면을 넘긴 빈도 측정).
    sd_before = getattr(order, "structured_data", None)
    drawing_status_before = effective_drawing_status(sd_before)
    drawing_warning = stage_override_drawing_warning(sd_before, to_code)
    quest_reopened: Optional[str] = None
    factories_reopened: list[int] = []
    drawing_reopened = False

    if not overlay_kept:
        order.status = to_code

    if is_erp_order_record(order):
        sd = getattr(order, "structured_data", None)
        if not isinstance(sd, dict):
            sd = {}
        else:
            # 셸 복사 — 중첩 리스트(이력)는 같은 참조 유지(리셋 금지)
            sd = dict(sd)
        wf_raw = sd.get("workflow")
        workflow = dict(wf_raw) if isinstance(wf_raw, dict) else {}
        stage_changed_at = now_utc_naive().isoformat()
        workflow["stage"] = to_code
        workflow["stage_updated_at"] = stage_changed_at
        # 명시적 override 는 이후 폼 저장의 실측일 자동 전진(RECEIVED→MEASURE)이 되돌리지
        # 못하게 표식을 남긴다. 자동 전진은 "실측일이 있으면"이라는 상태 조건이라 저장할
        # 때마다 다시 성립해, 표식이 없으면 사용자가 건 역행이 매 저장마다 취소됐다.
        workflow["stage_override"] = {
            "at": stage_changed_at,
            "stage": to_code,
            "measurement_date": structured_measurement_date(sd),
        }
        if mode == "regress":
            quest_reopened = _reopen_completed_stage_quest(
                sd, to_code, from_code, reason_clean, stage_changed_at
            )
            if STAGE_FORWARD_RANK.get(to_code, 99) <= STAGE_FORWARD_RANK["PRODUCTION"]:
                factories_reopened = clear_factory_marks(sd)  # production 은 사본으로 바꿔 끼운다(원래 값 그대로)
                clear_date_done(sd)  # 날짜 나눔 주문의 날짜 완료 표시도 지운다 — 남겨 두면 밤 자동 넘김이 다 끝난 주문으로 본다
            if STAGE_FORWARD_RANK.get(to_code, 99) <= STAGE_FORWARD_RANK["DRAWING"]:
                drawing_reopened = _reopen_confirmed_drawing(
                    sd, reason=reason_clean, user_id=user_id, user_name=user_name, at=stage_changed_at,
                )
        sd["workflow"] = workflow
        order.structured_data = sd
        flag_modified(order, "structured_data")
        sync_erp_flat_columns(order, sd)

    payload = {
        "from": from_code,
        "to": to_code,
        "mode": mode,
        "reason": reason_clean,
        "manual": True,
        "from_status": status_before,
        "drawing_status": drawing_status_before,
    }
    if drawing_warning:
        payload["drawing_unconfirmed"] = True
    if overlay_kept:
        payload["as_overlay_kept"] = overlay_kept
    if quest_reopened:
        payload["quest_reopened"] = quest_reopened
    if items_closed:
        payload["items_closed"] = items_closed
    if factories_reopened:
        payload["factories_reopened"] = factories_reopened
    if drawing_reopened:
        payload["drawing_reopened"] = True
    db.add(
        OrderEvent(
            order_id=order.id,
            event_type="STAGE_OVERRIDE",
            payload=payload,
            created_by_user_id=user_id,
        )
    )
    return payload


__all__ = [
    "AS_OVERLAY_BLOCK_MESSAGE",
    "AS_OVERLAY_STATUSES",
    "AS_TARGET_TO_AXIS",
    "MAIN_PIPELINE_CODES",
    "OVERRIDE_TARGET_CODES",
    "normalize_override_target",
    "OVERRIDE_ALLOWED_ROLES",
    "OVERRIDE_BLOCK_MESSAGE",
    "DEDICATED_COMMAND_MESSAGE",
    "DEDICATED_COMMAND_MOVES",
    "requires_dedicated_command",
    "is_production_complete_move",
    "override_pins_stage",
    "structured_measurement_date",
    "STAGE_FORWARD_RANK",
    "apply_stage_override",
    "as_overlay_status",
    "classify_stage_move",
    "current_stage_for_order",
    "normalize_main_stage",
    "requires_privileged_override",
    "stage_forward_rank",
]
