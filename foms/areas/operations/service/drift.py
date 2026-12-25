"""주문 자료가 서로 어긋난 건수를 요약한다."""

from __future__ import annotations

from collections import Counter
from typing import Any

from foms.services.orders.audit_as_axis_drift import audit_session
from foms.services.orders.erp_flat_audit import AMBIGUOUS, AuditReport, SAFE, audit_orders

#: 보기로 싣는 주문의 수. 건수는 언제나 전부 세고 보기만 줄인다.
SAMPLE_LIMIT = 20


def as_axis_summary(session: Any) -> dict[str, Any]:
    """AS 자료가 주문 문서와 어긋난 건수를 센다.

    ``drift`` 는 ``mismatch`` 하나로 정한다. ``missing_projection`` 과 ``legacy_only`` 는 이미 ``mismatch`` 에
    들어 있어서 더하면 같은 주문을 두세 번 센다.
    """
    summary = audit_session(session)
    return {**summary, "drift": summary["mismatch"]}


def _flat_samples(report: AuditReport) -> list[dict[str, Any]]:
    """어긋난 주문을 몇 건만 보기로 싣는다. 바로 고칠 수 있는 것이 앞이다.

    고객 정보가 나가지 않도록 주문 번호 · 칸 이름 · 까닭만 싣는다.
    """
    picked = (report.safe_audits + report.ambiguous_audits)[:SAMPLE_LIMIT]
    return [
        {
            "order_id": audit.order_id,
            "classification": audit.classification,
            "drift_columns": list(audit.drift_columns),
            "reason": audit.reason,
        }
        for audit in picked
    ]


def erp_flat_summary(session: Any) -> dict[str, Any]:
    """주문 문서와 주문 줄의 칸이 어긋난 건수를 센다.

    ``drift`` 는 바로 고칠 수 있는 것(``safe``)과 사람이 봐야 하는 것(``ambiguous``)을 더한 수다.
    """
    report = audit_orders(session)
    counts = report.masked_counts()
    reasons = Counter(a.reason or "UNKNOWN" for a in report.ambiguous_audits)
    return {
        "total": counts["total"],
        "clean": counts["clean"],
        "safe": counts["safe"],
        "ambiguous": counts["ambiguous"],
        "drift": report.counts[SAFE] + report.counts[AMBIGUOUS],
        "ambiguous_reasons": dict(sorted(reasons.items())),
        "samples": _flat_samples(report),
    }
