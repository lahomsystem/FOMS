"""견주기 장면 파일(`tools/qa/behave/`)과 구역 표는 읽히는 것만으로 환경 값을 바꾸지 않는다.

장면 파일은 시험도 읽는다. 읽히는 순간 스위치를 켜 두면 같은 자리에서 뒤에 도는 다른 시험이 까닭 없이 떨어진다.
켜야 할 스위치는 `tools/qa/profiles/<구역>.py` 의 `env` 에 적는다.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
READ_ALL = """
import importlib, os, pkgutil
from tools.qa import behave, profiles
before = dict(os.environ)
for package in (behave, profiles):
    for found in pkgutil.iter_modules(package.__path__, package.__name__ + "."):
        importlib.import_module(found.name)
print(sorted(name for name in {*before, *os.environ} if before.get(name) != os.environ.get(name)))
"""


def test_reading_scene_files_leaves_the_environment_alone():
    done = subprocess.run([sys.executable, "-X", "utf8", "-c", READ_ALL], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=False)
    assert done.returncode == 0, done.stderr[-2000:]
    assert done.stdout.strip().splitlines()[-1] == "[]"
