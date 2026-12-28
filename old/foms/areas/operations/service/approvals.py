"""승인 화면에 내보일 값을 가려서 추린다."""

from __future__ import annotations

from models import OpsApprovalRequest


def _mask(value: str | None) -> str:
    """앞 여덟 글자만 남기고 가린다."""
    if not value:
        return "-"
    return f"{value[:8]}…" if len(value) > 8 else value


def masked_detail(row: OpsApprovalRequest) -> dict:
    """승인 화면에 보일 값을 모은다. 해시는 가리고 비밀 값은 싣지 않는다."""
    return {
        "approval_id": row.id,
        "operation_type": row.operation_type,
        "state": row.state,
        "scope_sha256_masked": _mask(row.scope_sha256),
        "artifact_sha256_masked": _mask(row.artifact_sha256),
        "expected_version": row.expected_version,
        "expected_generation": row.expected_generation,
        "expires_at": row.expires_at,
        "approved_at": row.approved_at,
    }
