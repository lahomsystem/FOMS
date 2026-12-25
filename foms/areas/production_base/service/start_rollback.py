"""start_rollback.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Iterable, Optional

from foms.areas.production_base.queries.start_rollback import _opened_by_cards
from foms.areas.production_base.schemas.start_run import VIA_PART_MARKS
from foms.areas.production_base.service.factory_marks import done_table
from foms.areas.production_base.service.order_write_helpers import (
    _current_production_run,
    _hold_active,
    _is_rework_completion,
    _supersede_production_run,
)
from foms.areas.production_base.service.part_constants import MARK_STATE_NONE
from foms.areas.production_base.service.part_progress import cards_used
from foms.areas.production_base.service.part_steps_sync import plan_part_step_changes
from foms.areas.production_base.service.start_run import (
    CARD_CANCEL_NOTE,
    PRODUCTION_CANCEL_POLICY_ID,
    cancelled_event_values,
    card_cancel_audit_values,
    record_start_in_sd,
)
from foms.areas.production_base.service.steps import step_done_map

#: 표시 감사 글 꼬리 — 첫 카드가 제작을 시작했을 때 / 표시가 모두 미정이 돼 그 시작을 되돌렸을 때(짝).
START_AUDIT_TAIL = " · 제작 시작"
ROLLBACK_AUDIT_TAIL = " · 제작 시작 취소"

#: 창에 보인 것과 실제가 다를 때의 거절 — 코드 · 글(사장님 2026-11-27 글자 그대로). 화면은 창을 닫지 않고 이 글을 보인 뒤 다시 묻는다.
CANCEL_NOTICE_STALE = "CANCEL_NOTICE_STALE"
CANCEL_NOTICE_STALE_MESSAGE = "그 사이 이 주문이 바뀌었어요. 다시 확인해 주세요."


@dataclass(frozen=True)
class StartRollback:
    """되돌릴 회차 하나 — 잠금 아래에서 판정을 마친 것(:func:`plan_start_rollback`)."""

    run: Any
    #: 주문 쓰기 영수증의 정책 id([제작 시작 취소] 단추와 같다).
    policy_id: str = PRODUCTION_CANCEL_POLICY_ID

    def apply(self, order: Any, sd: dict[str, Any], user: Any, events: list[dict[str, Any]],
              audits: list[dict[str, Any]]) -> None:
        """회차를 닫고 주문 쪽을 쓴다(``execute_order_mutation`` 콜백 안 — 버전은 그 콜백이 한 번 올린다).

        Args:
            order: 잠근 주문.
            sd: 호출자가 deepcopy · 공정 칸까지 고친 structured_data(여기서 주문에 다시 넣는다).
            user: 누른 사람.
            events: 이번 쓰기의 이벤트 줄 모음(``PRODUCTION_CANCELLED`` 한 줄을 더한다 — INSERT 는 호출자가 표마다 한 번).
            audits: 이번 쓰기의 감사 줄 모음(한 줄을 더한다).
        """
        run_id = _supersede_production_run(self.run)
        record_start_in_sd(order, sd, user, note=CARD_CANCEL_NOTE)  # 단계 기록 · 재대입 · flag_modified · 납작 칸(단계는 생산 그대로)
        events.append(cancelled_event_values(order.id, getattr(user, "id", None), run_id=run_id, via=VIA_PART_MARKS))
        audits.append(card_cancel_audit_values(order, user))


def _steps_off_after(sd: Any, marks: list[Any], parts: Iterable[str], cleared: Iterable[str]) -> bool:
    """이번 쓰기가 맞출 칸까지 반영해 공정 칸 넷이 모두 꺼지는지(쿼리 0 — 주문 쓰기와 같은 계획 함수)."""
    after = step_done_map(sd)
    after.update({change.key: change.done for change in plan_part_step_changes(sd, marks, parts, cleared)})
    return not any(after.values())


def _has_defect(sd: Any) -> bool:
    """그 주문에 불량 기록이 하나라도 있는지(쿼리 0) — 언제 · 어느 회차의 기록인지 가리지 않는다(사장님 2026-11-27 글자 그대로)."""
    production = sd.get("production") if isinstance(sd, dict) else None
    return bool(production.get("defects")) if isinstance(production, dict) else False


def plan_start_rollback(db: Any, order: Any, marks: list[Any], parts: Iterable[str],
                        cleared: Iterable[str] = (), *, target: str = MARK_STATE_NONE) -> Optional[StartRollback]:
    """표시 줄이 미정이 된 쓰기 뒤 — 도면이 연 제작 시작을 되돌릴지(모듈 머리말 조건 1 ~ 5). 쓰지는 않는다.

    Args:
        db: 세션(같은 tx — 주문 행은 이미 잠겨 있다).
        order: 잠근 주문(생산 단계임은 ``mark_one`` 이 이미 봤다).
        marks: 이번 쓰기를 반영한 그 주문 표시 줄 모습(네 파트 · 옛 판 key 포함).
        parts: 이번 쓰기가 공정 칸을 맞출 파트(누른 파트).
        cleared: 이번 쓰기로 완료 줄이 미정이 된 파트(``part_steps_after`` 와 같다).
        target: 이번 쓰기가 만든 줄 상태 — 미정이 아니면(시작 · 완료 · 기본) 아무것도 읽지 않고 None(쿼리 0).

    Returns:
        되돌릴 것(:class:`StartRollback`) 또는 None(지금처럼 회차 그대로).
    """
    if target != MARK_STATE_NONE:
        return None
    sd = order.structured_data if isinstance(order.structured_data, dict) else {}
    if cards_used(marks) or _hold_active(sd)[0] or _is_rework_completion(sd) or done_table(sd) or _has_defect(sd):
        return None
    if not _steps_off_after(sd, marks, parts, cleared):
        return None
    run = _current_production_run(db, order.id)
    if run is None or not _opened_by_cards(db, order.id, run):
        return None
    return StartRollback(run)


def check_cancel_notice(seen_cancel: Optional[bool], closing: Optional[StartRollback],
                        refusal: Callable[[int, str, str], Exception]) -> None:
    """창에 보인 대로만 된다 — 화면이 본 것과 되돌림 판정이 다르면 거절한다(쿼리 0 — 판정은 이미 :func:`plan_start_rollback` 이 했다).

    Args:
        seen_cancel: 그 단추에 대해 창이 보여 준 것 — 같이 취소된다는 줄이 보였으면 True · 안 보였으면 False · 안 실었으면 None(견주지 않음).
        closing: 이번 쓰기의 되돌림 판정(:func:`plan_start_rollback` 결과 — 되돌리면 :class:`StartRollback`, 아니면 None).
        refusal: 거절 예외를 만드는 것(``MarkRefusal`` — 상태 · 코드 · 글). 표시 쓰기까지 부르는 쪽 tx 되감기가 지운다.

    Raises:
        Exception: ``refusal(409, CANCEL_NOTICE_STALE, CANCEL_NOTICE_STALE_MESSAGE)`` — 본 것과 실제가 다를 때.
    """
    if seen_cancel is not None and bool(seen_cancel) is not bool(closing):
        raise refusal(409, CANCEL_NOTICE_STALE, CANCEL_NOTICE_STALE_MESSAGE)


def run_tail(started: Any, closing: Any) -> str:
    """표시 감사 글의 회차 꼬리 — 제작 시작 " · 제작 시작" / 되돌림 " · 제작 시작 취소" / 둘 다 아니면 빈 글."""
    return START_AUDIT_TAIL if started else ROLLBACK_AUDIT_TAIL if closing else ""
