"""기록 보기 구역의 시험이 옛 코드와 새 코드 가운데 무엇을 부를지 적은 표.

    from tests.support.records_paths import security_log_row

환경변수 ``FOMS_NEW_AREAS`` 에 ``records`` 를 적으면 새 자리를, 아니면 옛 자리를 준다.
"""
from __future__ import annotations

from typing import Any

from tests.support.area_paths import AreaPaths

_OLD = "foms.web.admin.audit"
_NEW = "foms.areas.records"

_CODE = {
    "access_log_row": (f"{_OLD}:_access_log_row", f"{_NEW}.service.file_access:access_log_row"),
    "security_log_row": (f"{_OLD}:_security_log_row", f"{_NEW}.service.security_log:security_log_row"),
    "summarize_user_agent": (f"{_OLD}:summarize_user_agent", f"{_NEW}.service.file_access:summarize_user_agent"),
}

_FILES = {
    # templates 아래 경로.
    "SECURITY_TEMPLATE": ("admin/security_logs.html", "records/security.html"),
    "CHANGES_TEMPLATE": ("admin/change_logs.html", "records/changes.html"),
    # 화면에 싣는 파일. static 아래 경로.
    "TABLE_STYLE": ("css/contexts/admin/audit-tables.css", "dist/records.css"),
    "TABLE_SCRIPT": ("js/admin/audit-table-columns.js", "dist/records.js"),
    "REASONS_SCRIPT": ("js/orders/change-reason-stats.js", "dist/records.js"),
    # 사람이 고치는 원본. 저장소 맨 위에서 본 경로.
    "TABLE_STYLE_SOURCE": ("static/css/contexts/admin/audit-tables.css", "frontend/records/css/tables.css"),
    "TABLE_SCRIPT_SOURCE": ("static/js/admin/audit-table-columns.js", "frontend/records/table-columns.ts"),
    "SECURITY_QUERY_SOURCE": ("foms/web/admin/audit.py", "foms/areas/records/queries/logs.py"),
}

_TABLE = AreaPaths("records", _CODE, {}, _FILES)


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)
