"""네이버 주문을 대신 만드는 계정과 맡는 계정을 찾는다."""

from __future__ import annotations

from sqlalchemy.orm import Session

from foms.areas.naver.service.constants import ACTOR_USERNAME, OWNER_USERNAME
from foms.services.orders.order_mutation_policy import normalize_team
from models import User


class IngestAccountError(RuntimeError):
    """수집용 시스템 계정이 없거나 조건에 맞지 않는다. 이때는 주문을 만들지 않는다."""


def resolve_ingest_account_ids(session: Session) -> tuple[int, int]:
    """주문을 만드는 봇 계정과, 담당이 정해질 때까지 맡아 두는 계정의 id 를 찾는다.

    맡아 두는 계정은 ``create_order`` 가 담당자에게 바라는 조건(사용 중인 SALES)을 그대로 만족해야
    한다. 아니면 주문을 만들지 않는다. 계정이 잘못된 채로 만들면 엉뚱한 사람에게 배정된다.

    주문은 관리 화면의 "주문 만들기"로 web 에서도 만든다. 네이버는 워커만 부를 수 있어 web 이
    ``ingest`` 를 import 하면 안 되므로, 이 함수는 DB 만 읽는 이 파일에 둔다.

    Args:
        session: DB 세션.

    Returns:
        ``(actor_user_id, owner_user_id)``.

    Raises:
        IngestAccountError: 계정이 없거나 멈췄을 때, 또는 맡아 둘 계정이 SALES 가 아닐 때.
    """

    actor = session.query(User).filter(User.username == ACTOR_USERNAME).first()
    owner = session.query(User).filter(User.username == OWNER_USERNAME).first()
    if actor is None:
        raise IngestAccountError(f"수집 actor 계정이 없다: {ACTOR_USERNAME} (T0 선행 작업)")
    if owner is None:
        raise IngestAccountError(f"미배정 보류함 계정이 없다: {OWNER_USERNAME} (T0 선행 작업)")
    if not owner.is_active or normalize_team(owner.team) != "SALES":
        raise IngestAccountError(
            f"{OWNER_USERNAME} 는 활성 SALES 여야 한다(현재 active={owner.is_active}, team={owner.team})."
        )
    return (int(actor.id), int(owner.id))
