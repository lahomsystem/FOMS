"""운영 점검 구역 시험이 쓰는 이름마다 옛 자리와 새 자리를 적은 표."""
from __future__ import annotations

from types import ModuleType
from typing import Any

from tests.support.area_paths import AreaPaths

_NEW = "foms.areas.operations"
_BACKUP = "foms.services.backup_status"
_AGGREGATE = "foms.services.rum_aggregate"
_REPORT = f"{_NEW}.service.rum_report"
_STORE = f"{_NEW}.service.rum_store"
_SHARED_REDIS = "foms.services.common.dashboard_cache:get_dashboard_redis"


def _same_name(old_module: str, new_module: str, *names: str) -> dict[str, tuple[str, str]]:
    return {name: (f"{old_module}:{name}", f"{new_module}:{name}") for name in names}


_CODE = {
    # 백업 상황판
    **_same_name(_BACKUP, f"{_NEW}.service.backup", "STALE_AFTER_HOURS", "evaluate_backup_status", "load_heartbeat"),
    # 위험한 작업 승인
    "_normalize_approval_id": (
        "foms.web.admin.ops_approvals:_normalize_approval_id",
        f"{_NEW}.routes.approvals:_normalize_approval_id",
    ),
    # 자료와 워커 점검
    "as_axis_summary": ("foms.api.ops_drift:_as_axis_summary", f"{_NEW}.service.drift:as_axis_summary"),
    "drift_audit": ("foms.api.ops_drift:drift_audit", f"{_NEW}.routes.checks:drift_audit"),
    "erp_flat_summary": ("foms.api.ops_drift:_erp_flat_summary", f"{_NEW}.service.drift:erp_flat_summary"),
    "relax_statement_timeout": ("db:relax_statement_timeout", f"{_NEW}.queries.drift:relax_statement_timeout"),
    "summarize_heartbeats": (
        "foms.api.ops_worker_heartbeat:summarize_heartbeats",
        f"{_NEW}.service.worker_heartbeats:summarize_heartbeats",
    ),
    # 측정값 세기
    **_same_name(
        _AGGREGATE, _STORE,
        "ALLOWED_METRICS", "BUCKET_COUNT", "BUCKET_UPPER_BOUNDS_MS", "KEY_VERSION", "TTL_SECONDS",
        "bucket_index", "build_rum_key", "recent_kst_dates", "record_metric",
    ),
    # 측정값 보고
    **_same_name(
        _AGGREGATE, _REPORT,
        "BASELINE_WINDOW", "MIN_BASELINE_DAYS", "MIN_DAY_SAMPLES", "OPEN_TOP_NOMINAL_MS", "RECENT_WINDOW",
        "build_rum_report", "detect_regression", "detect_sample_shift", "histogram_from_hash",
        "p95_for_regression", "percentile_from_histogram",
    ),
}

_PATCHES = {
    # 측정값을 셀 때와 보고할 때 저마다 Redis 를 찾는다.
    "redis_for_record": (_SHARED_REDIS, f"{_STORE}:get_dashboard_redis"),
    "redis_for_report": (_SHARED_REDIS, f"{_NEW}.routes.rum:get_dashboard_redis"),
    "record_metric": ("foms.api.foms_rum:record_rum_metric", f"{_NEW}.routes.rum:record_metric"),
}

_FILES = {
    "BACKUP_TEMPLATE": ("admin/backup_status.html", "operations/backup.html"),
    "APPROVAL_TEMPLATE": ("admin/ops_approval_review.html", "operations/approval.html"),
}

_TABLE = AreaPaths("operations", _CODE, _PATCHES, _FILES)


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)


def patch_target(name: str) -> tuple[ModuleType, str]:
    """바꿔치기할 (모듈, 속성 이름)을 준다."""
    return _TABLE.patch_target(name)
