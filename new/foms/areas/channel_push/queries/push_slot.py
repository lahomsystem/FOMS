"""같은 주문에 같은 종류를 한꺼번에 보내지 못하게 자리를 잡는다."""

import hashlib
import logging

from sqlalchemy import text as sa_text

logger = logging.getLogger("foms.api.channel.channel_integration")


def _try_claim_push_slot(db, order_id: int, push_kind: str) -> bool:
    """같은 주문·같은 push 종류의 동시 발송을 트랜잭션 자문 잠금으로 직렬화한다.

    `is_resend` 는 structured_data 에서 읽는데, 판정과 기록 사이에 채널톡 HTTP
    발송이 끼어 수 초가 열린다. 잠금이 없으면 동시에 누른 두 요청이 둘 다
    `pushed=False` 를 보고 "첫 발송"으로 처리해 같은 메시지가 두 번 나가고
    변경 내용 입력도 건너뛴다. 그래서 판정 **전에** 슬롯을 잡는다.

    잠금은 트랜잭션이 끝날 때(= push 이력 커밋 시점) 자동으로 풀린다. 대기하지
    않는 ``try`` 계열이라 발송이 늦어져도 두 번째 요청이 매달리지 않는다.

    파라미터:
        db: 요청 스코프 세션.
        order_id: 주문 ID(잠금 키 상위 32비트).
        push_kind: push 종류(잠금 키 하위 32비트 — 종류가 다르면 서로 막지 않는다).
    반환: 슬롯을 잡았으면 True, 이미 다른 요청이 잡고 있으면 False.
    """
    dialect = db.get_bind().dialect.name
    if dialect != "postgresql":
        # SQLite 레인에는 자문 잠금이 없다. 조용히 넘기지 않고 사실을 남긴다.
        logger.info(
            "[채널톡 push] advisory lock 미지원 dialect=%s — 동시성 가드 없이 진행 (order=%s, kind=%s)",
            dialect, order_id, push_kind,
        )
        return True
    kind_key = int.from_bytes(
        hashlib.blake2s(push_kind.encode("utf-8"), digest_size=4).digest(),
        "big",
        signed=True,
    )
    acquired = db.execute(
        sa_text("SELECT pg_try_advisory_xact_lock(:order_key, :kind_key)"),
        {"order_key": int(order_id), "kind_key": kind_key},
    ).scalar()
    if not acquired:
        logger.info(
            "[채널톡 push] 동시 발송 차단 (order=%s, kind=%s)", order_id, push_kind
        )
    return bool(acquired)
