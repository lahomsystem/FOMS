"""대기 장부 워커를 한 폴더에서 정해진 차례로 돌리고, 바퀴마다 남은 것을 `turns.jsonl` 에 적는다. `same_worker.py` 가 폴더마다 하나씩 띄운다.

실제 시작 명령이 부르는 파일을 이 프로세스 안에서 돌린다. 자식 프로세스로 띄우면 바깥으로 나가는 것을 막는 막이가 걸리지 않는다.
"""
from __future__ import annotations

import argparse
import contextlib
import datetime
import importlib
import io
import json
import os
import runpy
import shlex
import signal
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Callable, Iterator

HERE = Path(__file__).resolve().parents[2]
SCRIPT, READY = "tools/ops/run_domain_side_effect_outbox.py", "tools/ops/check_sidefx_readiness.py"
#: 살아 있음 적기를 함께 쓰는 다른 되풀이 가운데 하나.
KIN = "scripts/maintenance/run_share_consult_fallback.py"
#: 두 워커가 같은 때에 줄을 고르게 서로 기다리는 시간. 하나가 막히면 이만큼 뒤에 "함께 고르지 못했다" 로 적힌다.
MEET_SECONDS = 5


class Shop:
    """한 폴더의 워커. 기록 장치와 시계를 쥐고 바퀴를 돌린다."""

    def __init__(self, tree: Path, out: Path, url: str, clock: Any, effects: Path) -> None:
        self.tree, self.out, self.url, self.clock, self.effects = tree, out, url, clock, effects
        self.logs: list[str] = []
        self.sql: list[str] = []
        self.answers: list[str] = []
        self.seconds = 0.0
        self._real_wait = threading.Event.wait

    def move(self, seconds: float) -> None:
        """시계를 처음 시각에서 `seconds` 초 뒤로 옮긴다."""
        self.seconds = seconds
        self.clock.step(seconds / 60)

    def run(self, file: str, *args: str) -> Any:
        """시작 명령이 하듯 그 파일을 돌리고 끝낸 번호를 돌려준다."""
        sys.argv = [file, *args]
        try:
            runpy.run_path(str(self.tree / file), run_name="__main__")
        except SystemExit as stop:
            return stop.code
        return None

    def once(self) -> None:
        self.answers.append(f"끝낸 번호 {self.run(SCRIPT)}")

    def ready(self) -> None:
        """준비됨 판단의 답과 끝낸 번호. 배포가 넘어가도 되는지를 이 답이 정한다."""
        from tools.qa.fixtures.outbox_rows import ASK

        for args in ASK:
            with contextlib.redirect_stdout(io.StringIO()) as said:
                code = self.run(READY, *args)
            self.answers.append(f"{' '.join(args)} -> {code} {' '.join(said.getvalue().split())}")

    def start_args(self) -> list[str]:
        """배포 설정 표에 적힌 시작 명령에서 파일 뒤의 인자."""
        command = importlib.import_module("tools.ops.railway_service_settings").SETTINGS["sidefx"]["startCommand"]
        words = shlex.split(command)
        if words[:2] != ["python", SCRIPT]:
            raise SystemExit(f"시작 명령이 부르는 파일이 바뀌었습니다: {command}")
        return words[2:]

    def loop(self, laps: int, jump_at: int, jump: float) -> None:
        """시작 명령 그대로의 되풀이를 `laps` 바퀴. 쉬는 자리에서 진짜로 쉬지 않고 시계만 옮긴다. `jump_at` 바퀴에는 `jump` 초를 더 옮긴다."""
        waited: list[float] = []
        shop, real_monotonic = self, time.monotonic

        def wait(event: threading.Event, timeout: float | None = None) -> bool:
            if threading.current_thread() is not threading.main_thread() or not _called_from(shop.tree):
                return shop._real_wait(event, timeout)
            waited.append(timeout or 0)
            shop.move(shop.seconds + waited[-1] + (jump if len(waited) == jump_at else 0))
            if len(waited) >= laps:
                signal.raise_signal(signal.SIGTERM)
            return event.is_set()

        threading.Event.wait, time.monotonic = wait, lambda: 1000 + shop.seconds
        try:
            code = self.run(SCRIPT, *self.start_args())
        finally:
            threading.Event.wait, time.monotonic = self._real_wait, real_monotonic
        self.answers.append(f"끝낸 번호 {code} · 바퀴 {len(waited)} · 쉰 시간 {sorted(set(waited))}")

    def without(self, tables: tuple[str, ...], act: Callable[[], None]) -> None:
        """표가 없는 채로 돌린다. 한 걸음이 넘어져도 워커가 멈추지 않고 나머지를 하는지 본다."""
        from tools.qa.worker_records import rename

        for table in tables:
            rename(self.url, table, f"hidden_{table}")
        try:
            act()
        finally:
            for table in tables:
                rename(self.url, f"hidden_{table}", table)

    def kin(self, laps: int) -> None:
        """다른 되풀이를 `laps` 바퀴. 마지막 바퀴에는 살아 있음 표를 감춰, 적지 못해도 멈추지 않는지 본다."""
        from tools.qa.worker_records import rename

        waited: list[float] = []
        real_sleep, table = time.sleep, "side_effect_worker_heartbeats"

        def sleep(seconds: float) -> None:
            if not _called_from(self.tree):
                return real_sleep(seconds)
            waited.append(seconds)
            self.move(self.seconds + seconds)
            if len(waited) == laps - 1:
                rename(self.url, table, "hidden")
            if len(waited) == laps:
                rename(self.url, "hidden", table)
                raise SystemExit("그만")

        time.sleep = sleep
        try:
            with contextlib.redirect_stdout(io.StringIO()) as said:
                code = self.run(KIN, "--loop", "--interval", "60", "--json")
        finally:
            time.sleep = real_sleep
        self.answers += [f"끝낸 번호 {code} · 쉰 시간 {waited}", *said.getvalue().splitlines()]

    def parts(self) -> tuple[Callable[..., Any], ...]:
        """워커 파일이 쥔 한 바퀴 · 인자 · 워커 이름 · DB 여는 함수. 두 워커를 한꺼번에 돌릴 때 쓴다."""
        got = runpy.run_path(str(self.tree / SCRIPT), run_name="worker")
        return got["_run_cycle"], got["_parse_args"], got["_owner_hash"], got["make_engine_from_env"]

    def overtaken(self, again: Callable[[], None]) -> None:
        """파일을 지우는 동안 빌린 시간이 지나고, 그사이 다른 워커가 한 바퀴를 돈다. 먼저 워커는 제 줄을 잃어야 한다."""
        from tools.qa.fixtures.outbox_rows import SLOW
        from tools.qa.fixtures.outside_answers import meanwhile

        def call(path: str) -> None:
            if SLOW in path:
                meanwhile.clear()
                self.move(self.seconds + 120)
                again()

        meanwhile.append(call)
        self.once()

    def together(self, batch: int) -> None:
        """워커 둘이 같은 때에 줄을 고른다. 나눠 가진 줄이 겹치지 않는지는 바깥으로 나간 수로 본다."""
        from sqlalchemy import event

        cycle, parse, owner, open_db = self.parts()
        args, meet, met = parse(["--batch-size", str(batch)]), threading.Barrier(2), threading.local()
        totals: list[dict] = [{}, {}]
        seen: list[bool] = []

        def after(_c: Any, _cur: Any, sql: str, *_: Any) -> None:
            if "domain_side_effect_outbox" in sql and "SELECT" in sql and "LIMIT" in sql and not getattr(met, "done", False):
                met.done = True
                with contextlib.suppress(threading.BrokenBarrierError):
                    meet.wait(MEET_SECONDS)
                seen.append(not meet.broken)

        def work(number: int) -> None:
            engine = open_db()
            event.listen(engine, "after_cursor_execute", after)
            for _ in range(3):
                for name, count in cycle(engine, args, owner())["delivery"].items():
                    totals[number][name] = totals[number].get(name, 0) + count
            engine.dispose()

        with ThreadPoolExecutor(2) as pool:
            list(pool.map(work, (0, 1)))  # 워커가 넘어지면 여기서 함께 넘어진다
        everything = {name: sum(t.get(name, 0) for t in totals) for name in totals[0]}
        self.answers += [f"함께 골랐다 {seen}", f"둘 다 가져갔다 {all(t.get('claimed') for t in totals)}", f"둘을 더한 것 {everything}"]
        self.logs.sort()
        self.sql.sort()

    def write(self, name: str, act: Callable[[], None], *, loose: bool = False) -> None:
        """바퀴 하나를 돌리고 남은 것을 적는다. `loose` 면 실행마다 차례가 달라지는 로그와 SQL 은 적지 않는다."""
        from tools.qa.worker_records import ledger_rows, table_rows

        for lines in (self.logs, self.sql, self.answers):
            lines.clear()
        start = self.effects.stat().st_size
        act()
        with self.effects.open(encoding="utf-8") as fh:
            fh.seek(start)
            outside = [line.rstrip("\n") for line in fh]
        parts = {"답": self.answers, "바깥": sorted(outside) if loose else outside,
                 "표": [] if loose else table_rows(self.url), "로그": [] if loose else self.logs, "SQL": [] if loose else self.sql}
        with (self.out / "turns.jsonl").open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({"turn": name, "parts": parts, "ledger": ledger_rows(self.url)}, ensure_ascii=False) + "\n")


def _called_from(tree: Path) -> bool:
    """쉬자고 부른 코드가 이 폴더의 것인지. 라이브러리 안의 기다림은 건드리지 않는다."""
    return Path(sys._getframe(2).f_code.co_filename).resolve().is_relative_to(tree)


def _readable_push(effects: Any) -> None:
    """웹푸시 몸통은 부를 때마다 다르게 잠긴다. 실제로 잠가 보되 견줄 때는 잠그기 전의 글을 보낸다."""
    import pywebpush

    real = pywebpush.WebPusher.encode

    def encode(self: Any, data: Any, *args: Any, **kw: Any) -> Any:
        real(self, data, *args, **kw)
        return {"body": data if isinstance(data, bytes) else str(data).encode()}

    pywebpush.WebPusher.encode = encode


def _use_tree(tree: Path) -> None:
    """이제부터 부르는 `foms` · `models` · `tools` 가 모두 견줄 폴더의 것이게 한다. 견주기 도구는 이미 불러 둔 것을 쓴다."""
    ours = {name: module for name, module in sys.modules.items() if name == "tools.qa" or name.startswith("tools.qa.")}
    sys.path[:] = [str(tree), *(p for p in sys.path if p and Path(p).resolve() not in (HERE, HERE / "tools/qa"))]
    for name in [n for n in sys.modules if n == "tools" or n.startswith("tools.")]:
        del sys.modules[name]
    os.chdir(tree)
    importlib.import_module("tools")
    sys.modules.update(ours)


def _strangers(tree: Path) -> Iterator[str]:
    """견줄 폴더 밖에서 불려 온 우리 코드. 하나라도 있으면 엉뚱한 코드를 견준 것이다."""
    for name, module in list(sys.modules.items()):
        file = getattr(module, "__file__", None)
        if file and name.split(".")[0] in ("app", "foms", "models", "db") and not Path(file).resolve().is_relative_to(tree):
            yield f"{name} {file}"


def open_shop(tree: Path, out: Path, url: str, start: str) -> tuple[Shop, Any]:
    """막이 · 가짜 답 · 멈춘 시계를 켠 뒤에 폴더의 코드를 부르고 빈 DB 에 표를 만든다. 차례를 바꾸면 막기 전에 나갈 수 있다."""
    from tools.qa import compare_server, fixtures, worker_records
    from tools.qa.fixtures import outside_answers

    fixtures.install_egress_guard(str(out / "blocked.txt"))
    outside_answers.answer_outside(outside_answers.Outside())
    effects = compare_server.Effects(out / "effects.jsonl")
    compare_server.record_outbound(effects)
    worker_records.fix_random()
    clock = compare_server.Clock(start)
    _use_tree(tree)
    _readable_push(effects)
    from db import Base, db_session, engine
    import models  # noqa: F401

    worker_records.teach_sqlite(lambda: datetime.datetime.now(datetime.timezone.utc))
    clock.follow_in_db(engine)
    Base.metadata.create_all(engine)
    shop = Shop(tree, out, url, clock, effects.path)
    worker_records.record_logs(shop.logs)
    worker_records.record_sql(shop.sql)
    return shop, db_session


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--tree", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--scene", default="core_worker")
    args = ap.parse_args()
    sys.path.insert(0, str(HERE))
    from tools.qa.outbound_guard import is_local

    scene = importlib.import_module(f"tools.qa.profiles.{args.scene}")
    url, tree = os.environ["DATABASE_URL"], args.tree.resolve()
    host = url.split("@")[-1].split("/")[0].rsplit(":", 1)[0]
    if not url.startswith("sqlite") and not is_local(host):
        raise SystemExit("이 컴퓨터 밖의 DB 는 쓰지 않습니다.")
    shop, session = open_shop(tree, args.out.resolve(), url, scene.START)
    scene.play(shop, session)
    wrong = list(_strangers(tree))
    print("\n".join(wrong) or "끝")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
