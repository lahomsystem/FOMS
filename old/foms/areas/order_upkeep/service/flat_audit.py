"""목록용 칸이 주문 문서와 어긋난 주문을 찾는다."""

from __future__ import annotations

import csv
import hashlib
import io
import json
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional, Tuple

from foms.areas.order_rules.service.order_flags import is_erp_order_record
from foms.areas.order_rules.service.sync_columns import sync_erp_flat_columns, sync_identity_phone_column
from foms.services.phone_search import normalize_phone_digits
from foms.services.security.backfill.manifest import compute_manifest_sha256, compute_mapping_sha256
from models import Order

PACKET_ID = "STARTUP-BACKFILL-01"
PHASE = "STARTUP_FLAT"
TOOL_VERSION = 2
CLEAN = "CLEAN"
SAFE = "SAFE"
AMBIGUOUS = "AMBIGUOUS"
CLASSIFICATIONS: Tuple[str, ...] = (CLEAN, SAFE, AMBIGUOUS)

# 주문 문서에서 뽑아 적는 목록용 칸. 이 차례대로 견준다.
# 금액 칸(payment_amount)이 어긋나면 저절로 고치지 않고 사람이 보게 한다.
DERIVED_COLUMNS: Tuple[str, ...] = (
    "manager_name",
    "erp_measurement_date",
    "erp_construction_date",
    "measurement_date",
    "scheduled_date",
    "erp_stage_code",
    "erp_urgent",
    "erp_drawing_updated_at",
    "erp_stage_updated_at",
    "erp_owner_team_code",
    "erp_phone_digits",
    "payment_amount",
)
_FINANCIAL_COLUMN = "payment_amount"

# 전화 칸은 위의 칸과 따로 맞춘다(``sync_identity_phone_column``).
# 예전에 저장한 주문에는 옛 번호가 남아 있어 대시보드에서 검색되지 않을 수 있다.
IDENTITY_COLUMNS: Tuple[str, ...] = ("phone",)
_DELETED_STATUS = "DELETED"

# 사람이 봐야 하는 까닭.
MALFORMED = "MALFORMED_STRUCTURED_DATA"
PAYMENT_DRIFT = "PAYMENT_AMOUNT_DRIFT"


class _DeriveShim:
    """주문을 건드리지 않고 목록용 칸이 어떤 값이어야 하는지 알아보는 빈 그릇.

    칸을 맞추는 함수가 읽는 값만 주문에서 베껴 오고, 함수가 적는 값은 이 그릇에 받는다.
    금액은 주문 문서에 없으면 지금 값이 그대로 남는다.
    """

    def __init__(self, order: Any) -> None:
        self.is_erp_order = True
        self.phone = getattr(order, "phone", None)
        for column in DERIVED_COLUMNS:
            setattr(self, column, getattr(order, column, None))


def column_schema_sha256() -> str:
    """어떤 칸을 견주었는지 나타내는 해시. 기록이 같은 칸 목록으로 만들어졌는지 볼 때 쓴다."""
    payload = json.dumps(
        {
            "columns": list(DERIVED_COLUMNS),
            "identity_columns": list(IDENTITY_COLUMNS),
            "tool_version": TOOL_VERSION,
        },
        sort_keys=True,
        ensure_ascii=False,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def source_sha(structured_data: Any) -> str:
    """주문 문서의 해시. 그사이 주문이 바뀌었는지 볼 때 쓴다."""
    payload = json.dumps(structured_data, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class FlatColumnAudit:
    """주문 하나를 살펴본 결과.

    Attributes:
        order_id: 주문 번호.
        classification: 맞음(CLEAN) · 다시 채워도 됨(SAFE) · 사람이 봐야 함(AMBIGUOUS).
        drift_columns: 어긋난 칸 이름.
        reason: 사람이 봐야 하는 까닭. 나머지는 None.
        src_sha: 살펴볼 때의 주문 문서 해시.
    """

    order_id: int
    classification: str
    drift_columns: Tuple[str, ...] = ()
    reason: Optional[str] = None
    src_sha: str = ""


def _expected_flat_values(order: Any, structured_data: Dict[str, Any]) -> Dict[str, Any]:
    """주문 문서대로라면 목록용 칸마다 어떤 값이어야 하는지 돌려준다."""
    shim = _DeriveShim(order)
    sync_erp_flat_columns(shim, structured_data)
    return {column: getattr(shim, column, None) for column in DERIVED_COLUMNS}


def _phone_drifts(order: Any, structured_data: Dict[str, Any]) -> bool:
    """전화 칸이 주문 문서의 손님 전화와 정말 다른지 본다.

    지운 주문은 화면에도 검색에도 나오지 않으니 보지 않는다. 숫자만 견주고, 전화가 여럿인 주문처럼
    지금 번호가 문서의 번호 안에 들어 있으면 같은 사람으로 본다.
    """
    if getattr(order, "status", None) == _DELETED_STATUS:
        return False
    shim = _DeriveShim(order)
    sync_identity_phone_column(shim, structured_data)
    current = normalize_phone_digits(getattr(order, "phone", None) or "") or ""
    expected = normalize_phone_digits(shim.phone or "") or ""
    if current == expected:
        return False
    return not (current and current in expected)


def classify_order(order: Any) -> Optional[FlatColumnAudit]:
    """주문 하나를 맞음 · 다시 채워도 됨 · 사람이 봐야 함으로 나눈다. 주문은 고치지 않는다.

    ERP 주문이 아니거나 주문 문서가 비었으면 ``None`` 을 돌려준다.
    """
    if not is_erp_order_record(order):
        return None
    sd = getattr(order, "structured_data", None)
    if sd is None:
        return None
    order_id = getattr(order, "id", None)
    if not isinstance(sd, dict):
        return FlatColumnAudit(order_id, AMBIGUOUS, reason=MALFORMED, src_sha=source_sha(sd))

    src = source_sha(sd)
    expected = _expected_flat_values(order, sd)
    drift = tuple(
        column for column in DERIVED_COLUMNS
        if expected[column] != getattr(order, column, None)
    )
    if _phone_drifts(order, sd):
        drift = drift + ("phone",)
    if not drift:
        return FlatColumnAudit(order_id, CLEAN, src_sha=src)
    if _FINANCIAL_COLUMN in drift:
        return FlatColumnAudit(order_id, AMBIGUOUS, drift, reason=PAYMENT_DRIFT, src_sha=src)
    return FlatColumnAudit(order_id, SAFE, drift, src_sha=src)


@dataclass
class AuditReport:
    """모든 주문을 살펴본 결과."""

    total: int = 0
    counts: Dict[str, int] = field(default_factory=lambda: {c: 0 for c in CLASSIFICATIONS})
    safe_audits: List[FlatColumnAudit] = field(default_factory=list)
    ambiguous_audits: List[FlatColumnAudit] = field(default_factory=list)

    def safe_targets(self) -> List[Tuple[int, str]]:
        """다시 채워도 되는 주문의 ``(주문 번호, 문서 해시)`` 목록. 번호가 작은 것부터다."""
        return [(a.order_id, a.src_sha) for a in self.safe_audits]

    def manifest_sha256(self) -> str:
        """찾은 결과를 요약한 내용의 해시."""
        return compute_manifest_sha256(self.manifest_dict())

    def mapping_sha256(self) -> str:
        """다시 채울 주문 목록의 해시."""
        entries = [
            {
                "identity_fields": {"order_id": a.order_id},
                "decision": "RESYNC_FLAT",
                "target_ids": [a.order_id],
                "reason_code": "FLAT_DRIFT",
            }
            for a in self.safe_audits
        ]
        return compute_mapping_sha256(entries)

    def source_composite_sha256(self) -> str:
        """다시 채울 주문들의 문서 해시를 모두 묶은 해시."""
        payload = json.dumps(
            [[a.order_id, a.src_sha] for a in self.safe_audits],
            sort_keys=True,
            ensure_ascii=False,
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def masked_counts(self) -> Dict[str, int]:
        """건수만 담은 표. 손님 정보는 들어 있지 않다."""
        return {
            "total": self.total,
            "safe": self.counts[SAFE],
            "ambiguous": self.counts[AMBIGUOUS],
            "clean": self.counts[CLEAN],
        }

    def manifest_dict(self) -> Dict[str, Any]:
        return {
            "packet_id": PACKET_ID,
            "phase": PHASE,
            "tool_version": TOOL_VERSION,
            "total_rows": self.total,
            "safe_rows": self.counts[SAFE],
            "ambiguous_rows": self.counts[AMBIGUOUS],
            "clean_rows": self.counts[CLEAN],
            "column_schema_sha256": column_schema_sha256(),
            "source_composite_sha256": self.source_composite_sha256(),
        }


def iter_orders(session, *, batch_size: int = 1000) -> Iterable[Any]:
    """모든 주문을 번호 차례로 조금씩 읽는다."""
    for order in session.query(Order).order_by(Order.id).yield_per(batch_size):
        yield order


def audit_orders(session, *, batch_size: int = 1000) -> AuditReport:
    """모든 주문을 살펴보고 건수와 어긋난 주문 목록을 만든다. 주문은 고치지 않는다."""
    report = AuditReport()
    for order in iter_orders(session, batch_size=batch_size):
        result = classify_order(order)
        if result is None:
            continue  # 살펴볼 주문이 아니다.
        report.total += 1
        report.counts[result.classification] += 1
        if result.classification == SAFE:
            report.safe_audits.append(result)
        elif result.classification == AMBIGUOUS:
            report.ambiguous_audits.append(result)
    report.safe_audits.sort(key=lambda a: a.order_id)
    report.ambiguous_audits.sort(key=lambda a: a.order_id)
    return report


# 아래 두 목록에는 주문 번호 · 까닭 · 칸 이름만 적는다. 손님 정보는 적지 않는다.
def safe_csv(report: AuditReport) -> str:
    """다시 채워도 되는 주문의 CSV."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["order_id", "src_sha", "drift_columns", "decision"])
    for a in report.safe_audits:
        writer.writerow([a.order_id, a.src_sha, ";".join(a.drift_columns), "RESYNC_FLAT"])
    return buf.getvalue()


def ambiguous_csv(report: AuditReport) -> str:
    """사람이 봐야 하는 주문의 CSV."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["order_id", "src_sha", "reason", "drift_columns"])
    for a in report.ambiguous_audits:
        writer.writerow([a.order_id, a.src_sha, a.reason or "", ";".join(a.drift_columns)])
    return buf.getvalue()


def parse_safe_csv(plaintext: str) -> List[Tuple[int, str]]:
    """``safe_csv`` 로 만든 글을 ``(주문 번호, 문서 해시)`` 목록으로 되돌린다."""
    targets: List[Tuple[int, str]] = []
    for row in csv.DictReader(io.StringIO(plaintext)):
        targets.append((int(row["order_id"]), row["src_sha"]))
    return targets
