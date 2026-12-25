"""새 주문 모듈을 모두 읽어 들여도 앱에 걸린 것이 늘지 않는지 센다.

옛 코드가 그대로 도는 동안 새 모듈이 함께 읽힌다. 읽는 것만으로 단계 명령 · 세션 듣개 · 주소 · 요청 앞뒤 일이
하나라도 더 걸리면 같은 일이 두 번 일어난다. 다른 시험이 먼저 읽어 둔 모듈에 가려지지 않게 새 프로세스에서 센다.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]

SESSION_EVENTS = (
    "before_flush", "after_flush", "after_flush_postexec", "before_commit", "after_commit",
    "after_soft_rollback", "after_rollback", "after_begin", "after_transaction_end", "do_orm_execute",
)

COUNT = '''
import importlib, json, pkgutil, sys

import app
from sqlalchemy.orm import Session
from foms.services.orders.order_transition_service import COMMAND_REGISTRY

EVENTS = json.loads(sys.argv[1])


def hooks(group):
    plain = [(name, getattr(f, "func", f)) for name, found in group.items() for f in found]
    return sorted(f"{name}:{f.__module__}.{f.__qualname__}" for name, f in plain)


def count():
    flask_app = app.app
    session = Session()
    return {
        "commands": sorted(COMMAND_REGISTRY),
        "listeners": {name: len(list(getattr(session.dispatch, name))) for name in EVENTS},
        "blueprints": sorted(flask_app.blueprints),
        "urls": sorted(f"{rule.rule} {sorted(rule.methods)} {rule.endpoint}" for rule in flask_app.url_map.iter_rules()),
        "before": hooks(flask_app.before_request_funcs),
        "after": hooks(flask_app.after_request_funcs),
        "context": hooks(flask_app.template_context_processors),
    }


before = count()
import foms.areas
read = []
for area in pkgutil.iter_modules(foms.areas.__path__, "foms.areas."):
    if not area.name.startswith("foms.areas.order_"):
        continue
    package = importlib.import_module(area.name)
    for module in pkgutil.walk_packages(package.__path__, area.name + "."):
        importlib.import_module(module.name)
        read.append(module.name)
print("COUNTED" + json.dumps({"before": before, "after": count(), "read": read}))
'''


@pytest.fixture(scope="module")
def counted() -> dict:
    """새 모듈을 읽기 전과 읽은 뒤에 앱에 걸린 것을 센 표."""
    done = subprocess.run(
        [sys.executable, "-X", "utf8", "-c", COUNT, json.dumps(SESSION_EVENTS)],
        cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=300, check=False,
    )
    lines = [line for line in done.stdout.splitlines() if line.startswith("COUNTED")]
    assert done.returncode == 0 and lines, done.stderr[-3000:]
    return json.loads(lines[-1][len("COUNTED"):])


def test_every_new_module_was_read(counted):
    """새 주문 묶음의 파이썬 파일이 하나도 빠지지 않고 읽혔다."""
    files = {
        ".".join(path.relative_to(ROOT).with_suffix("").parts)
        for path in (ROOT / "foms" / "areas").glob("order_*/**/*.py")
        if path.name != "__init__.py"
    }
    assert files
    assert files - set(counted["read"]) == set()


@pytest.mark.parametrize("what", ["commands", "listeners", "blueprints", "urls", "before", "after", "context"])
def test_reading_new_modules_adds_nothing(counted, what):
    """새 모듈을 읽기만 해서는 앱에 아무것도 더 걸리지 않는다."""
    assert counted["before"][what], "센 것이 없으면 잰 것이 아니다"
    assert counted["after"][what] == counted["before"][what]


@pytest.mark.parametrize("what", ["before", "after", "context"])
def test_each_hook_is_attached_once(counted, what):
    """같은 함수가 요청 앞뒤 일에 두 번 걸려 있지 않다."""
    hooks = counted["after"][what]
    assert sorted(set(hooks)) == hooks


def test_sync_listeners_are_attached(counted):
    """날짜와 입금을 맞추는 듣개가 걸린 채로 센 것이다."""
    assert counted["before"]["listeners"]["before_flush"] >= 2
