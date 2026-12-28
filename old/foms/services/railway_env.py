"""Railway 위에서 도는지 가르는 유일한 곳.

저장소 어댑터(``foms/services/storage.py``)와 배포 전 점검(``tools/ops/preflight_env.py``)이
같은 기준을 쓰도록 한 함수로 모았다. 셋 중 하나라도 값이 있으면 Railway 다.
"""

from __future__ import annotations

import os
from typing import Mapping, Optional

__all__ = ["RAILWAY_MARKER_KEYS", "is_railway"]

RAILWAY_MARKER_KEYS = ("RAILWAY_ENVIRONMENT", "RAILWAY_SERVICE_NAME", "RAILWAY_PROJECT_ID")


def is_railway(env: Optional[Mapping[str, str]] = None) -> bool:
    """Railway 환경변수 셋 중 하나라도 있으면 True. ``env`` 가 없으면 ``os.environ``."""
    source = os.environ if env is None else env
    return any(source.get(k) for k in RAILWAY_MARKER_KEYS)
