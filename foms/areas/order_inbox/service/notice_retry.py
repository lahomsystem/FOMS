"""시공일 안내가 못 나갔을 때 다시 보내자는 제안을 남긴다."""

from __future__ import annotations

import dataclasses
import logging
from typing import Any, Callable, Optional

from foms.areas.order_inbox.service.registry import SOURCE_PROPOSAL, dedupe_key
from foms.areas.order_inbox.service.runners import RunOutcome, RunRequest
from foms.persistence.graft.models import ErpActionProposal
from foms.services.datetime_kst import now_utc_naive
from foms.areas.order_inbox.service import preview as fns
from foms.services.erp_actions.registry import STATUS_FAILED, STATUS_OPEN
from foms.services.erp_actions.runners import OUTCOME_EXECUTED
from foms.services.erp_ontology.read import order_key
from foms.services.graft_flags import enabled_global
from models import Order

logger = logging.getLogger("foms.services.erp_actions.notice_retry")  # 운영 기록에 남는 이름을 옛것과 같게 둔다
ACTION = "send_construction_alimtalk"
PROPOSER = "agent:ops"
REASON = "시공일을 승인했는데 손님 시공일 안내 알림톡이 못 나갔어요 — 승인하면 다시 보내요."

_LEFT = {"schedule_construction": "시공일은 잡았고 안내는 못 보냈어요 — 다시 보내기 제안을 남겼어요.",
         "move_construction": "시공일은 옮겼고 안내는 못 보냈어요 — 다시 보내기 제안을 남겼어요."}


def wanted(action: str, outcome: RunOutcome) -> bool:
    """시공일 두 할 일이 실행됐는데 같이 보낸 손님 안내가 못 나갔고 시공일 안내 스위치가 켜져 있나."""
    notice = outcome.result.get("customer_notice") if outcome.status == OUTCOME_EXECUTED else None
    return (action in _LEFT and isinstance(notice, dict) and notice.get("sent") is False
            and enabled_global("construction_alimtalk"))


def _open_one(session: Any, order: Any) -> Optional[int]:
    """같은 열쇠(지금 시공일)로 이미 열린 · 실패한 다시 보내기 제안 번호(없으면 ``None``)."""
    key = dedupe_key(ACTION, int(order.id), {}, fns.scope(ACTION, order))
    return session.query(ErpActionProposal.id).filter(
        ErpActionProposal.order_id == int(order.id), ErpActionProposal.dedupe_key == key,
        ErpActionProposal.status.in_((STATUS_OPEN, STATUS_FAILED))).scalar()


def leave(session: Any, request: RunRequest, outcome: RunOutcome, propose: Callable[..., Any]) -> RunOutcome:
    """다시 보내기 제안을 열어 두고(같은 것이 이미 열려 있으면 그것) 승인한 사람에게 보일 말을 바꾼다 — 스스로 커밋한다.

    Args:
        session: 승인 세션(시공일 쓰기는 이미 커밋됐다). request: 승인한 시공일 제안의 실행 재료.
        outcome: 실행기 결과(:func:`wanted` 가 참). propose: :func:`.lifecycle.propose`(층 순환을 피해 받는다).

    Returns:
        말 · 결과(``notice_retry`` — 다시 보내기 제안 번호)를 바꾼 결과. 남기지 못했으면 받은 결과 그대로.
    """
    try:
        order = session.get(Order, request.order_id)
        row = propose(session, action=ACTION, proposed_by=PROPOSER, order=order, params={}, reason=REASON,
                      evidence=[{"kind": "order", "ref": order_key(int(order.id)), "label": f"주문 #{order.id}"}],
                      source_kind=SOURCE_PROPOSAL, source_ref=str(request.proposal_id), level=1,
                      now=request.now or now_utc_naive())
        found = row.id if row is not None else _open_one(session, order)
        session.commit()
    except Exception as exc:  # noqa: BLE001 — 다시 보내기 제안이 못 생겨도 시공일 승인 결과는 그대로(로그엔 번호 · 예외 이름만)
        session.rollback()
        logger.warning("[ERP-ACTION] 시공일 안내 다시 보내기 제안 못 만듦 proposal=%s error=%s", request.proposal_id,
                       type(exc).__name__)
        return outcome
    if found is None:
        return outcome
    return dataclasses.replace(outcome, message=_LEFT[request.action], result={**outcome.result, "notice_retry": found})
