"""네이버 바탕 시험이 쓰는 이름 가운데 손으로 적어야 하는 자리만 담은 표.

함수와 상수는 ``tests/support/naver_old_names.py`` 가 옮긴 표를 읽어 스스로 찾는다. 스스로 못 찾는 것만 여기에 적는다.
새 이름은 "모듈:이름" 이고, 고치는 법은 그 파일 맨 위에 있다.
"""
from __future__ import annotations

from types import ModuleType
from typing import Any

from tests.support.area_paths import AreaPaths, CodePlace, FilePlace

_OLD = "foms.services.integrations.naver_commerce."
_NEW = "foms.areas.naver."

_CODE: dict[str, CodePlace] = {
    "holdbox_owns": (_OLD + "auto_assign:_holdbox_owns", _NEW + "queries.holdbox:is_owned_by"),
    "resolve_single_user": (_OLD + "auto_assign:_resolve_single_user", _NEW + "queries.holdbox:only_active_user_named"),
    # 새 코드는 회사 이름을 바탕의 회사 표에서 읽는다. 옛 상수는 자료를 한 번 옮기는 도구만 쓴다.
    "default_orderer_name": (_OLD + "constants:DEFAULT_ORDERER_NAME", ""),
    # 설정 줄은 queries/job_state.py 와 바탕의 write_setting 이 읽고 쓴다.
    "watermark_row": (_OLD + "watermark:_row", ""),
    "app_expiry_state": (_OLD + "app_expiry:_state", ""),
    # 새 코드는 정산 잠금을 바탕의 hold_lock 으로 쥔다. 잠금 이름이 옛것과 같은지는 tests/domains/test_core_base.py 가 본다.
    "settle_lock_key": (_OLD + "settle_sync_lock:SETTLE_SYNC_LOCK_KEY", ""),
    "settle_local_locks": (_OLD + "settle_sync_lock:_LOCAL_LOCKS", ""),
    "settle_local_locks_guard": (_OLD + "settle_sync_lock:_LOCAL_LOCKS_GUARD", ""),
    "settle_unlock": (_OLD + "settle_sync_lock:_unlock", ""),
    # 새 코드는 요청한 사람을 routes 에서 구해 can_run_ingest_now 에 바로 넘긴다.
    "can_run_now": ("foms.web.admin.naver_ingest:_can_run_now", ""),
}
_PATCHES: dict[str, CodePlace] = {
    # 옛 정산 잠금은 부를 때마다 db 에서 가져왔고, 새 코드는 바탕의 hold_lock 이 읽는다.
    "engine": ("db:engine", "foms.core.db:engine"),
}
_FILES: dict[str, FilePlace] = {}

TABLE = AreaPaths("naver", _CODE, _PATCHES, _FILES)


def __getattr__(name: str) -> Any:
    return TABLE.get(name)


def patch_target(name: str) -> tuple[ModuleType, str]:
    """바꿔치기할 (모듈, 속성 이름)을 준다."""
    return TABLE.patch_target(name)
