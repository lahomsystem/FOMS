"""함수 안의 import 를 올릴 때와 그대로 둘 때."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from tests.support.moving_code import FILES, NEW, OLD, QUERIES, build
from tools.qa import move_code, same_code
from tools.qa.code_tree import Tree
from tools.qa.move_table import read_table

LIFT: dict[str, object] = {"lift_imports": True}


def moved(root: Path, old: str, files: dict[str, str] | None = None, table: dict[str, object] | None = None) -> str:
    """옛 파일 하나를 옮긴 글. 옮긴 것이 옛것과 같은지도 본다."""
    where = build(root, {**FILES, **(files or {}), OLD: old}, {**LIFT, **(table or {})})
    assert move_code.main([str(where), "--write"], root) == 0
    tree = Tree(root)
    results = list(same_code.Judge(read_table(where, tree), tree, tree).results())
    assert {result.verdict for result in results} == {same_code.SAME}, results
    return (root / NEW).read_text(encoding="utf-8")


def load(root: Path, module: str) -> subprocess.CompletedProcess[str]:
    """새로 뜬 파이썬에서 모듈 하나만 불러 본다."""
    return subprocess.run([sys.executable, "-X", "utf8", "-c", f"import {module}"], cwd=root, capture_output=True, text=True, encoding="utf-8", check=False)


def test_an_installed_package_stays_where_it_was(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    old = "def push(row):\n    from no_such_package import send\n    import json\n    return send(json.dumps(row))\n"
    text = moved(tmp_path, old)
    assert "def push(row):\n    from no_such_package import send\n    return send(json.dumps(row))\n" in text
    assert "import json\n" in text.split("def ")[0]
    assert "함수 안에 그대로 둔 import: foms/old.py:2 — send (바깥 패키지)" in capsys.readouterr().out
    assert load(tmp_path, "foms.areas.sample.service").returncode == 0


@pytest.mark.parametrize("line", ["import no_such_package", "import no_such_package.deep as deep", "from no_such_package.deep import send as deep"])
def test_every_way_to_write_it_stays(tmp_path: Path, line: str) -> None:
    text = moved(tmp_path, f"def push():\n    {line}\n    return 1\n")
    assert f"    {line}\n" in text
    assert "no_such" not in text.split("def ")[0]


@pytest.mark.parametrize("line", ["from no_such_package import send", "from foms.helpers import won as send", "import json as send"])
def test_an_import_that_handles_failure_is_never_lifted(tmp_path: Path, line: str) -> None:
    body = f"def push():\n    try:\n        {line}\n        return send\n    except ImportError:\n        return None\n"
    assert body in moved(tmp_path, body)


def test_our_code_that_loads_the_old_file_stays(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """옛 파일이 새 파일을 부르게 되는 날, 위로 올린 줄은 돌고 도는 import 가 된다."""
    files = {"foms/desk.py": "from foms.middle import NAME\n\n\ndef desk():\n    return NAME\n",
             "foms/middle.py": "import foms.old\n\nNAME = 'desk'\n"}
    old = "def a():\n    from foms.desk import desk\n    from foms.helpers import won\n    return won(desk())\n"
    text = moved(tmp_path, old, files)
    assert "    from foms.desk import desk\n    return won(desk())\n" in text
    assert "from foms.helpers import won\n" in text.split("def ")[0]
    assert ("올리면 돌고 도는 import 가 생김: foms/areas/sample/service.py → foms/desk.py → foms/middle.py → foms/old.py"
            in capsys.readouterr().out)


def test_new_files_that_would_circle_keep_one_inside(tmp_path: Path) -> None:
    """서로 부르는 둘 가운데 한쪽만 올린다. 남은 쪽은 새 자리에서 가져온다."""
    files = {"foms/other.py": "def b():\n    from foms.old import a  # 서로 부른다\n    return a\n"}
    old = "def a():\n    from foms.other import b\n    return b\n"
    moves = {NEW: {"about": "", "from": [f"{OLD}:a"]}, QUERIES: {"about": "", "from": ["foms/other.py:b"]}}
    service = moved(tmp_path, old, files, {"moves": moves})
    queries = (tmp_path / QUERIES).read_text(encoding="utf-8")
    assert "from foms.areas.sample.queries import b\n\n" in service
    assert "def b():\n    from foms.areas.sample.service import a  # 서로 부른다\n    return a\n" in queries
    assert load(tmp_path, "foms.areas.sample.service").returncode == 0
    assert load(tmp_path, "foms.areas.sample.queries").returncode == 0


def test_lines_left_inside_call_the_new_place(tmp_path: Path) -> None:
    """올리라고 적지 않았어도 옮긴 이름은 새 자리에서, 점으로 적은 것은 온전한 이름으로 가져온다."""
    old = "def a():\n    from foms.old import (\n        b,\n    )  # 나중에\n    from .helpers import won\n    return won(b())\n\n\ndef b():\n    return 1\n"
    moves = {NEW: {"about": "", "from": [f"{OLD}:a"]}, QUERIES: {"about": "", "from": [f"{OLD}:b as bee"]}}
    text = moved(tmp_path, old, table={"moves": moves, "lift_imports": False})
    assert ("def a():\n    from foms.areas.sample.queries import bee as b  # 나중에\n"
            "    from foms.helpers import won\n    return won(b())\n") in text
