"""단계를 건너뛰어 옮긴다."""

from __future__ import annotations

from typing import Any, Optional

from sqlalchemy.orm.attributes import flag_modified

from foms.areas.order_rules.service.draft_guard import ensure_order_promoted
from foms.areas.order_rules.service.items_construction_gate import (
    close_remaining_items as _close_remaining_items,
    items_gate_blocks,
    items_open_error,
)
from foms.areas.order_rules.service.order_flags import is_erp_order_record
from foms.areas.order_rules.service.policy_constants import STAGE_LABELS
from foms.areas.order_rules.service.stage_moves import (
    MAIN_PIPELINE_CODES,
    STAGE_FORWARD_RANK,
    classify_stage_move,
    current_stage_for_order,
    normalize_main_stage,
    structured_measurement_date,
)
from foms.areas.order_rules.service.sync_columns import sync_erp_flat_columns
from foms.services.datetime_kst import now_utc_naive
from foms.services.orders.as_axis_read import open_as_status_text
from foms.services.orders.confirm_drawing_gate import effective_drawing_status, stage_override_drawing_warning
from foms.services.orders.stage_override_drawing import reopen_confirmed_drawing as _reopen_confirmed_drawing
from foms.services.production.factory_marks import clear_date_done, clear_factory_marks
from models import Order, OrderEvent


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
    '수정 요청됨'으로 연다(:func:`~foms.services.orders.stage_override_drawing.reopen_confirmed_drawing` · payload ``drawing_reopened``). 그리고 regress 로 생산 단계 또는 그 앞으로 가면 공장 완료 표지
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
