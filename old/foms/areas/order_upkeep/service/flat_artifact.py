"""목록용 칸을 다시 채울 때 남기는 기록."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from foms.areas.order_upkeep.service.flat_audit import (
    AuditReport,
    PACKET_ID,
    PHASE,
    ambiguous_csv,
    column_schema_sha256,
    parse_safe_csv,
    safe_csv,
)
from foms.services.datetime_kst import now_utc_naive

# 옛 도구와 새 코드가 같은 예외를 잡아야 해서 옛 모듈의 것을 그대로 쓴다(두 벌로 만들지 않는다).
from foms.services.orders.erp_flat_artifact import ArtifactError
from foms.services.security.backfill import crypto, manifest

KEY_ENVELOPE_FILE = "key-envelope.json"
SAFE_ENC_FILE = "safe.csv.enc"
AMBIGUOUS_ENC_FILE = "ambiguous.csv.enc"
MANIFEST_FILE = "manifest.json"
SHA_FILE = "sha.txt"
APPROVAL_SCOPE_FILE = "approval-scope.json"
SUMMARY_FILE = "summary.json"


@dataclass(frozen=True)
class LoadedArtifact:
    """풀어서 확인까지 마친 기록. 칸을 다시 채울 때 이것을 받아 쓴다.

    Attributes:
        safe_targets: 다시 채워도 되는 주문의 ``(주문 번호, 찾을 때의 주문 문서 해시)`` 목록.
        manifest_sha256: 찾은 결과를 요약한 파일의 해시.
        mapping_sha256: 다시 채울 주문 목록의 해시.
        approval_scope: 승인을 받을 때 묶어 두는 범위.
        masked_counts: 건수만 담은 표. 손님 정보는 들어 있지 않다.
    """

    safe_targets: List[Tuple[int, str]]
    manifest_sha256: str
    mapping_sha256: str
    approval_scope: Dict[str, Any]
    masked_counts: Dict[str, int]


def write_audit_artifact(
    artifact_dir: Path,
    report: AuditReport,
    *,
    db_instance_id: str,
    expected_run_row_version: int = 1,
    now: Optional[Any] = None,
) -> Dict[str, str]:
    """찾은 결과를 ``artifact_dir`` 에 적는다. 주문 목록 둘은 암호로 잠근다.

    Args:
        artifact_dir: 이미 만들어져 있는 폴더. 안전한 자리인지는 부르는 쪽이 확인한다.
        report: ``audit_orders`` 가 돌려준 결과.
        db_instance_id: 어느 DB 의 결과인지 알리는 이름. 다른 DB 이름으로는 풀리지 않는다.
        expected_run_row_version: 승인을 쓸 때 맞아야 하는 작업 줄의 버전. 처음이면 1.
        now: 기록에 적을 시각. 없으면 지금.
    """
    artifact_dir = Path(artifact_dir)
    src_composite = report.source_composite_sha256()
    envelope, data_key = crypto.create_key_envelope(
        packet_id=PACKET_ID, phase=PHASE, db_instance_id=db_instance_id, artifact_dir_id=artifact_dir.name, now=now
    )
    _write_locked_lists(artifact_dir, report, envelope["key_id"], data_key, db_instance_id, src_composite)
    hashes = {
        "manifest_sha256": _write_manifest(artifact_dir, report),
        "mapping_sha256": report.mapping_sha256(),
        "source_composite_sha256": src_composite,
    }
    approval_scope = manifest.build_approval_scope(
        packet_id=PACKET_ID,
        phase=PHASE,
        db_instance_id=db_instance_id,
        expected_run_row_version=expected_run_row_version,
        masked_counts=report.masked_counts(),
        **hashes,
    )
    _write_json(artifact_dir / APPROVAL_SCOPE_FILE, approval_scope)
    _write_json(artifact_dir / SUMMARY_FILE, _summary(report, db_instance_id, src_composite, now))
    _write_json(artifact_dir / KEY_ENVELOPE_FILE, envelope)
    return hashes


def _write_locked_lists(
    artifact_dir: Path, report: AuditReport, key_id: str, data_key: bytes, db_instance_id: str, src_composite: str
) -> None:
    """다시 채워도 되는 주문과 사람이 봐야 하는 주문의 목록을 암호로 잠가 적는다."""
    for relative_path, plaintext in (
        (SAFE_ENC_FILE, safe_csv(report)),
        (AMBIGUOUS_ENC_FILE, ambiguous_csv(report)),
    ):
        locked = crypto.encrypt_payload(
            plaintext.encode("utf-8"),
            data_key,
            key_id=key_id,
            packet_id=PACKET_ID,
            phase=PHASE,
            relative_path=relative_path,
            db_instance_id=db_instance_id,
            source_fingerprint=src_composite,
            column_schema_sha256=column_schema_sha256(),
        )
        _write_json(artifact_dir / relative_path, locked)


def _write_manifest(artifact_dir: Path, report: AuditReport) -> str:
    """찾은 결과의 요약과 그 해시를 적고, 해시를 돌려준다."""
    manifest_dict = report.manifest_dict()
    (artifact_dir / MANIFEST_FILE).write_bytes(manifest.manifest_bytes(manifest_dict))
    (artifact_dir / SHA_FILE).write_text(manifest.sha_txt_contents(manifest_dict), encoding="utf-8")
    return manifest.compute_manifest_sha256(manifest_dict)


def _summary(report: AuditReport, db_instance_id: str, src_composite: str, now: Optional[Any]) -> Dict[str, Any]:
    """사람이 열어 볼 요약. 건수와 해시만 담는다."""
    return {
        "packet_id": PACKET_ID,
        "phase": PHASE,
        "db_instance_id": db_instance_id,
        "column_schema_sha256": column_schema_sha256(),
        "source_composite_sha256": src_composite,
        "masked_counts": report.masked_counts(),
        "generated_at": (now or now_utc_naive()).isoformat(),
    }


def load_audit_artifact(artifact_dir: Path, *, db_instance_id: str) -> LoadedArtifact:
    """적어 둔 기록이 그대로인지 확인하고, 다시 채울 주문과 승인 범위를 꺼낸다.

    Args:
        artifact_dir: ``write_audit_artifact`` 가 적은 폴더.
        db_instance_id: 적을 때 쓴 DB 이름.

    Raises:
        ArtifactError: 요약 파일이 바뀌었거나 승인 범위가 다른 요약을 가리킨다.
        crypto.BackfillCryptoError: 암호를 풀지 못했다(다른 컴퓨터이거나 파일 · DB 이름이 다르다).
    """
    artifact_dir = Path(artifact_dir)
    manifest_sha, col_schema = _read_manifest(artifact_dir)
    approval_scope = _read_json(artifact_dir / APPROVAL_SCOPE_FILE)
    if approval_scope.get("manifest_sha256") != manifest_sha:
        raise ArtifactError("approval-scope manifest_sha256 does not bind on-disk manifest.")
    src_composite = approval_scope["source_composite_sha256"]
    return LoadedArtifact(
        safe_targets=parse_safe_csv(_unlock_safe_list(artifact_dir, db_instance_id, src_composite, col_schema)),
        manifest_sha256=approval_scope["manifest_sha256"],
        mapping_sha256=approval_scope["mapping_sha256"],
        approval_scope=approval_scope,
        masked_counts=dict(approval_scope.get("masked_counts") or {}),
    )


def _read_manifest(artifact_dir: Path) -> Tuple[str, Any]:
    """요약 파일이 적을 때 그대로인지 보고, 그 해시와 칸 목록의 해시를 돌려준다."""
    manifest_bytes = (artifact_dir / MANIFEST_FILE).read_bytes()
    sha_txt = (artifact_dir / SHA_FILE).read_text(encoding="utf-8").strip()
    disk_manifest_sha = hashlib.sha256(manifest_bytes).hexdigest()
    if sha_txt != disk_manifest_sha:
        raise ArtifactError("sha.txt does not match manifest.json bytes (tampered artifact).")
    return disk_manifest_sha, json.loads(manifest_bytes.decode("utf-8")).get("column_schema_sha256")


def _unlock_safe_list(artifact_dir: Path, db_instance_id: str, src_composite: str, col_schema: Any) -> str:
    """잠가 둔 '다시 채워도 되는 주문' 목록을 푼다."""
    data_key = crypto.load_data_key(
        _read_json(artifact_dir / KEY_ENVELOPE_FILE),
        packet_id=PACKET_ID,
        phase=PHASE,
        db_instance_id=db_instance_id,
        artifact_dir_id=artifact_dir.name,
    )
    return crypto.decrypt_payload(
        _read_json(artifact_dir / SAFE_ENC_FILE),
        data_key,
        packet_id=PACKET_ID,
        phase=PHASE,
        relative_path=SAFE_ENC_FILE,
        db_instance_id=db_instance_id,
        source_fingerprint=src_composite,
        column_schema_sha256=col_schema,
    ).decode("utf-8")


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path: Path, obj: Any) -> None:
    """이름 차례를 맞춘 UTF-8 JSON 으로 적는다."""
    path.write_text(json.dumps(obj, ensure_ascii=False, sort_keys=True), encoding="utf-8")
