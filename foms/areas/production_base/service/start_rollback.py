"""도면 카드로 시작된 제작을, 카드 표시가 모두 미정이 되면 함께 취소해 제작 대기로 돌린다."""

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

#: 표시 감사 글 끝에 붙는 글 — 카드가 제작을 시작했을 때와 그 시작을 취소했을 때.
START_AUDIT_TAIL = " · 제작 시작"
ROLLBACK_AUDIT_TAIL = " · 제작 시작 취소"

#: 취소 창에 보인 것과 실제가 다를 때 거절하는 코드와 글. 화면은 창을 닫지 않고 이 글을 보인 뒤 다시 묻는다.
CANCEL_NOTICE_STALE = "CANCEL_NOTICE_STALE"
CANCEL_NOTICE_STALE_MESSAGE = "그 사이 이 주문이 바뀌었어요. 다시 확인해 주세요."


@dataclass(frozen=True)
class StartRollback:
    """취소하기로 정한 제작 회차. :func:`plan_start_rollback` 이 주문을 잠근 채 판정해 만든다."""

    run: Any
    #: 주문 쓰기 기록에 남는 정책 id. [제작 시작 취소] 단추와 같다.
    policy_id: str = PRODUCTION_CANCEL_POLICY_ID

    def apply(self, order: Any, sd: dict[str, Any], user: Any, events: list[dict[str, Any]],
              audits: list[dict[str, Any]]) -> None:
        """회차를 닫고 주문에 단계 기록을 남긴다. ``execute_order_mutation`` 안에서 부르며 주문 버전은 그쪽이 올린다.

        Args:
            order: 잠근 주문.
            sd: 부르는 쪽이 deepcopy 해 공정 칸까지 고친 ``structured_data``. 여기서 주문에 다시 넣는다.
            user: 누른 사람.
            events: 이벤트 줄 목록. ``PRODUCTION_CANCELLED`` 한 줄을 더하고, DB 에는 부르는 쪽이 넣는다.
            audits: 감사 줄 목록. 한 줄을 더한다.
        """
        run_id = _supersede_production_run(self.run)
        record_start_in_sd(order, sd, user, note=CARD_CANCEL_NOTE)  # 주문 단계는 생산 그대로 둔다
        events.append(cancelled_event_values(order.id, getattr(user, "id", None), run_id=run_id, via=VIA_PART_MARKS))
        audits.append(card_cancel_audit_values(order, user))


def _steps_off_after(sd: Any, marks: list[Any], parts: Iterable[str], cleared: Iterable[str]) -> bool:
    """이번 쓰기로 바뀔 칸까지 반영하면 공정 칸 넷(엣지 포함)이 모두 꺼지는지."""
    after = step_done_map(sd)
    after.update({change.key: change.done for change in plan_part_step_changes(sd, marks, parts, cleared)})
    return not any(after.values())


def _has_defect(sd: Any) -> bool:
    """불량 기록이 하나라도 있는지. 지난 회차의 기록도 센다."""
    production = sd.get("production") if isinstance(sd, dict) else None
    return bool(production.get("defects")) if isinstance(production, dict) else False


def plan_start_rollback(db: Any, order: Any, marks: list[Any], parts: Iterable[str],
                        cleared: Iterable[str] = (), *, target: str = MARK_STATE_NONE) -> Optional[StartRollback]:
    """카드 표시가 미정이 된 뒤 제작 시작도 취소할지 정한다. 취소하지 않으면 None 이고, 여기서 쓰지는 않는다.

    표시가 모두 미정이고 공정 칸이 모두 꺼졌으며, 지금 회차를 도면 카드가 열었을 때만 취소한다. 보류 중이거나 수정 제작 중이거나
    공장 완료 표시 · 불량 기록이 있는 주문은 그대로 둔다.

    Args:
        db: 주문을 잠근 트랜잭션의 세션.
        order: 잠근 주문. 생산 단계인지는 ``mark_one`` 이 이미 확인했다.
        marks: 이번 쓰기를 반영한 주문의 모든 표시 줄(교체된 옛 도면 포함).
        parts: 이번에 누른 공정.
        cleared: 이번 쓰기로 완료가 미정이 된 공정.
        target: 이번 쓰기로 바뀐 표시 상태. 미정이 아니면 DB 를 읽지 않고 None 을 준다.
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
    """취소 창이 알린 것과 실제 판정이 다르면 거절한다.

    Args:
        seen_cancel: 제작 시작도 취소된다는 줄이 창에 보였는지. 화면이 보내지 않았으면 None 이고 견주지 않는다.
        closing: :func:`plan_start_rollback` 의 결과.
        refusal: 상태 · 코드 · 글로 거절 예외를 만드는 것(``MarkRefusal``).

    Raises:
        Exception: 본 것과 실제가 다를 때 409. 이미 쓴 표시는 부르는 쪽이 트랜잭션을 되돌려 지운다.
    """
    if seen_cancel is not None and bool(seen_cancel) is not bool(closing):
        raise refusal(409, CANCEL_NOTICE_STALE, CANCEL_NOTICE_STALE_MESSAGE)


def run_tail(started: Any, closing: Any) -> str:
    """표시 감사 글 끝에 붙일 글. 제작을 시작하지도 취소하지도 않았으면 빈 글이다."""
    return START_AUDIT_TAIL if started else ROLLBACK_AUDIT_TAIL if closing else ""
