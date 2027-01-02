"""구역 스위치: 한 구역을 옛 코드로 돌릴지 새 코드로 돌릴지, 배포 없이 몇 초 안에 바꾼다.

값은 ``system_settings`` 의 한 줄(:data:`SETTING_KEY`)에 ``{"settlement": "admin"}`` 꼴로 둔다. 적히지 않은 구역은
옛 코드다. 모르는 값이어도 옛 코드로 간다. 값을 읽지 못하면 앞에 읽은 값을 그대로 쓰고, 한 번도 읽지 못했으면 옛 코드로 간다.

요청 하나는 끝까지 같은 쪽으로 간다. 새 코드가 오류를 내도 옛 코드로 다시 부르지 않는다. 저장이 두 번 될 수 있어서다.
"""
from __future__ import annotations

import hashlib
import logging
import os
import time
from functools import wraps
from importlib import import_module
from typing import Any, Callable, Mapping, NamedTuple

from flask import Flask, current_app, g, has_app_context, has_request_context
from flask import session as login_session
from sqlalchemy import Connection, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

import db
from foms.core.threads import Lock
from foms.platform import area_job, login_preview
from foms.services.railway_env import is_railway
from models import SystemSetting

logger = logging.getLogger(__name__)

SETTING_KEY = "area_switches"
#: 켜 둔 구역에서 난 오류의 수와, 저절로 되돌아간 때를 적는 줄. :mod:`foms.platform.area_return` 이 쓴다.
FAILURES_KEY = "area_failures"
MODES = {"old": "옛 코드", "admin": "관리자만 새 코드", "all": "모두 새 코드"}
#: 한 사람이라도 새 코드를 쓰는 값.
NEW_MODES = ("admin", "all")
#: 서버마다 이 초만큼 값을 기억한다. 스위치를 바꾸면 늦어도 이만큼 뒤에는 모두 바뀐다.
REMEMBER_SECONDS = 3.0
#: 개발 컴퓨터에서 새 코드를 켜고 띄울 때만 쓴다(쉼표로 여럿). Railway 에서는 무시한다.
LOCAL_ENV = "FOMS_NEW_AREAS"

#: 서버가 막 떴을 때, 스위치를 처음 읽는 요청을 다른 요청이 이 초까지만 기다린다.
FIRST_READ_SECONDS = 5.0

_EXTENSION = "area_switch"
_ENDPOINTS = "area_switch_endpoints"


class Remembered(NamedTuple):
    """마지막으로 읽은 값과 읽은 때."""

    at: float
    modes: Mapping[str, str]


_NEVER = float("-inf")
_FOREVER = float("inf")
_remembered = Remembered(_NEVER, {})
_first_read = Lock()
#: 이 프로세스에서 달지 못한 구역. 앱 문맥이 없는 곳에서도 물을 수 있게 앱 밖에 둔다.
_broken: set[str] = set()
#: 이 프로세스가 새 코드의 오류를 듣고 있는가.
_is_listening = False


def install(app: Flask, area: str, title: str, new_views: Mapping[str, Callable[..., Any]]) -> None:
    """이미 등록된 주소에 새 코드를 나란히 단다. 주소와 권한 정책은 그대로다.

    Args:
        area: 스위치 이름(``foms/areas/`` 의 폴더 이름).
        title: 관리 화면에 보일 구역 이름.
        new_views: endpoint → 새 view.

    Raises:
        KeyError: 없는 endpoint 를 적었다.
        ValueError: 다른 구역이 이미 단 endpoint 를 적었다. 두 번 감싸면 어느 스위치가 듣는지 알 수 없다.
        어느 쪽이든 하나도 달지 않는다. 반쯤 달리면 화면은 새 코드인데 저장은 옛 코드인 구역이 생긴다.
    """
    owners: dict[str, str] = app.extensions.setdefault(_ENDPOINTS, {})
    if missing := sorted(new_views.keys() - app.view_functions.keys()):
        raise KeyError(f"없는 endpoint: {', '.join(missing)}")
    if taken := sorted(new_views.keys() & owners.keys()):
        raise ValueError("다른 구역이 이미 단 endpoint: " + ", ".join(f"{endpoint}({owners[endpoint]})" for endpoint in taken))
    for endpoint, new_view in new_views.items():
        app.view_functions[endpoint] = _either(area, app.view_functions[endpoint], new_view)
        owners[endpoint] = area
    app.extensions.setdefault(_EXTENSION, {})[area] = title


def _either(area: str, old_view: Callable[..., Any], new_view: Callable[..., Any]) -> Callable[..., Any]:
    @wraps(old_view)
    def view(*args: Any, **kwargs: Any) -> Any:
        return (new_view if uses_new(area) else old_view)(*args, **kwargs)

    return view


def mark(area: str, *, broken: bool) -> None:
    """구역을 달지 못했는지 적는다. 달지 못한 구역은 스위치가 켜져 있어도 어디서나 옛 코드로 간다."""
    (_broken.add if broken else _broken.discard)(area)


def uses_new(area: str) -> bool:
    """지금 하는 작업이 이 구역의 새 코드로 가는가. 템플릿에서는 ``area_is_new("<구역>")`` 로 묻는다.

    요청이 없으면 누가 시켰는지 알 수 없으니 '관리자만'은 옛 코드로 본다. 요청 없이 '관리자만'까지 새 코드로 보내면
    직원이 저장한 주문을 밤 작업이 새 코드로 고치게 된다.
    """
    chosen = area_job.sides(REMEMBER_SECONDS * 20)
    if area not in chosen:
        chosen[area] = _choose(area)
    return chosen[area]


def _choose(area: str) -> bool:
    if not _attached(area):
        return False  # 화면 주소가 옛 코드로 답하는데 템플릿이나 함수만 새 쪽으로 가면 짝이 맞지 않는다
    if _is_on_for_me(area):
        return True
    mode = _modes().get(area)
    is_new = mode == "all" or (mode == "admin" and _asked_by_admin(area))
    if is_new and not _is_listening:
        _listen()
    return is_new


def _is_on_for_me(area: str) -> bool:
    """개발 컴퓨터에서 환경변수로 켠 구역인가."""
    return not is_railway() and area in os.environ.get(LOCAL_ENV, "").split(",")


def _listen() -> None:
    """새 코드의 오류를 듣기 시작한다. 모두 옛 코드로 도는 프로세스는 여기까지 오지 않는다.

    듣는 모듈은 알림 모듈을 부르고 알림 모듈은 이 파일을 부른다. 그래서 파일 맨 위에서 불러올 수 없다.
    """
    global _is_listening
    _is_listening = True  # 불러오지 못하면 다시 해도 마찬가지다. 요청마다 되풀이하지 않는다
    try:
        import_module("foms.platform.area_return").listen()
    except Exception:  # noqa: BLE001 — 듣지 못해도 새 코드는 그대로 돌아야 한다
        logger.exception("새 코드의 오류를 듣지 못합니다. 오류가 이어져도 저절로 옛 코드로 돌아가지 않습니다")


def is_watched(area: str) -> bool:
    """오류를 세어 되돌릴 구역인가. 사람이 스위치로 켠 구역만 본다. DB 는 읽지 않는다."""
    return _remembered.at != _FOREVER and not _is_on_for_me(area) and _remembered.modes.get(area) in NEW_MODES


def _attached(area: str) -> bool:
    """앱을 띄우지 않은 워커는 무엇이 달렸는지 모르니, 달지 못했다고 적힌 것만 가린다."""
    if area in _broken:
        return False
    return not has_app_context() or area in current_app.extensions.get(_EXTENSION, {})


def _asked_by_admin(area: str) -> bool:
    """관리자이거나, 관리자가 대신 들어간 계정이거나, 관리자가 로그인 화면을 먼저 보기로 한 브라우저인가.

    협력사 화면은 그 계정으로만 열리고 로그인 화면은 로그인하기 전에만 열린다. 이런 화면도 관리자가 먼저 확인할 수 있어야 한다.
    """
    if not has_request_context():
        return False
    if getattr(g.get("current_user"), "role", None) == "ADMIN":
        return True
    if login_session.get("impersonating_from"):  # 대신 들어가기는 관리자만 할 수 있다
        return True
    return login_preview.shows(area)


def _modes() -> Mapping[str, str]:
    global _remembered
    if _remembered.at == _NEVER:
        return _modes_after_start()
    if time.monotonic() - _remembered.at >= REMEMBER_SECONDS:
        _remembered = Remembered(time.monotonic(), _remembered.modes)  # 읽는 동안 다른 요청은 기다리지 않고 앞의 값을 쓴다
        _refresh(_remembered)
    return _remembered.modes


def _modes_after_start() -> Mapping[str, str]:
    """막 떠서 앞 값이 없으면 한 요청만 읽고 나머지는 기다린다. 기다리지 않으면 배포할 때마다 새 코드가 잠깐 꺼진다."""
    if _first_read.acquire(timeout=FIRST_READ_SECONDS):
        try:
            if _remembered.at == _NEVER:
                _refresh(_remembered)
        finally:
            _first_read.release()
    return _remembered.modes


def _refresh(seen: Remembered) -> None:
    """DB 에서 다시 읽는다. 읽는 사이 누가 스위치를 바꿨으면 그 값을 지우지 않는다."""
    global _remembered
    started, modes = time.monotonic(), seen.modes
    try:
        modes = _read()
    except SQLAlchemyError:
        logger.exception("구역 스위치를 읽지 못해 앞에 읽은 값을 그대로 씁니다")
    if _remembered is seen:
        _remembered = Remembered(started, modes)


def _read() -> Mapping[str, str]:
    """부르는 쪽의 DB 세션과 따로 읽는다. 여기서 난 오류가 그쪽 저장을 망치지 않게 한다."""
    with db.engine.connect() as connection:
        return _stored(connection)


def _stored(source: Connection | Session) -> Mapping[str, str]:
    value = source.execute(select(SystemSetting.setting_value).filter_by(setting_key=SETTING_KEY)).scalar()
    return value if isinstance(value, dict) else {}


def new_areas_mark() -> str:
    """지금 요청한 사람에게 새 코드로 가는 구역들의 짧은 표식. 하나도 없으면 빈 글자다.

    스위치를 바꾸기 전에 연 탭인지는 이 값이 달라진 것으로 안다. 어느 구역인지는 드러나지 않는다.
    """
    if not has_app_context():
        return ""
    areas = sorted(filter(uses_new, current_app.extensions.get(_EXTENSION, {})))
    return hashlib.sha256(",".join(areas).encode()).hexdigest()[:8] if areas else ""


def uses_new_offline(area: str, db: Session) -> bool:
    """요청 없이 도는 일(워커 · 밤 작업)이 이 구역의 새 코드로 가는가. 부를 때마다 새로 읽으니 일을 시작할 때 한 번만 묻는다.

    누가 시켰는지 알 수 없으니 ``admin`` 은 옛 코드로 본다. DB 오류는 삼키지 않는다. 받은 세션이 이미 못 쓰게 된 뒤라
    옛 코드로 가도 그 일을 마칠 수 없다. 넘길 세션이 없는 곳은 :func:`uses_new` 로 묻는다.
    """
    modes = _remembered.modes if _remembered.at == _FOREVER else _stored(db)
    return area not in _broken and modes.get(area) == "all"


def pretend(modes: Mapping[str, str]) -> None:
    """이 프로세스가 끝날 때까지 스위치가 이 값이라고 여긴다. DB 의 값은 바꾸지도, 다시 읽지도 않는다.

    직원의 요청을 받는 프로세스에서 부르면 스위치가 듣지 않게 된다. 새벽에 옛 화면과 새 화면을 견주는 일만 부른다.
    """
    global _remembered
    _remembered = Remembered(_FOREVER, dict(modes))


def switches() -> list[tuple[str, str, str]]:
    """달아 둔 구역의 (이름, 화면 이름, 지금 값)."""
    now = _read()
    return [(area, title, now.get(area, "old")) for area, title in current_app.extensions.get(_EXTENSION, {}).items()]


def in_use(app: Flask) -> list[str]:
    """한 사람이라도 새 코드를 쓰는 구역. 서버가 뜰 때 그 구역의 템플릿을 미리 데우려고 묻는다."""
    modes = _modes()
    return [area for area in app.extensions.get(_EXTENSION, {}) if modes.get(area) in NEW_MODES]


def has_page(area: str) -> bool:
    """갈아 끼울 화면 주소가 있는 구역인가. 없는 구역은 옛 함수 안에서만 새 코드로 넘어간다."""
    return area in current_app.extensions.get(_ENDPOINTS, {}).values()


def turn(session: Session, area: str, mode: str) -> str:
    """스위치를 바꾸고 저장한다. 바꾸기 전 값을 돌려준다.

    Raises:
        ValueError: 달아 두지 않은 구역이거나 모르는 값이다.
    """
    if area not in current_app.extensions.get(_EXTENSION, {}) or mode not in MODES:
        raise ValueError("없는 구역이거나 고를 수 없는 값입니다.")
    row = session.get(SystemSetting, SETTING_KEY, with_for_update=True)
    if row is None:
        row = SystemSetting(setting_key=SETTING_KEY, setting_value={}, description="구역마다 옛 코드와 새 코드 가운데 어느 쪽으로 돌릴지")
        session.add(row)
    before = (row.setting_value or {}).get(area, "old")
    row.setting_value = modes = {**(row.setting_value or {}), area: mode}
    if mode in NEW_MODES:
        _forget_failures(session, area)
    session.commit()
    remember(modes)
    return before


def remember(modes: Mapping[str, str]) -> None:
    """방금 DB 에서 본 값을 이 프로세스가 바로 따르게 한다."""
    global _remembered
    _remembered = Remembered(time.monotonic(), modes)


def _forget_failures(session: Session, area: str) -> None:
    """사람이 다시 켜면 오류를 처음부터 센다. 저장은 부르는 쪽이 한다."""
    row = session.get(SystemSetting, FAILURES_KEY)
    if row is not None and area in (row.setting_value or {}):
        row.setting_value = {name: seen for name, seen in row.setting_value.items() if name != area}
