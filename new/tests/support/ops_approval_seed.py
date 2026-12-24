"""PG 시험 두 곳에 똑같이 복사돼 있던 APPROVED 승인 행 만들기."""

from __future__ import annotations

import datetime
import uuid

from foms.services.datetime_kst import now_utc_naive
from foms.services.security import ops_control_root as root_store
from foms.services.security.ops_approval import compute_scope_sha256, nonce_hash_from_secret
from models import OpsApprovalRequest, SecurityPrincipalVersion


def principal_version(session, user_id):
    return (
        session.query(SecurityPrincipalVersion)
        .filter(SecurityPrincipalVersion.user_id == user_id)
        .one()
        .version
    )


def approved(session, approver, operation_id, scope):
    """APPROVED approval row + raw one-time secret 생성."""
    now = now_utc_naive()
    _b64, raw = root_store.new_one_time_secret()
    row = OpsApprovalRequest(
        id=str(uuid.uuid4()),
        operation_type=operation_id,
        scope_sha256=compute_scope_sha256(scope),
        artifact_sha256=scope.get("artifact_sha256"),
        expected_version=scope.get("expected_version"),
        expected_generation=scope.get("expected_generation"),
        nonce_hash=nonce_hash_from_secret(raw),
        expires_at=now + datetime.timedelta(seconds=600),
        state="APPROVED",
        approved_by_user_id=approver.id,
        approved_principal_version=principal_version(session, approver.id),
        approved_at=now,
        operator_identity_hash="0" * 64,
        created_at=now,
    )
    session.add(row)
    session.commit()
    return raw
