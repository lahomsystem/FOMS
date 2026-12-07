"""시공 · 생산 쓰기 API 가 같이 쓰는 작은 게이트 조각 — 영수증 존재 확인 · 관리자 강제 진행 합치기."""

from __future__ import annotations

from typing import Any, Optional

from models import OrderMutationReceipt


def idempotency_receipt_exists(db: Any, actor_user_id: Any, policy_id: str, idem_key: Optional[str]) -> bool:
    """(actor, policy, key) receipt 존재 여부. 존재하면 이 요청은 replay(전제 게이트 skip).

    same-key transport 재시도는 첫 전이로 stage 가 이미 advance 됐어도 stage 게이트가 아니라
    전이 엔진의 idempotency replay 로 저장된 성공을 돌려줘야 한다(§E2E "same key replay 200").
    """
    if not idem_key or actor_user_id is None:
        return False
    return (
        db.query(OrderMutationReceipt.read_receipt_id)
        .filter(
            OrderMutationReceipt.actor_user_id == actor_user_id,
            OrderMutationReceipt.policy_id == policy_id,
            OrderMutationReceipt.idempotency_key == idem_key,
        )
        .first()
        is not None
    )


def punch_or_return(blocked, code: str, override, punched: list):
    """업무 게이트 판정을 관리자 강제 진행과 합친다.

    막히지 않았으면 None. 막혔는데 override 가 없으면 거부 응답을 그대로 돌려주고,
    override 가 있으면 건너뛴 게이트 코드를 ``punched`` 에 적고 None 을 돌려준다.
    """
    if blocked is None:
        return None
    if override is None:
        return blocked
    punched.append(code)
    return None
