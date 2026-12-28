"""체크리스트를 켰는지."""

from __future__ import annotations

from foms.services.feature_flags import env_bool


def enabled() -> bool:
    """스위치 ``FOMS_INSTALL_CHECKLIST`` 를 켰는지. 기본은 꺼짐이다."""
    return env_bool("FOMS_INSTALL_CHECKLIST", False)
