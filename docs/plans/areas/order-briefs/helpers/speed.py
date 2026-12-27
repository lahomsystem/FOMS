"""덩이마다 읽는 주소를 옛 코드와 새 코드로 번갈아 불러 걸린 시간과 DB 조회 횟수를 견준다.

    python -u -X utf8 -W ignore docs/plans/areas/order-briefs/helpers/speed.py <덩이,덩이…> [번갈아 부를 횟수]
"""
from __future__ import annotations

import gc
import os
import statistics
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

HERE = Path.cwd()
sys.path.insert(0, str(HERE))
MOST = 8  # 덩이마다 잴 주소 수


def addresses(area: str) -> list[str]:
    """그 덩이의 읽기 주소를 고르게 뽑는다. 다른 사람으로 부르는 줄과 거절되는 줄은 뺀다."""
    path = HERE / "tools/qa/urls" / f"order_{area}_read.txt"
    lines = [line.strip() for line in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []
    good = [line for line in lines if line.startswith("/") and "=>" not in line and " " not in line and "header." not in line]
    step = max(1, len(good) // MOST)
    return good[::step][:MOST]


def measure(app: Any, areas: list[str], turns: int) -> None:
    from sqlalchemy import event

    from db import engine
    from tools.qa.fixtures import LOGIN_PASSWORD, LOGIN_USER

    app.config["WRITE_GUARD_ENABLED"] = False
    count = [0]
    event.listen(engine, "before_cursor_execute", lambda *a: count.__setitem__(0, count[0] + 1))
    client = app.test_client()
    client.post("/login", data={"username": LOGIN_USER, "password": LOGIN_PASSWORD})
    bad = 0
    for area in areas:
        for url in addresses(area):
            took: dict[str, list[float]] = {"옛": [], "새": []}
            asked: dict[str, list[int]] = {"옛": [], "새": []}
            code: dict[str, int] = {}
            for turn in range(turns + 2):
                for side in ("옛", "새") if turn % 2 else ("새", "옛"):
                    os.environ["FOMS_NEW_AREAS"] = f"order_{area}" if side == "새" else ""
                    count[0] = 0
                    gc.collect()
                    begun = time.perf_counter()
                    answer = client.get(url)
                    answer.get_data()
                    spent = (time.perf_counter() - begun) * 1000
                    code[side] = answer.status_code
                    if turn >= 2:  # 앞의 두 번은 몸 풀기
                        took[side].append(spent)
                        asked[side].append(count[0])
            mid = {side: statistics.median(took[side]) for side in took}
            late = {side: statistics.quantiles(took[side], n=20)[18] for side in took}
            most = {side: statistics.median(asked[side]) for side in asked}
            wrong = most["새"] > most["옛"] or (mid["새"] > mid["옛"] * 1.1 and mid["새"] - mid["옛"] > 1) or code["옛"] != code["새"]
            bad += wrong
            print(f"| {area} | `{url[:60]}` | {mid['옛']:.1f} → {mid['새']:.1f} | {late['옛']:.1f} → {late['새']:.1f} | "
                  f"{most['옛']:.0f} → {most['새']:.0f} | {'살필 것' if wrong else '같음'} |", flush=True)
    print(f"살필 것 {bad}")


def main() -> None:
    areas = sys.argv[1].split(",")
    turns = int(sys.argv[2]) if len(sys.argv) > 2 else 30
    import werkzeug.serving

    from tools.qa.area_profiles import DAY
    from tools.qa.compare_server import CLOCK_ENV
    from tools.qa.fixtures import serve
    from tools.qa.fixtures.orders import ENV, LOGINS, seed
    from tools.qa.local_pg import TempPostgres

    class Bench:
        server_port = 0

        def __init__(self, app: Any) -> None:
            self.app = app

        def serve_forever(self) -> None:
            measure(self.app, areas, turns)

    werkzeug.serving.make_server = lambda _host, _port, app, **_: Bench(app)  # 서버를 띄우는 대신 그 자리에서 잰다
    os.environ.update(ENV, FOMS_NEW_AREAS_PARTIAL="1")
    os.environ[CLOCK_ENV] = DAY  # 준비물의 날짜에 시계를 멈춘다
    with tempfile.TemporaryDirectory() as folder, TempPostgres() as postgres:
        serve(seed, ["--tree", str(HERE), "--db", f"{folder}/a.db", "--egress-log", f"{folder}/out.log", "--database-url", postgres.url("speed")], LOGINS)


if __name__ == "__main__":
    main()
