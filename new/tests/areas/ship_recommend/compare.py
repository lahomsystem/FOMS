"""옛 코드와 새 코드를 똑같은 자리에서 한 번씩 돌려 남긴 자취를 견준다."""

from __future__ import annotations

import logging
import re
import threading
import uuid
from ast import literal_eval
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from itertools import groupby
from types import SimpleNamespace
from typing import Any, Callable

import time_machine
from sqlalchemy import event, select

from db import Base, db_session, engine
from foms.areas.ship_recommend.service import nearby, nearby_targets
from foms.services import schedule_recommendations
from foms.services import shipment_as_recommendation_cache as asrec_cache
from foms.services.common import dashboard_cache
from foms.services.common.address_converter import FOMSAddressConverter
from foms.services.notifications import installer_notices
from foms.services.orders import as_log
from tests.conftest import _reset_database_to_fresh, _reset_db_derived_process_caches

NOW = "2031-03-05T02:00:00+00:00"
TODAY = "2031-03-05"
#: 견주는 동안 가짜로 바꿔 두므로, 저장해 둔 추천을 정말 지우는 함수는 미리 붙들어 둔다.
FORGET_RECOMMENDATIONS = asrec_cache.invalidate_shipment_as_recommendation_cache


class Kakao:
    """좌표와 길을 찾아 주는 바깥 서버 대신. 부른 것을 적어 둔다."""

    def __init__(self, trace: "Trace") -> None:
        self.trace = trace
        self.fail_route = False

    def analyze_address(self, address: str) -> tuple:
        self.trace.outside("address", address)
        if "모름" in address:
            return None, None, "failed", None
        return 37.3 + (len(address) % 7) / 100, 127.1, "ok", None

    def calculate_route(self, *points: float, timeout: float | None = None) -> dict[str, Any]:
        self.trace.outside("route", (points, timeout))
        if self.fail_route:
            return {"status": "error", "message": "길 없음"}
        far = round(abs(points[2] - points[0]) * 100, 1)
        return {"status": "success", "distance_km": far, "duration_min": int(far * 3)}


class Trace:
    """한 번 돌리는 동안 나간 SQL · 커밋 · 바깥 일 · 로그를 차례대로 적는다."""

    def __init__(self) -> None:
        self.steps: list[Any] = []
        self.calls: list[Any] = []
        self.lock = threading.Lock()
        self.on = False

    def step(self, *what: Any) -> None:
        if self.on:
            self.steps.append(what)

    def outside(self, *what: Any) -> None:
        """여러 스레드가 함께 부르므로 부른 것은 따로 모으고, 처음 부른 때만 차례에 넣는다."""
        with self.lock:
            if not self.calls:
                self.step("outside begins")
            self.calls.append(what)


class _Logs(logging.Handler):
    def __init__(self, trace: Trace) -> None:
        super().__init__(logging.INFO)
        self.trace = trace

    def emit(self, record: logging.LogRecord) -> None:
        if "[AS" in str(record.msg):
            message = re.sub(r"total_ms=\d+", "total_ms=", record.getMessage())
            self.trace.step("log", record.levelname, message, bool(record.exc_info))


def _steady(row: Any) -> dict[str, Any]:
    """돌릴 때마다 달라지는 값(비밀번호 해시 · DB 가 스스로 적는 진짜 시각)을 뺀 한 줄."""
    return {
        name: "진짜 시각" if isinstance(value, datetime) and value.year < int(NOW[:4]) else value
        for name, value in row.items() if name != "password"
    }


def saved_rows() -> dict[str, list]:
    """지금 저장돼 있는 모든 표의 모든 줄."""
    db_session.remove()
    with engine.connect() as conn:
        return {
            table.name: sorted((_steady(row) for row in conn.execute(select(table)).mappings()), key=repr)
            for table in Base.metadata.sorted_tables
        }


def answer_of(response: Any) -> tuple:
    """답에서 견줄 것. 걸린 시간은 돌릴 때마다 다르므로 머리글의 이름만 본다."""
    phases = re.sub(r"=[\d.]+", "=", response.headers.get("X-FOMS-EPT-B7-PHASES", ""))
    return response.status_code, response.data, response.headers.get("X-FOMS-EPT-B7-ROUTE"), phases, [
        name for name, _ in response.headers
    ]


def first_difference(where: str, old: Any, new: Any) -> str:
    """처음으로 다른 곳을 찾아 옛것과 새것을 나란히 적는다."""
    if type(old) is type(new) and isinstance(old, dict) and old.keys() == new.keys():
        old, new, names = list(old.values()), list(new.values()), list(old)
    elif type(old) is type(new) and isinstance(old, (list, tuple)):
        names = list(range(max(len(old), len(new))))
        old, new = [*old, *["(없음)"] * (len(names) - len(old))], [*new, *["(없음)"] * (len(names) - len(new))]
    else:
        return f"{where}\n옛것: {old!r}\n새것: {new!r}"
    at = next(i for i in range(len(names)) if old[i] != new[i])
    return first_difference(f"{where}[{names[at]}]", old[at], new[at])


def one_worker(max_workers: int) -> ThreadPoolExecutor:
    """일꾼 하나짜리 스레드 묶음. 여럿이 돌면 옛 코드끼리 견줘도 가끔 어긋난다.

    길을 새로 찾은 횟수는 여러 스레드가 잠금 없이 함께 더해 하나씩 빠지고, 거리가 같은 주문은 먼저 끝난 것이 앞선다.
    """
    return ThreadPoolExecutor(max_workers=min(max_workers, 1))


DOCUMENTS_BEFORE_FLUSH = (
    "SELECT orders.id, orders.structured_data \nFROM orders \nWHERE orders.id IN (?, ?)"
)


def _settled(steps: list[Any]) -> list[Any]:
    """바로 이어진 같은 SELECT 끼리만 값 차례로 놓는다.

    고친 주문이 둘이면 SQLAlchemy 가 저장 직전에 딸린 날짜를 읽는 차례가 돌릴 때마다 달라져,
    옛 코드끼리 견줘도 어긋난다. 저장 직전에 두 주문의 문서를 읽는 IN 의 번호도 같다. 다른 글자의 SQL 이나 commit 을 건너뛰어 옮기지는 않는다.
    """
    settled: list[Any] = []
    for what, group in groupby(steps, key=lambda step: step[0]):
        same = list(group)
        if what == DOCUMENTS_BEFORE_FLUSH:
            same = [(what, repr(tuple(sorted(literal_eval(ids))))) for _, ids in same]
        settled.extend(sorted(same, key=repr) if what.startswith("SELECT") else same)
    return settled


class Bench:
    """``both`` 에 준비와 할 일을 주면 옛것과 새것을 돌려 견주고 새것의 결과를 돌려준다."""

    def __init__(self, monkeypatch: Any, modes: dict[str, str]) -> None:
        self.monkeypatch = monkeypatch
        self.modes = modes
        self.trace = Trace()
        self.kakao = Kakao(self.trace)

    def _watch(self, trace: Trace, kakao: Kakao) -> None:
        patch = self.monkeypatch.setattr
        numbers = iter(range(1, 100_000))
        patch(uuid, "uuid4", lambda: uuid.UUID(int=next(numbers)))
        patch(as_log, "secrets", SimpleNamespace(token_hex=lambda size: f"{next(numbers):0{size * 2}x}"))
        patch(FOMSAddressConverter, "analyze_address", lambda _self, address: kakao.analyze_address(address))
        patch(FOMSAddressConverter, "calculate_route", lambda _self, *a, **k: kakao.calculate_route(*a, **k))
        for module in (schedule_recommendations, nearby, nearby_targets):
            patch(module, "ThreadPoolExecutor", one_worker)
        patch(dashboard_cache, "invalidate_dashboard_families", lambda *names: trace.step("board cache", names))
        patch(
            asrec_cache, "invalidate_shipment_as_recommendation_cache",
            lambda *, reason="": trace.step("recommend cache", reason),
        )
        patch(
            installer_notices, "notify_installer_assigned",
            lambda _db, order, names, actor_user_id=None: trace.step("notice", order.id, list(names), actor_user_id),
        )

    def run(self, mode: str, prepare: Callable[[], Any], act: Callable[[Any], Any]) -> dict[str, Any]:
        """처음부터 다시 준비해 ``act`` 를 한 번 돌리고 자취를 돌려준다."""
        fail_route = self.kakao.fail_route
        self.trace, trace = Trace(), None
        trace = self.trace
        self.kakao = Kakao(trace)
        self.kakao.fail_route = fail_route
        _reset_database_to_fresh()
        _reset_db_derived_process_caches()
        self._watch(trace, self.kakao)
        FORGET_RECOMMENDATIONS()
        asrec_cache.reset_asrec_cache_runtime_for_tests()
        self.modes["ship_recommend"] = "all" if mode == "new" else "old"
        listeners = {
            "before_cursor_execute": lambda _c, _cu, sql, params, _ctx, _many: trace.step(sql, repr(params)),
            "commit": lambda _c: trace.step("commit"),
            "rollback": lambda _c: trace.step("rollback"),
        }
        logs = _Logs(trace)
        with time_machine.travel(NOW, tick=False):
            ready = prepare()
            db_session.remove()
            for name, listener in listeners.items():
                event.listen(engine, name, listener)
            logging.getLogger().addHandler(logs)
            trace.on = True
            try:
                result = act(ready)
            finally:
                trace.on = False
                logging.getLogger().removeHandler(logs)
                for name, listener in listeners.items():
                    event.remove(engine, name, listener)
        return {
            "answer": result, "steps": _settled(trace.steps), "calls": sorted(trace.calls, key=repr), "saved": saved_rows(),
        }

    def both(self, prepare: Callable[[], Any], act: Callable[..., Any]) -> dict[str, Any]:
        """옛것과 새것을 돌려 답 · 차례 · 바깥 일 · 저장한 것이 모두 같은지 본다."""
        old = self.run("old", prepare, lambda ready: act(ready, "old"))
        new = self.run("new", prepare, lambda ready: act(ready, "new"))
        for part in ("answer", "steps", "calls", "saved"):
            assert new[part] == old[part], first_difference(part, old[part], new[part])
        return new
