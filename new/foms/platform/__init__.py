"""Platform bootstrap helpers for the Flask app entrypoint.

이름은 쓸 때 불러온다(PEP 562). 이 묶음 안의 가벼운 모듈(``request_limits`` 등)만 부르는 곳이 앱 공장 전체를
끌고 오면 ``foms.web.auth`` 와 고리가 생겨, 앱 없이 도는 밤 작업(``tools/cron/installer_pay_distances.py``)이
``ImportError: cannot import name 'ROLES'`` 로 멈췄다(2026-12-14 운영 로그).
"""

from importlib import import_module
from typing import Any

_LAZY = {
    "AppFactoryResult": ".app_factory",
    "build_app": ".app_factory",
    "BlueprintBindings": ".blueprints",
    "register_blueprints": ".blueprints",
    "RealtimeBindings": ".realtime",
    "init_realtime_bootstrap": ".realtime",
}

__all__ = [
    "AppFactoryResult",
    "BlueprintBindings",
    "RealtimeBindings",
    "build_app",
    "init_realtime_bootstrap",
    "register_blueprints",
]


def __getattr__(name: str) -> Any:
    target = _LAZY.get(name)
    if target is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    value = getattr(import_module(target, __name__), name)
    globals()[name] = value
    return value
