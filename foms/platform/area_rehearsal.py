"""새 구역의 주소를 버릴 앱에 먼저 달아 본다. 다른 화면에 번질 것이 있으면 진짜 앱에 달기 전에 오류를 낸다.

Flask 는 blueprint 를 달다가 넘어져도 앞서 단 주소를 거두지 않아, 진짜 앱에 바로 달아 보면 되돌릴 수 없다.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Iterator
from itertools import product
from typing import Any

from flask import Blueprint, Flask
from werkzeug.exceptions import MethodNotAllowed, NotFound
from werkzeug.routing import Map, RequestRedirect, Rule

__all__ = ["rehearse"]

#: Flask 가 '모든 화면' 몫을 ``None`` 칸에 모아 두는 표.
_HOOKS = ("before_request_funcs", "after_request_funcs", "teardown_request_funcs", "template_context_processors",
          "url_value_preprocessors", "url_default_functions")
#: 주소의 빈칸에 넣어 볼 값. 숫자 · 소수 · 글 · 두 글자 · 빗금이 든 글 · uuid 를 받는 칸을 하나씩은 채울 수 있다.
_SAMPLES = ("1", "1.5", "a", "aa", "a/b", "00000000-0000-0000-0000-000000000001")


def rehearse(app: Flask, blueprints: Iterable[Blueprint], *, replaces_old: bool) -> None:
    """버릴 앱에 달아 보고, 진짜 앱에 달아도 되는지 본다.

    Args:
        replaces_old: 스위치로 옛 화면을 갈아 끼우는 구역인가. 모든 화면에 걸리는 고리는 스위치를 꺼도 돌아 옛 화면을 바꾸므로
            모두 막는다. 새로 보태는 기능이면 템플릿에 값을 보태는 것만은 둔다. 공용 틀이 그 기능의 단추를 그릴지 물어야 한다.

    Raises:
        ValueError: blueprint 이름이 겹치거나, 옛 주소가 받던 길을 가로채거나, 막은 고리를 달았다.
    """
    stand_in = Flask(__name__, static_folder=None)
    stand_in.url_map.converters = app.url_map.converters
    before = _everywhere(stand_in)
    for blueprint in blueprints:
        if blueprint.name in app.blueprints:
            raise ValueError(f"이미 있는 blueprint 이름: {blueprint.name}")
        stand_in.register_blueprint(blueprint)
    allowed = () if replaces_old else ("template_context_processors",)
    if added := [name for name, hooks in _everywhere(stand_in).items() if hooks != before[name] and name not in allowed]:
        raise ValueError(f"모든 화면에 걸리는 고리: {', '.join(added)}")
    for rule in stand_in.url_map.iter_rules():
        if not rule.build_only:
            _check_address(app.url_map, rule)


def _everywhere(app: Flask) -> dict[str, Any]:
    """모든 화면에 걸리는 것을 종류별로."""
    found: dict[str, Any] = {name: list(getattr(app, name).get(None, ())) for name in _HOOKS}
    found["teardown_appcontext_funcs"] = list(app.teardown_appcontext_funcs)
    found["error_handler_spec"] = {code: dict(handlers) for code, handlers in app.error_handler_spec[None].items() if handlers}
    for name in ("filters", "tests", "globals"):
        found[f"jinja_{name}"] = dict(getattr(app.jinja_env, name))
    return found


def _check_address(old: Map, rule: Rule) -> None:
    """보기 주소를 넣어 옛 주소가 이미 답하는지 본다. 둘 가운데 누가 먼저 받을지는 따지지 않는다. 어느 쪽이든 읽는 사람이 헷갈린다."""
    paths = list(_paths(rule))
    if not paths:
        raise ValueError(f"{rule.rule} 의 빈칸에 넣어 볼 값을 찾지 못했다")
    for path in paths:
        for method in sorted((rule.methods or {"GET"}) - {"HEAD", "OPTIONS"}):
            if answerer := _answerer(old, path, method):
                raise ValueError(f"{rule.rule} 이(가) 옛 주소가 받는 길과 겹친다: {method} {path} ({answerer})")


def _paths(rule: Rule) -> Iterator[str]:
    """빈칸마다 받아 주는 보기 값을 넣은 주소들."""
    blanks = rule._converters  # noqa: SLF001 — 빈칸이 받는 꼴을 알려 주는 공개된 길이 없다
    fits = [[value for value in (*_SAMPLES, *sorted(getattr(blank, "items", ()))) if re.fullmatch(blank.regex, value)]
            for blank in blanks.values()]
    for values in product(*fits):
        if built := rule.build(dict(zip(blanks, values, strict=True)), append_unknown=False):
            yield built[1]


def _answerer(addresses: Map, path: str, method: str) -> str | None:
    """이 길을 받는 endpoint. 다른 길로 넘겨 주기만 해도 받는 것으로 본다."""
    try:
        return addresses.bind("localhost").match(path, method)[0]
    except RequestRedirect as redirect:
        return redirect.new_url
    except (NotFound, MethodNotAllowed):
        return None
