# smoke-select: repo-guard
"""옛 파일에 이름만 남기는 도구는, 옛 이름을 부르던 곳이 모두 그대로 될 때만 고친다."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from tests.support.moving_code import FILES, NEW, OLD, QUERIES, build
from tools.qa import leave_names, move_code

SPLIT = {NEW: {"about": "표본의 셈.", "from": [f"{OLD}:{name}" for name in ("LIMIT", "many", "label")]},
         QUERIES: {"about": "표본의 저장.", "from": [f"{OLD}:saved"]}}
COUNTER = "_seen = 0\n\n\ndef see():\n    global _seen\n    _seen += 1\n\n\ndef seen():\n    return _seen\n"
#: 켜면 도는 토막이 있는 파일
STARTED = 'import sys\n\n\ndef greet(name):\n    return f"안녕하세요, {name}님"\n\n\nif __name__ == "__main__":\n    print(greet(sys.argv[1]))\n'
#: 새 모듈을 읽는 스레드와 뒤따라온 스레드가 서로를 기다리는 곳
GATE = "from threading import Event, Semaphore\n\nreading = Event()\ncoming = Semaphore(0)\n"
#: 새 모듈 끝에 붙여, 뒤따라온 스레드가 모두 옛 이름을 가져오러 올 때까지 읽는 일을 끝내지 않게 한다.
HELD = "\nimport time\n\nimport gate\n\ngate.reading.set()\nfor _ in range(7):\n    gate.coming.acquire()\ntime.sleep(0.2)\n"
#: 스레드 하나가 새 모듈을 읽는 도중에 일곱이 옛 이름을 가져온다. 제대로 받은 수를 찍는다.
ALL_AT_ONCE = """from concurrent.futures import ThreadPoolExecutor

import gate


def first():
    from foms.old import many
    return many(3)


def later():
    gate.reading.wait()
    gate.coming.release()
    return first()


with ThreadPoolExecutor(8) as pool:
    asked = [pool.submit(first), *(pool.submit(later) for _ in range(7))]
    print(sum(one.result() for one in asked))
"""


def moved(root: Path, files: dict[str, str] | None = None, moves: dict[str, object] | None = None, ending: str = "\n") -> Path:
    """새 파일까지 만들어 둔 저장소. 옛 파일은 아직 그대로다."""
    table = build(root, {**FILES, **(files or {})}, {"moves": moves} if moves else None, ending)
    assert move_code.main([str(table), "--write"], root) == 0
    return table


def leave(root: Path, table: Path, *flags: str) -> int:
    return leave_names.main([str(table), *flags], root)


def run(root: Path, *args: str) -> str:
    """옛 이름을 진짜 파이썬으로 불러 본다."""
    done = subprocess.run([sys.executable, "-X", "utf8", *args], cwd=root, capture_output=True, text=True, encoding="utf-8", check=False)
    assert done.returncode == 0, done.stderr
    return done.stdout.strip()


def refused(root: Path, table: Path, capsys: pytest.CaptureFixture[str]) -> str:
    """고치지 않고 말한 까닭."""
    before = (root / OLD).read_bytes()
    capsys.readouterr()
    assert leave(root, table, "--write") == 1
    assert (root / OLD).read_bytes() == before
    return capsys.readouterr().out


def test_only_shows_until_told_to_write(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    table = moved(tmp_path)
    before = (tmp_path / OLD).read_bytes()
    assert leave(tmp_path, table) == 0
    assert "통째로 가리킴" in capsys.readouterr().out
    assert (tmp_path / OLD).read_bytes() == before


def test_one_new_file_answers_to_the_old_name(tmp_path: Path) -> None:
    assert leave(tmp_path, moved(tmp_path), "--write") == 0
    assert run(tmp_path, "-c", "import foms.old, foms.areas.sample.service as new; foms.old.LIMIT = 5; print(foms.old is new, new.many(4), new.many(5))") == "True True False"


def test_threads_that_come_while_the_new_file_is_read_get_its_names(tmp_path: Path) -> None:
    """그사이에 온 스레드는 새 모듈로 바뀌기 전의 옛 파일을 받는다."""
    assert leave(tmp_path, moved(tmp_path), "--write") == 0
    new = tmp_path / NEW
    new.write_text(new.read_text(encoding="utf-8") + HELD, encoding="utf-8")
    (tmp_path / "gate.py").write_text(GATE, encoding="utf-8")
    (tmp_path / "ask.py").write_text(ALL_AT_ONCE, encoding="utf-8")
    assert run(tmp_path, "ask.py") == "8"


def test_split_file_hands_every_name_on(tmp_path: Path) -> None:
    assert leave(tmp_path, moved(tmp_path, moves=SPLIT), "--write") == 0
    call = "from foms.old import LIMIT, many, label, saved; print(LIMIT, many(3), label(1000), saved.__module__)"
    assert run(tmp_path, "-c", call) == "30 True 1,000원 받음 foms.areas.sample.queries"


def test_renamed_and_private_names_keep_their_old_names(tmp_path: Path) -> None:
    moves = {NEW: {"about": "셈.", "from": [f"{OLD}:_hidden", f"{OLD}:old_name as new_name"]}}
    table = moved(tmp_path, {OLD: "def _hidden():\n    return 1\n\n\ndef old_name():\n    return 2\n"}, moves)
    assert leave(tmp_path, table, "--write") == 0
    assert run(tmp_path, "-c", "from foms.old import _hidden, old_name; print(_hidden(), old_name(), old_name.__name__)") == "1 2 new_name"


def test_borrowed_name_others_take_from_here_stays(tmp_path: Path) -> None:
    table = moved(tmp_path, {"foms/user.py": "from foms.old import won\n\nprint(won(1000))\n"}, SPLIT)
    assert leave(tmp_path, table, "--write") == 0
    assert run(tmp_path, "-m", "foms.user") == "1,000원"


@pytest.mark.parametrize("name", ["sys.argv[1]", '"하우드"'])
def test_file_started_by_name_still_starts(tmp_path: Path, name: str) -> None:
    """켜는 토막이 새 파일에 있는 이름만 쓰더라도, 통째로 가리키면 켰을 때 아무 일도 하지 않는다."""
    moves = {NEW: {"about": "인사.", "from": [f"{OLD}:greet"]}}
    assert leave(tmp_path, moved(tmp_path, {OLD: STARTED.replace("sys.argv[1]", name)}, moves), "--write") == 0
    assert "def greet" not in (tmp_path / OLD).read_text(encoding="utf-8")
    assert run(tmp_path, "-m", "foms.old", "하우드") == "안녕하세요, 하우드님"


@pytest.mark.parametrize("moves", [None, SPLIT])
def test_queue_finds_the_function_by_its_old_path(tmp_path: Path, moves: dict[str, object] | None) -> None:
    """대기열에는 함수 길이 글자로 들어 있다. 옮기기 전에 넣은 일도 돌아야 한다."""
    assert leave(tmp_path, moved(tmp_path, moves=moves), "--write") == 0
    assert run(tmp_path, "-c", "from rq.utils import import_attribute; print(import_attribute('foms.old.label')(1000))") == "1,000원 받음"


def test_line_endings_follow_the_old_file(tmp_path: Path) -> None:
    assert leave(tmp_path, moved(tmp_path, ending="\r\n"), "--write") == 0
    raw = (tmp_path / OLD).read_bytes()
    assert raw.count(b"\r\n") == raw.count(b"\n") > 3


def test_refuses_a_function_that_differs(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    table = moved(tmp_path)
    new = tmp_path / NEW
    new.write_text(new.read_text(encoding="utf-8").replace("count >= least", "count > least"), encoding="utf-8")
    assert f"증명하지 못함(다름): {OLD}:many" in refused(tmp_path, table, capsys)
    exceptions = tmp_path / "exceptions.tsv"
    exceptions.write_text(f"손으로 나눔\t{OLD}:many\t\n", encoding="utf-8")
    assert "까닭" in refused(tmp_path, table, capsys)
    exceptions.write_text(f"손으로 나눔\t{OLD}:many\t갈래를 나눔\n", encoding="utf-8")
    assert leave(tmp_path, table) == 0


def test_refuses_names_left_only_in_the_old_file(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    table = moved(tmp_path, moves={NEW: {"about": "셈.", "from": [f"{OLD}:LIMIT", f"{OLD}:many"]}})
    said = refused(tmp_path, table, capsys)
    assert f"옛 파일에만 남은 이름: {OLD}:label" in said and f"{OLD}:saved" in said and f"{OLD}:many" not in said


def test_refuses_a_line_that_runs_on_reading(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    table = moved(tmp_path, {OLD: FILES[OLD] + "\n\nprint(LIMIT)\n"})
    assert "옛 파일을 읽을 때 도는 줄이 남음" in refused(tmp_path, table, capsys)


@pytest.mark.parametrize(("line", "said"), [
    ("from foms.old import label as _label", "새 파일이 옛 파일에서 가져옴"),
    ("import foms.user", "새 파일을 읽는 길에 옛 파일이 있음"),
])
def test_refuses_a_new_file_that_reads_the_old_one(tmp_path: Path, capsys: pytest.CaptureFixture[str], line: str, said: str) -> None:
    table = moved(tmp_path, {"foms/user.py": "from foms.old import label\n"})
    new = tmp_path / NEW
    new.write_text(new.read_text(encoding="utf-8").replace("import json\n", f"import json\n{line}\n", 1), encoding="utf-8")
    assert said in refused(tmp_path, table, capsys)


def test_refuses_a_global_value_split_from_its_reader(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    moves = {NEW: {"about": "셈.", "from": [f"{OLD}:_seen", f"{OLD}:see"]}, QUERIES: {"about": "읽기.", "from": [f"{OLD}:seen"]}}
    assert "global 로 고치는 값이 여러 파일로 갈라짐" in refused(tmp_path, moved(tmp_path, {OLD: COUNTER}, moves), capsys)


@pytest.mark.parametrize("line", ["foms.old.LIMIT = 5", "setattr(foms.old, 'LIMIT', 5)"])
def test_refuses_when_running_code_swaps_a_name(tmp_path: Path, capsys: pytest.CaptureFixture[str], line: str) -> None:
    table = moved(tmp_path, {"foms/user.py": f"import foms.old\n\n{line}\n"}, SPLIT)
    said = refused(tmp_path, table, capsys)
    assert "바꿔 끼움: LIMIT" in said and "foms/user.py" in said


def test_swapping_is_fine_when_the_old_name_is_the_new_file(tmp_path: Path) -> None:
    table = moved(tmp_path, {"foms/user.py": "import foms.old\n\nfoms.old.LIMIT = 5\nprint(foms.old.many(5))\n"})
    assert leave(tmp_path, table, "--write") == 0
    assert run(tmp_path, "-m", "foms.user") == "False"
