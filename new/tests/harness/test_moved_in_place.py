# smoke-select: repo-guard
"""새 코드로 시험을 돌리는 장치는, 시험이 옛 이름에 끼운 가짜를 새 코드가 정말 쓰게 한다."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from tests.support import moved_in_place
from tests.support.moving_code import NEW, OLD, QUERIES, build
from tools.qa import leave_names, move_code

REPO = Path(__file__).resolve().parents[2]
SAMPLE_FILE = "tests/test_sample.py"
FILES = {
    "pytest.ini": "[pytest]\n",
    "foms/__init__.py": "",
    "foms/areas/__init__.py": "",
    "foms/areas/sample/__init__.py": "",
    "foms/helpers.py": "def won(n):\n    return f'{n}원'\n",
    "foms/outbox.py": "def push(n):\n    return f'보냄 {n}'\n",
    "outside.py": "def go():\n    return '진짜'\n",
    OLD: '''from foms.helpers import won

LIMIT = 30
_seen = 0


def rate():
    return 2


def price(n):
    return won(n * rate())


def total(ns):
    return sum(ns) * rate()


def enough(n):
    return n >= LIMIT


def send(n):
    from foms.outbox import push
    return push(n)


def see():
    global _seen
    _seen += 1


def far():
    from outside import go
    return go()
''',
}
#: rate 는 두 새 파일이 함께 쓴다. 가짜를 한쪽에만 끼우면 드러난다.
MOVES = {
    NEW: {"about": "값.", "from": [f"{OLD}:{name}" for name in ("rate", "price", "send", "_seen", "see")]},
    QUERIES: {"about": "합.", "from": [f"{OLD}:{name}" for name in ("LIMIT", "total", "enough", "far")]},
}
#: 옛 코드에서 모두 통과하는 시험
SAMPLE = '''import sys
import types
from unittest import mock

import pytest

from foms import old


def test_monkeypatch(monkeypatch):
    monkeypatch.setattr(old, "rate", lambda: 3)
    monkeypatch.setattr("foms.old.rate", lambda: 5)
    assert (old.price(1), old.total([1, 1])) == ("5원", 10)
    monkeypatch.undo()
    assert (old.price(1), old.total([1, 1]), old.rate()) == ("2원", 4, 2)


def test_mock_patch():
    with mock.patch("foms.old.won", return_value="가짜"):
        assert old.price(1) == "가짜"
    assert old.price(1) == "2원"


def test_plain_assignment():
    before, old.LIMIT = old.LIMIT, 5
    assert old.enough(5)
    old.LIMIT = before
    assert not old.enough(5)


def test_name_the_function_brings_in_itself(monkeypatch):
    monkeypatch.setattr("foms.outbox.push", lambda n: "가짜")
    assert old.send(1) == "가짜"


def test_changing_value_is_read_as_it_is_now(monkeypatch):
    before = old._seen
    old.see()
    assert old._seen == before + 1
    monkeypatch.setattr(old, "_seen", 100)
    old.see()
    assert old._seen == 101
'''
OUTSIDE = '''

def test_outside_package(monkeypatch):
    fake = types.ModuleType("outside")
    fake.go = lambda: "가짜"
    monkeypatch.setitem(sys.modules, "outside", fake)
    old.far()
'''


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """새 파일까지 만들어 둔 저장소. 옛 파일은 아직 그대로다."""
    table = build(tmp_path, {**FILES, SAMPLE_FILE: SAMPLE}, {"moves": MOVES, "lift_imports": True})
    assert move_code.main([str(table), "--write"], tmp_path) == 0
    return tmp_path


def on_new_code(root: Path, *flags: str, old_code: str = "", tables: str = "table.json") -> str:
    """장치를 켜고 시험을 돌린 결과."""
    env = {**os.environ, "PYTHONPATH": str(REPO), "PYTHONUTF8": "1", moved_in_place.TABLES: tables, moved_in_place.OLD_CODE: old_code}
    done = subprocess.run([sys.executable, "-m", "pytest", "-p", "tests.support.moved_in_place", "-p", "no:cacheprovider", "-q", *flags],
                          cwd=root, env=env, capture_output=True, text=True, encoding="utf-8", check=False)
    return done.stdout + done.stderr


def rewrite(path: Path, before: str, after: str) -> None:
    text = path.read_text(encoding="utf-8")
    assert before in text
    path.write_text(text.replace(before, after), encoding="utf-8")


def test_fakes_reach_the_new_code_and_come_off(repo: Path) -> None:
    assert "5 passed" in on_new_code(repo)


def test_it_is_the_new_code_that_runs(repo: Path) -> None:
    rewrite(repo / NEW, "n * rate()", "n + rate()")
    assert f"FAILED {SAMPLE_FILE}::test_monkeypatch" in on_new_code(repo)


def test_works_across_worker_processes(repo: Path) -> None:
    assert "5 passed" in on_new_code(repo, "-n", "2")


def test_works_after_the_old_file_is_thinned(repo: Path) -> None:
    git = ["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "core.autocrlf=false"]
    for command in (["init", "-q"], ["add", "-A"], ["commit", "-q", "-m", "old"]):
        subprocess.run([*git, *command], cwd=repo, check=True, capture_output=True)
    assert leave_names.main([str(repo / "table.json"), "--write"], repo) == 0
    assert "5 passed" in on_new_code(repo, old_code="HEAD")


def test_fake_nobody_looks_for_fails_until_the_reason_is_written(repo: Path) -> None:
    rewrite(repo / NEW, "return won(n * rate())", "return f'{n * rate()}원'")
    rewrite(repo / SAMPLE_FILE, 'return_value="가짜"):\n        assert old.price(1) == "가짜"', 'return_value="가짜"):\n        assert old.price(1)')
    said = on_new_code(repo)
    assert "1 failed, 4 passed" in said and f"{OLD}:won" in said
    (repo / "exceptions.tsv").write_text(f"가짜가 상관없음\t{OLD}:won\t꼴만 바꾸는 함수\n", encoding="utf-8")
    assert "5 passed" in on_new_code(repo)


def test_fake_package_that_never_arrives_fails(repo: Path) -> None:
    (repo / SAMPLE_FILE).write_text(SAMPLE + OUTSIDE, encoding="utf-8")
    said = on_new_code(repo)
    assert "1 failed, 5 passed" in said and f"{OLD}:far — outside 의 go" in said
    rewrite(repo / QUERIES, "from outside import go\n", "")
    rewrite(repo / QUERIES, "def far():\n", "def far():\n    from outside import go\n")
    assert "6 passed" in on_new_code(repo)


def test_says_so_when_there_is_nothing_to_read(repo: Path) -> None:
    said = on_new_code(repo, tables="")
    assert moved_in_place.TABLES in said and "passed" not in said
