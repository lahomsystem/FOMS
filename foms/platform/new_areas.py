"""새로 쓴 구역을 앱에 단다. 스위치를 켜기 전까지는 옛 코드가 답한다.

``foms/areas/`` 에 폴더를 두면 저절로 달린다. 구역이 적을 것은 이렇다.

- ``foms/areas/<구역>/__init__.py`` 의 ``TITLE``(스위치 화면에 보일 이름)과 ``OLD_AREA``(``tools/qa/areas.py`` 의 옛 구역 이름).
- ``foms/areas/<구역>/routes/__init__.py`` 의 ``NEW_VIEWS``(옛 endpoint → 새 view)와 ``BLUEPRINTS``(옛 주소가 없는 새 주소).
  내놓을 주소가 없는 구역은 ``routes`` 를 두지 않는다.
"""

from __future__ import annotations

import pkgutil
from importlib import import_module
from importlib.util import find_spec
from typing import Iterable

from flask import Blueprint, Flask

from foms import areas
from foms.platform import area_switch
from foms.services.error_logging import log_handled_exception

__all__ = ["area_names", "failures", "install_new_areas"]

_FAILURES = "foms_area_failures"


def install_new_areas(app: Flask) -> None:
    """구역마다 새 view 를 옛 주소에 나란히 단다. 옛 주소를 모두 등록한 뒤에 부른다.

    달지 못한 구역은 빼고 앱은 띄운다. 그 구역의 주소는 옛 코드가 그대로 답한다. 까닭은 :func:`failures` 에 남는다.
    """
    app.jinja_env.globals["area_is_new"] = area_switch.uses_new  # 옛 템플릿도 부르므로 달린 구역이 없어도 있어야 한다
    failed: dict[str, str] = app.extensions.setdefault(_FAILURES, {})
    for name in area_names():
        try:
            _install_one(app, name)
        except Exception as err:  # noqa: BLE001 — 구역 코드가 낼 오류는 미리 다 알 수 없고, 하나라도 새면 모든 화면이 멈춘다
            failed[name] = f"{type(err).__name__}: {err}"
            log_handled_exception(f"새 구역 {name} 을(를) 달지 못해 옛 코드로만 돕니다")


def area_names() -> tuple[str, ...]:
    """``foms/areas/`` 에 있는 구역을 이름순으로."""
    return tuple(sorted(module.name for module in pkgutil.iter_modules(areas.__path__) if module.ispkg))


def failures(app: Flask) -> dict[str, str]:
    """달지 못한 구역 → 까닭. 모두 달렸으면 비어 있다."""
    return dict(app.extensions.get(_FAILURES, {}))


def _install_one(app: Flask, name: str) -> None:
    """구역 하나를 단다. 걸리는 것이 있으면 하나도 달지 않고 오류를 낸다."""
    package = f"{areas.__name__}.{name}"
    title = import_module(package).TITLE
    if find_spec(f"{package}.routes") is None:
        return
    routes = import_module(f"{package}.routes")
    blueprints = getattr(routes, "BLUEPRINTS", ())
    _rehearse(app, blueprints)
    if new_views := getattr(routes, "NEW_VIEWS", {}):
        area_switch.install(app, name, title, new_views)
    for blueprint in blueprints:
        app.register_blueprint(blueprint)


def _rehearse(app: Flask, blueprints: Iterable[Blueprint]) -> None:
    """버릴 앱에 먼저 달아 본다. Flask 는 blueprint 를 달다가 넘어지면 앞서 단 주소를 거두지 않는다."""
    stand_in = Flask(__name__, static_folder=None)
    stand_in.url_map.converters = app.url_map.converters
    for blueprint in blueprints:
        if blueprint.name in app.blueprints:
            raise ValueError(f"이미 있는 blueprint 이름: {blueprint.name}")
        stand_in.register_blueprint(blueprint)
