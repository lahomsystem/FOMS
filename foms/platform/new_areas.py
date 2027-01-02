"""새로 쓴 구역을 앱에 단다. 스위치를 켜기 전까지는 옛 코드가 답한다.

``foms/areas/`` 에 폴더를 두면 저절로 달린다. 구역이 적을 것은 이렇다.

- ``foms/areas/<구역>/__init__.py`` 의 ``TITLE``(스위치 화면에 보일 이름)과 ``OLD_AREA``(``tools/qa/areas.py`` 의 옛 구역 이름).
- ``foms/areas/<구역>/routes/__init__.py`` 의 ``NEW_VIEWS``(옛 endpoint → 새 view)와 ``BLUEPRINTS``(옛 주소가 없는 새 주소).
  내놓을 주소가 없는 구역은 ``routes`` 를 두지 않는다. 옛 함수 맨 위에 거는 문(:mod:`foms.core.area`)으로 갈아 끼운다.
- 갈아 끼울 곳이 하나도 없는 구역은 ``HAS_SWITCH = False`` 도 적는다. 다른 구역이 함께 쓰는 코드라 그 구역들의 스위치를 따른다.
  적지 않으면 눌러도 아무것도 바뀌지 않는 스위치가 화면에 나온다.

``NEW_VIEWS`` 가 있는 구역은 새 주소도 스위치를 따른다. 새 코드로 가지 않는 사람에게는 없는 주소(404)로 답한다.
``BLUEPRINTS`` 만 있는 구역은 스위치 화면에 없다. 옛것을 갈아 끼우는 것이 아니라 새로 보태는 기능이라 늘 열려 있다. 감출 일이 있으면 스스로 감춘다.
"""

from __future__ import annotations

import pkgutil
from importlib import import_module
from importlib.util import find_spec
from typing import Any, Callable, Mapping, Sequence

from flask import Blueprint, Flask, abort, current_app

from foms import areas
from foms.core.company import current_company
from foms.platform import area_switch
from foms.platform.area_rehearsal import rehearse
from foms.services.error_logging import log_handled_exception

__all__ = ["addresses", "area_names", "area_of_script", "counts_screen_errors", "failures", "has_switch", "install_new_areas", "title_of"]

_FAILURES = "foms_area_failures"


def install_new_areas(app: Flask) -> None:
    """구역마다 새 view 를 옛 주소에 나란히 단다. 옛 주소를 모두 등록한 뒤에 부른다.

    달지 못한 구역은 빼고 앱은 띄운다. 그 구역의 주소는 옛 코드가 그대로 답한다. 까닭은 :func:`failures` 에 남는다.
    구역이 ``raise SystemExit`` 하면 막지 못하고 앱이 꺼진다. 서버를 멈추라는 신호도 같은 오류로 오기 때문에 잡지 않는다.
    """
    app.jinja_env.globals["area_is_new"] = area_switch.uses_new  # 옛 템플릿도 부르므로 달린 구역이 없어도 있어야 한다
    app.jinja_env.globals["counts_screen_errors"] = counts_screen_errors
    app.jinja_env.globals["current_company"] = current_company  # 템플릿과 매크로가 회사 값을 글자 대신 여기서 읽는다
    failed: dict[str, str] = app.extensions.setdefault(_FAILURES, {})
    for name in area_names():
        try:
            _install_one(app, name)
        except Exception as err:  # noqa: BLE001 — 구역 코드가 낼 오류는 미리 다 알 수 없고, 하나라도 새면 모든 화면이 멈춘다
            failed[name] = f"{type(err).__name__}: {err}"
            log_handled_exception(f"새 구역 {name} 을(를) 달지 못해 옛 코드로만 돕니다")
        area_switch.mark(name, broken=name in failed)


def area_names() -> tuple[str, ...]:
    """``foms/areas/`` 에 있는 구역을 이름순으로."""
    return tuple(sorted(module.name for module in pkgutil.iter_modules(areas.__path__) if module.ispkg))


def title_of(name: str) -> str:
    """화면에 보일 구역 이름. 앱을 띄우지 않은 워커에서도 찾을 수 있다."""
    return import_module(f"{areas.__name__}.{name}").TITLE


def has_switch(name: str) -> bool:
    """구역이 스스로 스위치가 없다고 적지 않았는가."""
    return getattr(import_module(f"{areas.__name__}.{name}"), "HAS_SWITCH", True)


def area_of_script(name: str) -> str | None:
    """``static/dist/<이름>.js`` 로 나간 화면 스크립트의 구역. 이름은 폴더 이름으로 시작한다(``vite.config.mjs`` 가 지킨다)."""
    owners = [area for area in area_names() if f"{name}-".startswith(f"{area.replace('_', '-')}-")]
    return max(owners, key=len, default=None)


def counts_screen_errors() -> bool:
    """지금 요청한 사람의 화면에서 난 오류를 셀 구역이 있는가. 견주느라 켠 구역은 세지 않으므로 들지 않는다."""
    return any(area_switch.is_watched(area) and area_switch.uses_new(area) for area in area_switch.in_use(current_app))


def addresses(name: str) -> tuple[Sequence[Blueprint], Mapping[str, Callable[..., Any]]]:
    """구역이 적어 둔 (``BLUEPRINTS``, ``NEW_VIEWS``). 적지 않은 것은 비어 있다."""
    package = f"{areas.__name__}.{name}.routes"
    routes = import_module(package) if find_spec(package) else None
    return getattr(routes, "BLUEPRINTS", ()), getattr(routes, "NEW_VIEWS", {})


def failures(app: Flask) -> dict[str, str]:
    """달지 못한 구역 → 까닭. 모두 달렸으면 비어 있다."""
    return dict(app.extensions.get(_FAILURES, {}))


def _install_one(app: Flask, name: str) -> None:
    """구역 하나를 단다. 걸리는 것이 있으면 하나도 달지 않고 오류를 낸다."""
    title = title_of(name)
    blueprints, new_views = addresses(name)
    if blueprints:
        rehearse(app, blueprints, replaces_old=bool(new_views))
    if new_views or (not blueprints and has_switch(name)):
        area_switch.install(app, name, title, new_views)
    for blueprint in blueprints:
        app.register_blueprint(blueprint)
        if new_views:
            _open_only_when_on(app, name, blueprint.name)


def _open_only_when_on(app: Flask, area: str, blueprint: str) -> None:
    """맨 앞에 건다. 구역이 스스로 건 로그인 확인이 먼저 답하면 아직 없는 화면이 있다는 것이 드러난다."""

    def gate() -> None:
        if not area_switch.uses_new(area):
            abort(404)

    app.before_request_funcs.setdefault(blueprint, []).insert(0, gate)
