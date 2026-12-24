"""OPS-APPROVAL 토큰 소비 공용 헬퍼 (패킷별 consume 모듈이 함께 쓰는 한 벌).

SESSION-SIGNING ``prepare_ops.consume_prepare_operation`` 과 CHANNEL-INBOUND-ORDER
``consume.consume_channel_operation`` 은 몸통이 같아 여기 ``consume_packet_operation`` 하나로
모았고, 각 패킷 모듈은 옛 이름을 그대로 다시 내보낸다. ``sha256_file`` 도 한 벌이다.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any, Callable, Optional

from sqlalchemy.orm import Session

from foms.services.security.ops_approval import (
    consume_same_db,
    nonce_hash_from_secret,
    read_secret_from_token_file,
)
from models import OpsApprovalRequest


def sha256_file(path: "str | Path") -> str:
    """artifact 파일의 sha256 hex(64KB 씩 읽음)."""
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def consume_packet_operation(
    session: Session, *,
    operation_id: str,
    control_root: Path,
    token_path: "str | Path",
    scope: "dict[str, Any]",
    mutation_builder: Callable[[Session, Optional[int]], bytes],
) -> str:
    """approval 토큰을 소비하며 approver 를 조회해 mutation 을 한 tx 에 적용(미commit).

    ``updated_by_admin_user_id`` 는 CLI 입력이 아니라 소비된 approval row 의
    ``approved_by_user_id`` 에서 취한다(**default Admin 금지**). 호출자가 session 을
    commit 한다(원자성).

    :param mutation_builder: ``(session, approved_by_admin_user_id) -> bytes`` — 실제 전이.
    :returns: consume 의 result_sha256.
    """
    raw_secret = read_secret_from_token_file(
        token_path, control_root, expected_operation_id=operation_id
    )
    nonce = nonce_hash_from_secret(raw_secret)

    def _mut(s: Session) -> bytes:
        approval = s.query(OpsApprovalRequest).filter_by(nonce_hash=nonce).one()
        return mutation_builder(s, approval.approved_by_user_id)

    return consume_same_db(
        session,
        operation_id=operation_id,
        scope_obj=scope,
        artifact_sha256=scope["artifact_sha256"],
        expected_version=scope["expected_version"],
        expected_generation=scope["expected_generation"],
        raw_secret=raw_secret,
        target_mutation=_mut,
    )
