"""비교용 서버가 요청마다 '저장한 뒤 무엇을 낡았다고 알렸는가'를 한 줄로 적는지 본다.

기록 장치는 모듈에 든 함수를 바꿔 끼우므로, 다른 시험에 번지지 않게 따로 띄운 파이썬에서 돌린다.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CLEAR = "invalidate_dashboard_family orders"
BUMP = "bump_table_versions orders"
PROBE = '''
import sys
from pathlib import Path
from types import ModuleType

sys.path.insert(0, ".")
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from foms.services.common import dashboard_cache, table_version_counter

# 앱의 파일들처럼 비우는 함수를 이름으로 미리 가져다 둔 모듈.
screen = ModuleType("qa_probe_screen")
screen.invalidate_dashboard_family = dashboard_cache.invalidate_dashboard_family
sys.modules["qa_probe_screen"] = screen
table_version_counter.register_table_version_listener()

from tools.qa.compare_server import Effects, StaleMarks

db = Session(create_engine("sqlite://"))


def clear():
    screen.invalidate_dashboard_family("orders")


def save():
    table_version_counter.mark_tables_dirty(db, "orders")
    db.commit()


STEPS = {
    "/twice": [save, clear, clear],
    "/too-early": [clear, save],
    "/forgot": [save],
    "/both-sides": [clear, save, clear],
    "/only-reads": [],
}


def app(environ, start_response):
    for step in STEPS[environ["PATH_INFO"]]:
        step()
    return [b""]


wrapped = StaleMarks(Effects(Path(sys.argv[1]))).wrap(app)
for path in STEPS:
    wrapped({"REQUEST_METHOD": "POST", "PATH_INFO": path}, None)
clear()
'''


def test_each_request_leaves_one_line_of_what_it_threw_away(tmp_path: Path) -> None:
    log = tmp_path / "effects.jsonl"
    env = {**os.environ, "DATABASE_URL": "sqlite:///:memory:", "PYTHONUTF8": "1"}
    done = subprocess.run([sys.executable, "-W", "ignore", "-c", PROBE, str(log)],
                          cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8", timeout=120)
    assert done.returncode == 0, done.stderr[-2000:]

    lines = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]

    assert {line["kind"] for line in lines} == {"낡은 목록 버림"}
    assert [(line["where"], line["what"], line["early"]) for line in lines] == [
        ("POST /twice", [BUMP, CLEAR], []),
        # 저장하기 전에 비우면 그사이 옛 목록이 다시 담길 수 있어 따로 적는다.
        ("POST /too-early", [BUMP], [CLEAR]),
        ("POST /forgot", [BUMP], []),
        ("POST /both-sides", [BUMP, CLEAR], []),
        ("요청 밖", [CLEAR], []),
    ]
