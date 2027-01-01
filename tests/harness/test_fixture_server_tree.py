"""준비물 서버는 `--tree` 로 준 나무의 앱 코드를 돌린다.

준비물 모듈이 앱 코드를 먼저 읽으면 나무를 바꿔도 이 저장소의 코드가 돌아, 옛 사본과 견준 결과가 늘 '같음'으로 나온다.
"""
from __future__ import annotations

import subprocess
import sys

import pytest

import models  # noqa: F401 - 앱 코드가 먼저 읽힌 때를 만든다
from tools.qa import fixtures

READ_ALL = """
import importlib, pkgutil, sys
sys.path.insert(0, sys.argv[1])
from tools.qa import fixtures
for found in pkgutil.iter_modules(fixtures.__path__):
    importlib.import_module(f"tools.qa.fixtures.{found.name}")
    if fixtures.read_elsewhere(sys.argv[2]):
        sys.exit(f"{found.name} 이 앱 코드를 먼저 읽습니다: {fixtures.read_elsewhere(sys.argv[2])}")
"""


def test_reading_sample_data_does_not_read_the_app(tmp_path):
    done = subprocess.run([sys.executable, "-X", "utf8", "-c", READ_ALL, str(fixtures.REPO_ROOT), str(tmp_path)],
                          capture_output=True, text=True, encoding="utf-8", timeout=120)
    assert done.returncode == 0, done.stderr


def test_server_stops_when_the_app_came_from_another_tree(tmp_path):
    with pytest.raises(SystemExit, match="다른 곳에서 먼저 읽혔습니다"):
        fixtures.serve(lambda _ctx: None, ["--tree", str(tmp_path), "--db", str(tmp_path / "qa.db"), "--egress-log", str(tmp_path / "out.log")])


def test_the_app_of_the_same_tree_may_be_read_first():
    assert fixtures.read_elsewhere(str(fixtures.REPO_ROOT)) == []
