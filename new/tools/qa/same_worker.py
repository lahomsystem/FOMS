"""옛 폴더와 새 폴더의 대기 장부 워커를 같은 자료 · 같은 시각 · 같은 차례로 돌려, 남긴 것이 모두 같은지 견준다.

    python -m tools.qa.same_worker --old <폴더> --new <폴더>          # SQLite
    python -m tools.qa.same_worker --old <폴더> --new <폴더> --pg     # 그때그때 띄우는 PostgreSQL 에서도

견주는 것은 바퀴마다 답 · 바깥으로 나가려던 것 · 모든 표의 줄 · 로그 · SQL 이다. 바깥으로는 하나도 나가지 않는다.
"""
from __future__ import annotations

import argparse
import contextlib
import importlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.qa.before_after import changed_lines  # noqa: E402
from tools.qa.fixtures.outbox_rows import push_keys  # noqa: E402

#: 이 컴퓨터의 환경변수 가운데 넘기는 것. 나머지는 넘기지 않는다 — 진짜 열쇠나 DB 주소가 따라 들어가면 안 된다.
KEEP = ("PATH", "SYSTEMROOT", "SYSTEMDRIVE", "WINDIR", "TEMP", "TMP", "HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "PROGRAMDATA",
        "COMSPEC", "PATHEXT", "LANG", "LD_LIBRARY_PATH", "NUMBER_OF_PROCESSORS")
LIMIT_SECONDS = 420


def child_env(scene: Any, url: str, out: Path) -> dict[str, str]:
    """워커에게 줄 환경변수. 장면이 정한 것과 여기서 고른 것뿐이다."""
    kept = {name: value for name, value in os.environ.items() if name.upper() in KEEP}
    (out / "alive").mkdir()
    return {**kept, **scene.ENV, "DATABASE_URL": url, "SECRET_KEY": "qa", "PYTHONUTF8": "1", "PYTHONHASHSEED": "0", "PYTHONDONTWRITEBYTECODE": "1",
            "VAPID_PRIVATE_KEY": push_keys(12345)[0], "VAPID_PUBLIC_KEY": push_keys(12345)[1], "FOMS_WORKER_ALIVE_DIR": str(out / "alive")}


def run_tree(tree: Path, out: Path, url: str, scene_name: str) -> dict[str, dict]:
    """한 폴더의 워커를 돌리고 바퀴마다 남긴 것을 돌려준다."""
    out.mkdir(parents=True)
    scene = importlib.import_module(f"tools.qa.profiles.{scene_name}")
    command = [sys.executable, "-W", "ignore", str(ROOT / "tools/qa/worker_turns.py"), "--tree", str(tree), "--out", str(out), "--scene", scene_name]
    with (out / "said.txt").open("w", encoding="utf-8") as said:
        code = subprocess.run(command, env=child_env(scene, url or f"sqlite:///{(out / 'worker.db').as_posix()}", out), stdout=said,
                              stderr=subprocess.STDOUT, timeout=LIMIT_SECONDS, check=False).returncode
    if code:
        raise SystemExit(f"{tree} 의 워커가 끝까지 돌지 못했습니다(번호 {code}):\n{(out / 'said.txt').read_text(encoding='utf-8')[-3000:]}")
    lines = (out / "turns.jsonl").read_text(encoding="utf-8").splitlines()
    turns = {turn["turn"]: turn for turn in map(json.loads, lines)}
    turns[list(turns)[-1]]["parts"]["막은 것"] = _lines(out / "blocked.txt")
    turns[list(turns)[-1]]["parts"]["살아 있음 파일"] = sorted(f"{p.name} {p.read_text(encoding='utf-8')}" for p in (out / "alive").iterdir())
    return turns


def _lines(path: Path) -> list[str]:
    return path.read_text(encoding="utf-8").splitlines() if path.exists() else []


def compare_turns(old: dict[str, dict], new: dict[str, dict], show: int) -> tuple[int, int]:
    """[견준 수, 다른 수]. 다른 것은 어느 바퀴의 무엇인지와 달라진 줄을 찍는다."""
    seen = wrong = 0
    for name in [*old, *(n for n in new if n not in old)]:
        left, right = (side.get(name, {"parts": {}})["parts"] for side in (old, new))
        for part in [*left, *(p for p in right if p not in left)]:
            seen += 1
            if left.get(part) != right.get(part):
                wrong += 1
                lines = changed_lines(left.get(part) or [], right.get(part) or [])
                print(f"다름 [{name}] {part} · 줄 수 {len(left.get(part) or [])} -> {len(right.get(part) or [])}", *lines[:show], sep="\n    ")
    return seen, wrong


def tally(turns: dict[str, dict]) -> str:
    """무엇을 얼마나 견줬는지 한 줄."""
    last = turns[list(turns)[-1]]["ledger"].values()
    count = {part: sum(len(turn["parts"][part]) for turn in turns.values()) for part in ("바깥", "로그", "SQL", "표")}
    done, dead = (sum(row["status"] == status for row in last) for status in ("DONE", "DEAD"))
    return f"바퀴 {len(turns)} · 배달됨 {done} · 죽음 {dead} · " + " · ".join(f"{part} {n}줄" for part, n in count.items())


def compare(old: Path, new: Path, out: Path, urls: tuple[str, str], args: argparse.Namespace) -> int:
    """한 종류의 DB 에서 두 폴더를 견준다. 다른 수와 모자란 수를 더해 돌려준다."""
    scene = importlib.import_module(f"tools.qa.profiles.{args.scene}")
    kind = "PostgreSQL" if urls[0] else "SQLite"
    first, second = (run_tree(tree, out / f"{kind}-{side}", url, args.scene)
                     for tree, side, url in ((old, "old", urls[0]), (new, "new", urls[1])))
    seen, wrong = compare_turns(first, second, args.show)
    short = scene.missing(first, bool(urls[0]))
    print(*(f"모자람 {line}" for line in short), f"{kind}: {tally(first)}", f"{kind}: 견준 것 {seen} · 다름 {wrong} · 모자람 {len(short)}", sep="\n")
    return wrong + len(short)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--old", type=Path, required=True)
    ap.add_argument("--new", type=Path, required=True)
    ap.add_argument("--scene", default="core_worker", help="tools/qa/profiles 의 파일 이름")
    ap.add_argument("--pg", action="store_true", help="PostgreSQL 을 잠깐 띄워 거기서도 견준다")
    ap.add_argument("--out", type=Path, help="남긴 것을 둘 빈 폴더. 없으면 견준 뒤 지운다")
    ap.add_argument("--show", type=int, default=20, help="다른 곳마다 보일 줄 수")
    args = ap.parse_args(argv)
    with contextlib.ExitStack() as stack:
        out = args.out or Path(stack.enter_context(tempfile.TemporaryDirectory(ignore_cleanup_errors=True)))
        wrong = compare(args.old, args.new, out, ("", ""), args)
        if args.pg:
            from tools.qa.local_pg import TempPostgres

            server = stack.enter_context(TempPostgres())
            wrong += compare(args.old, args.new, out, (server.url("worker_old"), server.url("worker_new")), args)
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
