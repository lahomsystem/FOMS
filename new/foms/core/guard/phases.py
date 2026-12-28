"""모든 요청이 지나는 자리마다 걸린 시간을 재서, 느린 요청 로그와 응답 머리글에 한 줄로 적는다.

화면마다 재는 코드를 심지 않고 Flask · Jinja · SQLAlchemy 가 반드시 지나는 함수를 감싼다. 시간만 재고
결과는 건드리지 않으며, 재다가 실패해도 요청은 그대로 간다. 권한을 가리는 데 쓰지 않는다.

======  ==================================================================  =================
칸      무엇                                                                적는 꼴
======  ==================================================================  =================
pre     화면 함수가 돌기 전에 하는 확인 전부                                ms
ctx     화면 틀에 넣을 값을 만드는 함수(컨텍스트 프로세서) 전부             ms/횟수
tpl     화면 틀 그리기. 안에서 또 그리면 바깥 것만 시간에 넣는다            ms/횟수
cmp     화면 틀 파일을 읽어 옮기기. 한 번 옮긴 것은 다시 하지 않는다        ms/횟수
sql     SQL 실행                                                            ms/문장 수
sqlr    그 가운데 화면 틀을 그리는 동안 실행된 것                           ms/문장 수
acq     DB 연결 얻기. 빈 연결을 기다리거나 새로 만든 시간도 든다            ms/횟수
conn    이 요청 동안 새로 만든 DB 연결                                      수
cpu     요청 동안 프로세스가 계산한 시간. 함께 돌던 다른 요청의 몫도 든다   ms
gc2     요청 동안 일어난 전체 메모리 청소(2세대)                            횟수/ms
ctxp    ctx 가운데 오래 걸린 함수 하나하나. 있을 때만 맨 끝에 붙는다        이름:ms/SQL ms,…
======  ==================================================================  =================

읽는 법: 전체 시간이 긴데 ``cpu`` 가 작으면 무언가를 기다린 것이다. ``sql`` 이 크면 DB, ``acq`` 가 크면 모자란 연결,
둘 다 아니면 Redis · 바깥 서버 · 잠금이다. ``cpu`` 가 전체 시간과 비슷하면 계산이 오래 걸린 것이고,
어디서 걸렸는지는 ``tpl`` · ``cmp`` · ``gc2`` 로 가린다.
그리는 도중에 세는 값(메뉴 옆 건수 등)은 ``ctxp`` 가 아니라 ``sqlr`` · ``tpl`` 에 잡힌다.
"""

from __future__ import annotations

import functools
import gc
import inspect
import logging
import re
import time
from collections.abc import Callable
from typing import Any, Final

from flask import Flask, before_render_template, g, has_request_context, request, template_rendered
from sqlalchemy import event

logger = logging.getLogger("foms.services.common.request_phase_profile")

__all__ = [
    "CTXP_MIN_MS",
    "HEADER_REQ_DIAG",
    "format_request_diag",
    "install_request_phase_profile",
]

#: HTML 응답에 이 이름으로 붙는다. 로그를 열지 않고도 브라우저에서 읽으려는 것이다.
HEADER_REQ_DIAG: Final[str] = "X-FOMS-REQ-DIAG"
_G_KEY: Final[str] = "_foms_req_diag"
_INSTALLED_ATTR: Final[str] = "_foms_req_diag_installed"

#: ``ctxp`` 에 적는 가장 짧은 시간(ms). 더 짧은 함수까지 적으면 줄만 길어진다.
CTXP_MIN_MS: Final[float] = 5.0

#: 감싼 함수에 붙이는 표식. 값은 로그에 적을 이름이고, 두 번 감싸지 않는 데 쓴다.
_CTXP_LABEL_ATTR: Final[str] = "_foms_req_diag_ctxp_label"

#: 앱에 붙이는 장부(이름 → 감싸기 전 함수). 이름이 같은 다른 함수를 가려낸다.
_CTXP_LABELS_ATTR: Final[str] = "_foms_req_diag_ctxp_labels"

#: 로그 한 줄에서 칸을 나누는 글자(``;`` ``,`` ``:`` ``/`` 빈칸)가 이름에 섞이지 않게 한다.
_CTXP_UNSAFE_RE: Final[re.Pattern[str]] = re.compile(r"[^A-Za-z0-9_.#-]")

#: 프로세스가 켜진 뒤 일어난 전체 메모리 청소. 요청은 처음과 끝의 차이만 본다.
#: 다른 요청이 일으킨 청소라도 이 요청을 멈춰 세웠으면 이 요청의 몫이다.
_GC_FULL: dict[str, float] = {"n": 0, "ms": 0.0, "t0": 0.0}
_sql_hooked_engines: set[int] = set()


def _ms_since(started: float) -> float:
    return (time.perf_counter() - started) * 1000.0


def _diag() -> dict[str, Any] | None:
    """지금 요청의 기록. 요청 밖이거나 재기를 시작하지 않았으면 None 이다."""
    if not has_request_context():
        return None
    return getattr(g, _G_KEY, None)


def _add(key: str, ms: float, count_key: str | None = None) -> None:
    """지금 요청의 기록에 시간을 더하고, ``count_key`` 를 주면 횟수도 하나 올린다."""
    d = _diag()
    if d is None:
        return
    d[key] = d.get(key, 0.0) + ms
    if count_key:
        d[count_key] = d.get(count_key, 0) + 1


def _timed(func: Callable[..., Any], key: str, count_key: str | None = None) -> Callable[..., Any]:
    """``func`` 가 걸린 시간을 ``key`` 칸에 더한다. 예외가 나도 더한다."""

    def run(*args: Any, **kwargs: Any) -> Any:
        started = time.perf_counter()
        try:
            return func(*args, **kwargs)
        finally:
            _add(key, _ms_since(started), count_key)

    return run


def _start_request_diag() -> None:
    """요청이 막 시작됐을 때의 값을 적어 둔다."""
    setattr(g, _G_KEY, {
        "_cpu0": time.process_time(),
        "_gc_n0": _GC_FULL["n"],
        "_gc_ms0": _GC_FULL["ms"],
        "_tpl_stack": [],
    })


def format_request_diag() -> str:
    """지금 요청의 기록을 로그와 머리글에 적을 한 줄로 만든다. 요청 밖이면 빈 글이다.

    ``pre=3;ctx=1/2;tpl=640/1;cmp=0/0;sql=35/14;sqlr=0/0;acq=1/2;conn=0;cpu=120;gc2=0/0``
    꼴이고, 오래 걸린 함수가 있으면 끝에 ``;ctxp=inject_status_list:612/598,inject_menu:7/6`` 이 붙는다.
    """
    try:
        d = _diag()
        if d is None:
            return ""
        cpu_ms = (time.process_time() - d["_cpu0"]) * 1000.0
        gc_n = int(_GC_FULL["n"] - d["_gc_n0"])
        gc_ms = _GC_FULL["ms"] - d["_gc_ms0"]
        return (
            f"pre={d.get('pre', 0.0):.0f}"
            f";ctx={d.get('ctx', 0.0):.0f}/{d.get('ctx_n', 0)}"
            f";tpl={d.get('tpl', 0.0):.0f}/{d.get('tpl_n', 0)}"
            f";cmp={d.get('cmp', 0.0):.0f}/{d.get('cmp_n', 0)}"
            f";sql={d.get('sql', 0.0):.0f}/{d.get('sql_n', 0)}"
            f";sqlr={d.get('sqlr', 0.0):.0f}/{d.get('sqlr_n', 0)}"
            f";acq={d.get('acq', 0.0):.0f}/{d.get('acq_n', 0)}"
            f";conn={d.get('conn_n', 0)}"
            f";cpu={cpu_ms:.0f}"
            f";gc2={gc_n}/{gc_ms:.0f}"
        ) + _format_ctxp(d)
    except Exception:  # noqa: BLE001 — 시간을 못 적어도 응답은 나가야 한다
        logger.debug("[REQ-DIAG] format skipped", exc_info=True)
        return ""


def _format_ctxp(d: dict[str, Any]) -> str:
    """오래 걸린 함수를 긴 것부터 적는다. 없으면 빈 글이다."""
    slow = [(label, ms, sql_ms) for label, (ms, sql_ms) in (d.get("_ctxp") or {}).items() if ms >= CTXP_MIN_MS]
    if not slow:
        return ""
    slow.sort(key=lambda item: item[1], reverse=True)
    return ";ctxp=" + ",".join(f"{label}:{ms:.0f}/{sql_ms:.0f}" for label, ms, sql_ms in slow)


def _ctxp_label(key: str | None, func: Callable[..., Any]) -> str:
    """로그에 적을 함수 이름. 블루프린트에 등록된 것은 앞에 블루프린트 이름을 붙인다."""
    raw = getattr(func, "__qualname__", None) or getattr(func, "__name__", None) or type(func).__name__
    label = str(raw).replace(".<locals>", "").replace("<lambda>", "lambda")
    if key is not None:
        label = f"{key}.{label}"
    return _CTXP_UNSAFE_RE.sub("_", label) or "anon"


def _unused_label(labels: dict[str, Any], key: str | None, func: Callable[..., Any]) -> str:
    """이름이 같은 다른 함수가 이미 있으면 뒤에 ``#2`` · ``#3`` 을 붙여 시간이 섞이지 않게 한다."""
    base = label = _ctxp_label(key, func)
    suffix = 2
    while label in labels and labels[label] is not func:
        label = f"{base}#{suffix}"
        suffix += 1
    return label


def _record_ctxp(d: dict[str, Any], label: str, ms: float, sql_ms: float) -> None:
    slot = d.setdefault("_ctxp", {}).setdefault(label, [0.0, 0.0])
    slot[0] += ms
    slot[1] += sql_ms


def _timed_context_processor(func: Callable[..., Any], label: str) -> Callable[..., Any]:
    """함수 하나를 감싸 걸린 시간과 그 안에서 기다린 SQL 을 적는다. 답은 그대로 돌려준다."""

    @functools.wraps(func)
    def run(*args: Any, **kwargs: Any) -> Any:
        d = _diag()
        if d is None:
            return func(*args, **kwargs)
        started = time.perf_counter()
        sql_before = d.get("sql", 0.0)
        try:
            return func(*args, **kwargs)
        finally:
            try:
                _record_ctxp(d, label, _ms_since(started), d.get("sql", 0.0) - sql_before)
            except Exception:  # noqa: BLE001 — 시간을 못 적어도 함수의 답은 돌려줘야 한다
                logger.debug("[REQ-DIAG] ctxp record skipped", exc_info=True)

    setattr(run, _CTXP_LABEL_ATTR, label)
    return run


def _wrap_context_processors(app: Flask, *, this_request: bool) -> None:
    """화면 틀에 넣을 값을 만드는 함수를 감싼다.

    ``this_request`` 면 Flask 가 이번에 부를 것(앱과 지금 요청의 블루프린트)만 보고, 아니면 모두 본다.

    앱을 다 꾸린 뒤에 등록되는 함수도 있어 화면을 그릴 때마다 다시 부른다. 이미 감싼 것은 표식을 보고 지나간다.
    """
    labels: dict[str, Any] = app.__dict__.setdefault(_CTXP_LABELS_ATTR, {})
    registry = app.template_context_processors
    if this_request:
        keys = [None, *(request.blueprints if has_request_context() else ())]
    else:
        keys = list(registry)
    for key in keys:
        # 없는 칸을 바로 읽으면 Flask 의 목록에 빈 칸이 생긴다.
        if key not in registry:
            continue
        funcs = registry[key]
        for index, func in enumerate(funcs):
            # async 함수를 감싸면 Flask 가 보통 함수로 알고 기다리지 않는다.
            if getattr(func, _CTXP_LABEL_ATTR, None) is not None or inspect.iscoroutinefunction(func):
                continue
            label = _unused_label(labels, key, func)
            labels[label] = func
            funcs[index] = _timed_context_processor(func, label)


def _try_wrap_context_processors(app: Flask, *, this_request: bool) -> None:
    try:
        _wrap_context_processors(app, this_request=this_request)
    except Exception:  # noqa: BLE001 — 함수마다 재지 못해도 화면은 그려야 한다
        logger.debug("[REQ-DIAG] ctxp wrap skipped", exc_info=True)


def _gc_callback(phase: str, info: dict[str, Any]) -> None:
    """전체 메모리 청소만 센다. 0 · 1세대는 짧고 잦아서 세지 않는다."""
    if info.get("generation") != 2:
        return
    if phase == "start":
        _GC_FULL["t0"] = time.perf_counter()
    elif phase == "stop" and _GC_FULL["t0"]:
        _GC_FULL["ms"] += _ms_since(_GC_FULL["t0"])
        _GC_FULL["n"] += 1
        _GC_FULL["t0"] = 0.0


def _on_before_render(sender: Any, template: Any = None, context: Any = None, **_: Any) -> None:
    d = _diag()
    if d is not None:
        d["_tpl_stack"].append(time.perf_counter())


def _on_rendered(sender: Any, template: Any = None, context: Any = None, **_: Any) -> None:
    d = _diag()
    if d is None or not d["_tpl_stack"]:
        return
    started = d["_tpl_stack"].pop()
    d["tpl_n"] = d.get("tpl_n", 0) + 1
    # 안에서 또 그린 시간은 바깥 시간에 이미 들어 있다.
    if not d["_tpl_stack"]:
        d["tpl"] = d.get("tpl", 0.0) + _ms_since(started)


def _on_sql_start(
    conn: Any, cursor: Any, statement: Any, parameters: Any, context: Any, executemany: Any
) -> None:
    if context is not None:
        context._foms_req_diag_t0 = time.perf_counter()


def _on_sql_end(
    conn: Any, cursor: Any, statement: Any, parameters: Any, context: Any, executemany: Any
) -> None:
    started = getattr(context, "_foms_req_diag_t0", None)
    d = _diag() if started is not None else None
    if d is None:
        return
    ms = _ms_since(started)
    _add("sql", ms, "sql_n")
    if d["_tpl_stack"]:
        _add("sqlr", ms, "sqlr_n")


def _on_connect(dbapi_connection: Any, connection_record: Any) -> None:
    d = _diag()
    if d is not None:
        d["conn_n"] = d.get("conn_n", 0) + 1


def _hook_sql(engine: Any) -> None:
    """SQL · 연결 얻기 · 새 연결을 재도록 건다. 같은 엔진에는 한 번만 건다."""
    if engine is None or id(engine) in _sql_hooked_engines:
        return
    event.listen(engine, "before_cursor_execute", _on_sql_start)
    event.listen(engine, "after_cursor_execute", _on_sql_end)
    event.listen(engine, "connect", _on_connect)
    # 연결을 열 때마다 이 함수로 하나를 꺼낸다. 남은 연결이 없으면 여기서 기다린다.
    engine.raw_connection = _timed(engine.raw_connection, "acq", "acq_n")
    _sql_hooked_engines.add(id(engine))


def _time_before_request(app: Flask) -> None:
    preprocess = _timed(app.preprocess_request, "pre")

    def preprocess_request() -> Any:
        try:
            _start_request_diag()
        except Exception:  # noqa: BLE001 — 재기를 시작하지 못해도 요청은 받아야 한다
            logger.debug("[REQ-DIAG] start skipped", exc_info=True)
        return preprocess()

    app.preprocess_request = preprocess_request  # type: ignore[method-assign]


def _time_template_values(app: Flask) -> None:
    update = app.update_template_context

    def update_template_context(context: dict[str, Any]) -> None:
        _try_wrap_context_processors(app, this_request=True)
        update(context)

    app.update_template_context = _timed(update_template_context, "ctx", "ctx_n")  # type: ignore[method-assign]


def install_request_phase_profile(app: Flask, *, engine: Any = None) -> None:
    """앱에 재는 코드를 한 번 건다. ``engine`` 을 주지 않으면 SQL 과 연결 칸은 0 으로 남는다."""
    if getattr(app, _INSTALLED_ATTR, False):
        return
    loader = app.jinja_env.loader
    if loader is not None:
        # Jinja 는 기억해 둔 화면 틀이 없을 때만 이 함수를 부른다.
        loader.load = _timed(loader.load, "cmp", "cmp_n")  # type: ignore[method-assign]
    _time_before_request(app)
    _time_template_values(app)
    before_render_template.connect(_on_before_render, app, weak=False)
    template_rendered.connect(_on_rendered, app, weak=False)
    _hook_sql(engine)
    _try_wrap_context_processors(app, this_request=False)
    if _gc_callback not in gc.callbacks:
        gc.callbacks.append(_gc_callback)
    setattr(app, _INSTALLED_ATTR, True)
