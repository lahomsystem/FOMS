"""대기 장부 워커를 견주는 도구(tools/qa/same_worker.py)를 시험한다.

이 도구가 놓친 차이는 손님에게 같은 글이 두 번 가거나 안 가는 것으로 드러난다. 그래서 일부러 틀리게 만든 폴더를 견주게 해 보고,
견주는 동안 워커가 바깥으로 나가지 못하는지도 따로 본다.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from tools.qa import local_pg
from tools.qa.profiles import core_worker
from tools.qa.same_worker import child_env, compare_turns

ROOT = Path(__file__).resolve().parents[2]
#: 워커가 부르는 코드. 새 폴더를 만들 때 이것만 옮긴다.
CODE = ("foms", "tools", "scripts", "templates")
#: 막이만 켠 채, 가짜 답이 없는 저장소로 파일 지우기를 시작 명령이 부르는 파일에서부터 시킨다.
GOES_OUT = """
import datetime, os, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from tools.qa.worker_turns import open_shop
shop, session = open_shop(Path(sys.argv[1]).resolve(), Path(sys.argv[2]), os.environ["DATABASE_URL"], "2026-12-16T14:00:00+09:00")
from tools.qa.fixtures.outbox_rows import Ledger
book = Ledger(session, datetime.datetime(2026, 12, 16, 5))
book.put("지우기", "STORAGE_DELETE", {"object_key": "orders/1/a.jpg"})
session.commit()
session.remove()
shop.write("한 바퀴", shop.once)
"""


def _wrong_tree(target: Path) -> Path:
    """이 저장소를 옮겨 놓고 두 군데를 틀리게 한다: 다시 하기 간격을 한 번 늘리고, 좌표 처리기를 뺀다."""
    target.mkdir()
    for folder in CODE:
        shutil.copytree(ROOT / folder, target / folder, ignore=shutil.ignore_patterns("__pycache__", "node_modules"))
    (target / "docs/harness").mkdir(parents=True)
    for file in (*ROOT.glob("*.py"), *ROOT.glob("docs/harness/*.json")):  # 뒤의 것은 앱이 뜰 때 읽는 표다
        shutil.copy2(file, target / file.relative_to(ROOT))
    for word, instead in ((r"(?m)^DEFAULT_BACKOFF_BASE_SECONDS = 5$", "DEFAULT_BACKOFF_BASE_SECONDS = 6"),
                          (r'(?m)^( *)register_handler\("GEOCODE".*$', r"\1pass")):
        found = [p for p in (*target.glob("foms/**/*.py"), *target.glob("tools/ops/*.py"))
                 if p.parent.name != "channel_order" and re.search(word, p.read_text(encoding="utf-8"))]  # 거기는 같은 이름의 다른 워커다
        assert len(found) == 1, f"틀리게 할 자리를 찾지 못했습니다. 이 줄이 바뀌었으면 여기도 고칩니다: {word} {found}"
        found[0].write_text(re.sub(word, instead, found[0].read_text(encoding="utf-8")), encoding="utf-8")
    return target


@pytest.fixture(scope="module")
def said(tmp_path_factory: pytest.TempPathFactory) -> str:
    """지금 코드와 틀리게 만든 코드를 SQLite 와 PostgreSQL 에서 견준 글."""
    base = tmp_path_factory.mktemp("worker")
    try:
        local_pg.find_bin()
    except FileNotFoundError as exc:
        if os.environ.get("CI"):  # CI 에는 있어야 한다. 조용히 건너뛰면 아무도 시험하지 않는다
            raise
        pytest.skip(str(exc))
    done = subprocess.run([sys.executable, "-X", "utf8", "tools/qa/same_worker.py", "--old", str(ROOT), "--new", str(_wrong_tree(base / "wrong")),
                           "--pg", "--show", "3", "--out", str(base / "out")],
                          cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=900, check=False)
    assert done.returncode == 1 and "견준 것" in done.stdout, done.stdout + done.stderr
    return done.stdout


@pytest.mark.parametrize("kind", ["SQLite", "PostgreSQL"])
def test_every_kind_of_row_is_really_delivered(said: str, kind: str) -> None:
    """배달된 것이 없는데 "같음" 이라고 하면 견준 것이 아니다. PostgreSQL 에서는 워커 둘이 같은 줄을 가져가지 않았는지까지 여기 든다."""
    assert re.search(rf"{kind}: 견준 것 \d+ · 다름 \d+ · 모자람 0", said), said


def test_planted_mistakes_show_where_they_are_and_nowhere_else(said: str) -> None:
    """틀린 것이 닿는 바퀴는 다르다고 하고, 닿지 않는 바퀴는 같다고 해야 한다."""
    first, stale = "0초 뒤 한 바퀴", "살아 있음이 묵은 뒤 준비됨 판단"
    for turn, part in ((first, "바깥"), (first, "표"), (first, "로그"), (first, "SQL"), (stale, "답")):
        assert said.count(f"다름 [{turn}] {part} ") == 2, f"{turn} {part}\n{said}"
    assert "[빈 장부에서 준비됨 판단]" not in said and "[심은 직후 준비됨 판단]" not in said


def test_worker_cannot_reach_outside(tmp_path: Path) -> None:
    """가짜 답을 주지 않는 곳을 부르면 막이에 걸리고, 줄은 보내지 못한 채 남아야 한다."""
    env = {**child_env(core_worker, f"sqlite:///{(tmp_path / 'w.db').as_posix()}", tmp_path), "R2_ENDPOINT": "https://nowhere.invalid"}
    done = subprocess.run([sys.executable, "-W", "ignore", "-c", GOES_OUT, str(ROOT), str(tmp_path)],
                          env=env, capture_output=True, text=True, encoding="utf-8", timeout=300, check=False)
    assert done.returncode == 0, done.stdout + done.stderr
    [row] = json.loads((tmp_path / "turns.jsonl").read_text(encoding="utf-8"))["ledger"].values()
    assert (row["status"], row["attempts"]) == ("PENDING", 1)
    assert "nowhere.invalid" in (tmp_path / "blocked.txt").read_text(encoding="utf-8")


def test_a_scene_that_delivers_nothing_is_short() -> None:
    """아무것도 배달하지 않은 두 폴더는 서로 똑같다. 그래도 끝난 것으로 치면 안 된다."""
    turns = {name: {"parts": {part: [] for part in ("답", "바깥", "표", "로그", "SQL")}, "ledger": {}} for name in core_worker.TALKS["답"]}
    assert compare_turns(turns, turns, 1) == (20, 0)
    short = "\n".join(core_worker.missing(turns, postgres=False))
    assert "배달된 것이 없는 종류 ALIMTALK_SEND" in short and "한 번도 부르지 않은 바깥 api.solapi.com" in short


def test_a_turn_only_one_side_has_is_a_difference() -> None:
    assert compare_turns({}, {"한 바퀴": {"parts": {"로그": ["끝"]}}}, 1) == (1, 1)
