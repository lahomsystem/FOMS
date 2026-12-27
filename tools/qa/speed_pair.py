"""옛 코드와 새 코드의 빠르기를 번갈아 재서 새 코드가 느려졌는지 본다. 똑같이 심은 준비물 DB 를 한 벌씩 쓴다.

    python -X utf8 tools/qa/speed_pair.py --old <옛 폴더> --new <새 폴더> --data board \\
        --urls tools/qa/urls/board_speed.txt [--phone] [--db pg] [--new-env FOMS_NEW_AREAS=board]

주소마다 30번씩 부르고 처음 5번은 버린다. 캐시가 빈 때와 찬 때를 따로 잰다. 새 코드가 아래 가운데 하나면 "다름"이고 종료 1 이다.

- 가운데 값이 10% 넘게, 또는 p95(스무 번에 한 번꼴로 나오는 느린 값)가 15% 넘게 느리다.
- SQL 을 더 많이 부른다. 답 번호가 다르거나 바란 번호가 아니다.

컴퓨터가 바쁘면 같은 코드도 어쩌다 문턱을 넘는다. 그래서 느리게 나온 주소는 두 배로 더 불러 앞의 것과 합쳐 다시 본다(`--most` 까지).
정말 느린 코드는 몇 번을 불러도 느리다. 믿을 만한지 보려면 `--old` 와 `--new` 에 같은 폴더를 준다. 모두 "같음"이어야 한다.
"""
from __future__ import annotations

import argparse
import gc
import os
import statistics
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from tools.qa.before_after import PC_UA, PHONE_UA, Client, Visit, add_common_arguments, header, read_list, running_pair  # noqa: E402
from tools.qa.compare_server import SQL_HEADER  # noqa: E402
from tools.qa.fixtures import FixtureServer  # noqa: E402

MEDIAN_LIMIT, P95_LIMIT = 1.10, 1.15
CALLS, WARM_UP, MOST = 30, 5, 480
#: 이 머리글을 받으면 준비물 서버가 캐시를 비우고, 비웠다는 표시로 같은 머리글을 돌려준다.
EMPTY_CACHE = "X-QA-Empty-Cache"
CACHES = {"empty": "빈 캐시", "full": "찬 캐시"}


@dataclass
class Side:
    """한쪽 코드가 한 주소에 답한 기록."""

    ms: list[float] = field(default_factory=list)
    sql: list[int] = field(default_factory=list)
    statuses: set[int] = field(default_factory=set)

    @property
    def median(self) -> float:
        return statistics.median(self.ms)

    @property
    def p95(self) -> float:
        return statistics.quantiles(self.ms, n=20, method="inclusive")[-1]


def slow_points(old: Side, new: Side) -> list[str]:
    """새 코드가 문턱을 넘게 느린 까닭. 더 재면 달라질 수 있다."""
    pairs = (("가운데 값", old.median, new.median, MEDIAN_LIMIT), ("p95", old.p95, new.p95, P95_LIMIT))
    return [f"{name} {after / before - 1:+.0%}" for name, before, after, limit in pairs if after > before * limit]


def wrong_points(visit: Visit, old: Side, new: Side) -> list[str]:
    """더 재도 달라지지 않는 다름: 답 번호와 SQL 횟수."""
    found = []
    if old.statuses != new.statuses or not all(visit.expects(status) for status in new.statuses):
        found.append(f"번호 {sorted(old.statuses)} -> {sorted(new.statuses)}")
    if sum(new.sql) > sum(old.sql):
        found.append(f"SQL {statistics.mean(old.sql):g}번 -> {statistics.mean(new.sql):g}번")
    return found


def call(client: Client, visit: Visit, side: Side | None) -> None:
    """한 번 불러 걸린 시간 · SQL 횟수 · 번호를 `side` 에 적는다. None 이면 적지 않는다(버리는 번)."""
    started = time.perf_counter()
    status, heads, _ = client.send(visit)
    took = (time.perf_counter() - started) * 1000
    if client.opener.addheaders and not header(heads, EMPTY_CACHE):
        raise RuntimeError("이 준비물 서버는 캐시를 비우지 못합니다. 비우는 법은 tools/qa/fixtures/board.py 의 _use_memory_cache 에 있습니다")
    if side is not None:
        side.ms.append(took)
        side.sql.append(int(header(heads, SQL_HEADER)))
        side.statuses.add(status)


def measure(visit: Visit, clients: list[Client], calls: int, most: int) -> tuple[Side, Side]:
    """두 서버를 번갈아 부른다. 먼저 부르는 쪽도 번마다 바꾼다. 느리게 나오면 `most` 번까지 더 부른다."""
    old, new = Side(), Side()
    pairs = [(clients[0], old), (clients[1], new)]
    for _ in range(WARM_UP):
        for client, _side in pairs:
            call(client, visit, None)
    goal = calls - WARM_UP
    while True:
        while len(old.ms) < goal:
            for client, side in pairs if len(old.ms) % 2 else pairs[::-1]:
                call(client, visit, side)
        if goal >= most or not slow_points(old, new):
            return old, new
        goal = min(goal * 2, most)


def sign_in(servers: list[FixtureServer], who: str, agent: str) -> list[Client]:
    """두 서버에 같은 사람으로 들어간다."""
    clients = [Client(server.base_url, agent) for server in servers]
    for client, server in zip(clients, servers):
        if not client.login(*server.login_for(who)):
            raise RuntimeError(f"로그인 실패 {who} {server.tree}")
    return clients


def measure_all(visits: list[Visit], servers: list[FixtureServer], args: argparse.Namespace) -> int:
    """캐시마다 주소마다 재서 한 줄씩 찍고 종료 코드를 돌려준다."""
    agent = PHONE_UA if args.phone else PC_UA
    people = {who: sign_in(servers, who, agent) for who in dict.fromkeys(v.who or args.who for v in visits)}
    bad = 0
    for cache in args.cache or CACHES:
        for visit in visits:
            clients = people[visit.who or args.who]
            for client in clients:
                client.opener.addheaders = [(EMPTY_CACHE, "1")] if cache == "empty" else []
            old, new = measure(visit, clients, args.calls, args.most)
            found = wrong_points(visit, old, new) + slow_points(old, new)
            bad += bool(found)
            print(f"{'다름' if found else '같음'} {CACHES[cache]} · 가운데 {old.median:.1f} -> {new.median:.1f}ms · p95 {old.p95:.1f} -> {new.p95:.1f}ms"
                  f" · SQL {statistics.mean(new.sql):g} · {len(new.ms)}번  {visit.text[:100]}" + "".join(f"\n       {x}" for x in found), flush=True)
    print(f"\n잰 것 {len(visits) * len(args.cache or CACHES)} · 다름 {bad}")
    return 1 if bad or not visits else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    add_common_arguments(ap)
    ap.add_argument("--phone", action="store_true")
    ap.add_argument("--urls")
    ap.add_argument("--calls", type=int, default=CALLS, help=f"주소마다 부르는 횟수. 처음 {WARM_UP}번은 버린다")
    ap.add_argument("--most", type=int, default=MOST, help="느리게 나왔을 때 늘려 갈 끝 횟수")
    ap.add_argument("--cache", action="append", choices=tuple(CACHES), help="하나만 잴 때. 안 적으면 둘 다")
    ap.add_argument("paths", nargs="*")
    args = ap.parse_args(argv)
    os.environ["QA_BOARD_CACHE"] = "1"  # 준비물 서버 둘이 물려받아 캐시를 켠다
    try:
        if args.calls < WARM_UP + 2:
            raise ValueError(f"--calls 는 {WARM_UP + 2} 이상이어야 합니다")
        visits = [Visit.parse(x) for x in args.paths + (read_list(args.urls) if args.urls else [])]
        if saving := [v.text for v in visits if v.method != "GET"]:
            raise ValueError(f"저장하는 요청은 재지 않습니다. 부를 때마다 자료가 바뀝니다: {saving[0]}")
        with running_pair(args) as servers:
            gc.disable()  # 재는 쪽이 쉬는 시간이 섞이지 않게 한다
            return measure_all(visits, servers, args)
    except (RuntimeError, ValueError, LookupError) as err:
        print(err)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
