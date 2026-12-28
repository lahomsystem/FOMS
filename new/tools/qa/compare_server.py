"""비교용 서버 안에서 도는 기록 장치. 준비물 서버(`tools/qa/fixtures`)가 환경변수를 보고 켠다.

- 시각을 멈춘다. 요청 머리글 `X-QA-Step: n` 이 오면 멈춘 시각을 n분 뒤로 옮긴다. DB 의 now() 도 같은 시각을 준다.
- 요청마다 SQL 을 몇 번 불렀는지 세어 응답 머리글 `X-QA-Sql` 에 싣는다.
- 대기열에 넣은 일 · 실시간 신호 · 바깥으로 보내려던 요청의 내용을 `effects.jsonl` 에 적는다(실제로 보내지 않는다).
- 고른 파일의 어느 줄이 실행됐는지 적어 `/__qa__/lines` 로 알려 준다.
"""
from __future__ import annotations

import datetime
import hashlib
import json
import os
import re
import sys
import threading
import urllib.parse
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Callable, Iterable

CLOCK_ENV = "FOMS_COMPARE_CLOCK"
LINES_ENV = "FOMS_COMPARE_LINES"
EFFECTS_NAME = "effects.jsonl"
STEP_HEADER = "X-QA-Step"
SQL_HEADER = "X-QA-Sql"
LINES_PATH = "/__qa__/lines"
#: 구역 스위치 값이 든 줄(`foms/platform/area_switch.py` 의 SETTING_KEY). 아직 스위치가 없던 옛 코드와도 견주므로 불러 쓰지 않고 적는다.
SWITCH_KEY = "area_switches"
_SECRET_NAME = re.compile(r"key|token|secret|sign|password", re.I)
_LOCAL_HOSTS = ("127.0.0.1", "localhost", "::1")


def _plain(value: Any) -> str:
    """JSON 으로 못 적는 값. 실행마다 바뀌는 메모리 주소가 남지 않게 속성으로 적는다."""
    return f"{type(value).__name__} {vars(value)}" if hasattr(value, "__dict__") else repr(value)


class Effects:
    """서버 밖으로 나가는 일을 한 줄씩 적는 장부."""

    def __init__(self, path: Path) -> None:
        self.path, self._lock = path, threading.Lock()
        path.write_text("", encoding="utf-8")

    def note(self, kind: str, **what: Any) -> None:
        """한 건을 적는다. JSON 으로 못 적는 값은 `_plain` 으로 적는다."""
        line = json.dumps({"kind": kind, **what}, ensure_ascii=False, sort_keys=True, default=_plain)
        with self._lock, self.path.open("a", encoding="utf-8") as fh:
            fh.write(line + "\n")


class _FakeRedis:
    """대기열 코드가 쓰는 만큼만 흉내 낸 Redis(같은 일을 두 번 넣지 않는 자물쇠)."""

    def __init__(self) -> None:
        self._values: dict[str, Any] = {}

    def ping(self) -> bool:
        return True

    def set(self, name: str, value: Any, nx: bool = False, **_: Any) -> bool | None:
        if nx and name in self._values:
            return None
        self._values[name] = value
        return True

    def get(self, name: str) -> Any:
        return self._values.get(name)

    def delete(self, *names: str) -> int:
        return sum(self._values.pop(name, None) is not None for name in names)


class RecordingQueue:
    """RQ 대기열 자리에 놓는 기록 장치. 일을 넣는 척하고 내용만 적는다."""

    def __init__(self, effects: Effects) -> None:
        self.name, self.connection, self._effects = "default", _FakeRedis(), effects

    def enqueue(self, func: Any, *args: Any, **options: Any) -> SimpleNamespace:
        """넣은 일의 함수 · 인자 · 옵션을 적는다."""
        name = func if isinstance(func, str) else f"{func.__module__}.{func.__qualname__}"
        self._effects.note("대기열", func=name, args=list(args), options=options)
        return SimpleNamespace(id=options.get("job_id") or "job")

    def enqueue_in(self, delay: Any, func: Any, *args: Any, **options: Any) -> SimpleNamespace:
        return self.enqueue(func, *args, after=str(delay), **options)

    def enqueue_at(self, when: Any, func: Any, *args: Any, **options: Any) -> SimpleNamespace:
        return self.enqueue(func, *args, at=str(when), **options)


class Clock:
    """멈춘 시각. 요청 차례마다 1분씩 옮긴다."""

    def __init__(self, start: str) -> None:
        import time_machine

        self.start = datetime.datetime.fromisoformat(start)
        self._on_move: list[Callable[[datetime.datetime], None]] = []
        self._traveller = time_machine.travel(self.start, tick=False).start()

    def step(self, minutes: float) -> None:
        """시작 시각에서 `minutes` 분 뒤로 옮긴다."""
        moment = self.start + datetime.timedelta(minutes=minutes)
        self._traveller.move_to(moment, tick=False)
        for tell in self._on_move:
            tell(moment)

    def follow_in_db(self, engine: Any) -> None:
        """DB 의 now() 도 멈춘 시각을 주게 한다. 표를 만들기 전에 부른다(기본값 now() 가 만들 때 묶인다)."""
        from sqlalchemy import event, text

        if engine.dialect.name == "sqlite":
            def set_clock(connection: Any, _record: Any) -> None:
                connection.create_function("current_timestamp", 0, lambda: datetime.datetime.now(
                    datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S"))
            event.listen(engine, "connect", set_clock)
        else:
            admin = engine.execution_options(isolation_level="AUTOCOMMIT")
            with admin.connect() as db:
                name = db.execute(text("select current_database()")).scalar_one()
                db.execute(text("create schema qa_clock"))
                db.execute(text("create table qa_clock.moment as select cast(:m as timestamptz) as at"), {"m": self.start})
                db.execute(text("create function public.now() returns timestamptz language sql stable "
                                "as 'select at from qa_clock.moment'"))
                db.execute(text(f'alter database "{name}" set search_path = public, pg_catalog'))

            def tell(moment: datetime.datetime) -> None:
                with admin.connect() as db:
                    db.execute(text("update qa_clock.moment set at = :m"), {"m": moment})
            self._on_move.append(tell)
        engine.dispose()


def _hide_secrets(url: str) -> str:
    """주소에 든 열쇠 값을 지문으로 바꾼다. 값이 달라진 것은 여전히 드러난다."""
    parts = urllib.parse.urlsplit(url)
    query = [(k, hashlib.sha256(v.encode()).hexdigest()[:8] if _SECRET_NAME.search(k) else v)
             for k, v in urllib.parse.parse_qsl(parts.query, keep_blank_values=True)]
    return urllib.parse.urlunsplit(parts._replace(query=urllib.parse.urlencode(query)))


def _as_text(body: Any) -> str:
    if body is None or isinstance(body, str):
        return body or ""
    return body.decode("utf-8", "replace") if isinstance(body, (bytes, bytearray)) else type(body).__name__


def record_outbound(effects: Effects) -> None:
    """requests · boto3(urllib3)와 httpx 로 나가는 요청의 방법 · 주소 · 본문을 적는다. 막는 일은 준비물 서버가 한다."""
    from urllib3.connectionpool import HTTPConnectionPool

    real_urlopen = HTTPConnectionPool.urlopen

    def urlopen(self: Any, method: str, url: str, body: Any = None, *args: Any, **kw: Any) -> Any:
        if self.host not in _LOCAL_HOSTS:
            effects.note("바깥", method=method, url=_hide_secrets(f"{self.scheme}://{self.host}{url}"), body=_as_text(body))
        return real_urlopen(self, method, url, body, *args, **kw)

    HTTPConnectionPool.urlopen = urlopen
    for name in ("httpx", "httpx2"):
        try:
            transport = __import__(name).HTTPTransport
        except ImportError:
            continue
        _record_httpx(transport, effects)


def _record_httpx(transport: Any, effects: Effects) -> None:
    real = transport.handle_request

    def handle_request(self: Any, request: Any) -> Any:
        if request.url.host not in _LOCAL_HOSTS:
            effects.note("바깥", method=request.method, url=_hide_secrets(str(request.url)), body=_as_text(request.read()))
        return real(self, request)

    transport.handle_request = handle_request


def record_signals(effects: Effects) -> None:
    """Socket.IO 로 보내는 실시간 신호를 적고, 원래대로 보낸다."""
    from flask_socketio import SocketIO

    real_emit = SocketIO.emit

    def emit(self: Any, event: str, *args: Any, **kw: Any) -> Any:
        effects.note("신호", event=event, args=list(args), to=kw.get("to") or kw.get("room"), namespace=kw.get("namespace"))
        return real_emit(self, event, *args, **kw)

    SocketIO.emit = emit


class SqlCounter:
    """요청 하나가 부른 SQL 횟수. 요청은 스레드 하나에서 도므로 스레드마다 센다.

    구역 스위치를 읽는 것은 세지 않는다. 3초에 한 번만 읽어서, 어느 요청에 걸리는지가 돌릴 때마다 다르다.
    """

    def __init__(self, engine: Any) -> None:
        from sqlalchemy import event

        self._local = threading.local()
        event.listen(engine, "before_cursor_execute", self._add)

    def _add(self, _connection: Any, _cursor: Any, sql: str, values: Any, *_: Any) -> None:
        if not ("system_settings" in sql and SWITCH_KEY in str(values)):
            self._local.count = getattr(self._local, "count", 0) + 1

    def wrap(self, inner: Any) -> Any:
        """횟수를 0 에서 세고 응답 머리글에 싣는 WSGI 앱."""
        def wsgi(environ: dict[str, Any], start_response: Any) -> Any:
            self._local.count = 0
            return inner(environ, lambda status, headers, *rest: start_response(
                status, [*headers, (SQL_HEADER, str(self._local.count))], *rest))
        return wsgi


class LineRecorder:
    """고른 폴더 · 파일에서 실행된 줄 번호를 모은다."""

    def __init__(self, tree: str, prefixes: Iterable[str]) -> None:
        self._tree = Path(tree).resolve()
        self._prefixes = tuple(p.strip("/") for p in prefixes)
        self._names: dict[str, str | None] = {}
        self.hits: dict[str, set[int]] = {}
        mon = sys.monitoring
        mon.use_tool_id(mon.COVERAGE_ID, "foms_compare")
        mon.register_callback(mon.COVERAGE_ID, mon.events.LINE, self._on_line)
        mon.set_events(mon.COVERAGE_ID, mon.events.LINE)

    def _wanted(self, filename: str) -> str | None:
        try:
            rel = Path(filename).resolve().relative_to(self._tree).as_posix()
        except (ValueError, OSError):
            return None
        return rel if any(rel == p or rel.startswith(p + "/") for p in self._prefixes) else None

    def _on_line(self, code: Any, line: int) -> Any:
        name = code.co_filename
        if name not in self._names:
            self._names[name] = self._wanted(name)
        if self._names[name]:
            self.hits.setdefault(self._names[name], set()).add(line)
        return sys.monitoring.DISABLE


class Recorders:
    """준비물 서버가 앱을 읽기 전에 만들고, 읽은 뒤 `attach` 를 부른다."""

    def __init__(self, tree: str, folder: Path) -> None:
        self.effects = Effects(folder / EFFECTS_NAME)
        self.clock = Clock(os.environ[CLOCK_ENV])
        wanted = [p for p in os.environ.get(LINES_ENV, "").split(",") if p]
        self.lines = LineRecorder(tree, wanted) if wanted else None
        record_outbound(self.effects)
        record_signals(self.effects)

    def attach(self, flask_app: Any, engine: Any) -> None:
        """대기열을 바꾸고, 요청 앞에 시각 옮기기와 SQL 세기를 끼운다."""
        from foms.services.jobs import queue

        queue._rq_queue = RecordingQueue(self.effects)
        inner = SqlCounter(engine).wrap(flask_app.wsgi_app)

        def wsgi(environ: dict[str, Any], start_response: Any) -> Any:
            if environ.get("PATH_INFO") == LINES_PATH:
                hits = {k: sorted(v) for k, v in (self.lines.hits if self.lines else {}).items()}
                start_response("200 OK", [("Content-Type", "application/json")])
                return [json.dumps(hits).encode()]
            step = environ.get("HTTP_" + STEP_HEADER.upper().replace("-", "_"))
            if step:
                self.clock.step(int(step))
            return inner(environ, start_response)

        flask_app.wsgi_app = wsgi


def move_settings_to_db() -> None:
    """출고 설정 파일을 DB 로 미리 옮겨 둔다. 앱은 처음 읽을 때 옮기는데, 셸이 틈날 때 다른 화면을 받으며 읽어서 그때가 돌릴 때마다 다르다."""
    from foms.services.erp_shipment_settings import load_erp_shipment_settings

    load_erp_shipment_settings()


def from_env(tree: str, folder: Path) -> Recorders | None:
    """비교 도구가 띄운 서버면 기록 장치를 켜고, 아니면 None."""
    return Recorders(tree, folder) if os.environ.get(CLOCK_ENV) else None
