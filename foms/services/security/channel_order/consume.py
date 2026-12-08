"""8 OPS-APPROVAL operation 의 same-DB consume 헬퍼 (CHANNEL-INBOUND-ORDER-01).

CLI 가 ``--approval-token-file`` 을 소비하며 approver 를 조회해 실제 전이(mutation)를 한 tx 에
적용하는 공용 진입점. SESSION-SIGNING ``prepare_ops.consume_prepare_operation`` 과 동형이다.
``updated_by_admin_user_id`` 는 CLI 입력이 아니라 소비된 approval row 의 ``approved_by_user_id``
에서 취한다(**default Admin 금지** — 입력 승인 아님). 호출자가 session 을 commit 한다(원자성).
"""
from __future__ import annotations

from foms.services.security.ops_approval_consume import (
    consume_packet_operation,
    sha256_file,
)

__all__ = ["consume_channel_operation", "sha256_file"]

# 옛 이름 유지(CLI 가 이 모듈에서 가져다 쓴다). 몸통은 ops_approval_consume 한 벌.
consume_channel_operation = consume_packet_operation
