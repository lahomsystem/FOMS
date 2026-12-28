"""propose_create 를 부르는 파일 목록 계약.

새로 만들기 길마다 딸린 연결(links=)을 실어야 같은 날 이어진다.
새 부르는 곳이 생기면 이 시험이 깨진다 — 파일 경로만 센다(줄 번호는 세지 않는다).
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CODE_DIRS = ("foms", "scripts", "tools")  # 운영 코드가 사는 곳 — 시험 · 문서 · 내려받은 꾸러미는 보지 않는다
PATTERN = re.compile(r"\bpropose_create\b")

CALLERS = frozenset({
    "foms/areas/assistant/service/handoff_learning/gates.py",
    "foms/areas/assistant/service/photo/learning.py",
    "foms/areas/assistant/service/photo/rule_node.py",
    "foms/services/brain/action_runner.py",
    "foms/services/brain/actions.py",
    "foms/services/brain/change_request_check.py",
    "foms/services/brain/chat_reports.py",
    "foms/services/brain/doc_import.py",
    "foms/services/brain/photo_cards.py",
    "foms/services/brain/plan_links.py",
    "foms/services/brain/proposals.py",
    "foms/services/brain/template_fix.py",
    "foms/services/cs_agent/handoff_learning_gates.py",
    "foms/services/cs_agent/photo_learning.py",
    "foms/services/cs_agent/photo_rule_node.py",
})


def _found() -> set[str]:
    out: set[str] = set()
    paths = [*ROOT.glob("*.py"), *(p for d in CODE_DIRS for p in (ROOT / d).rglob("*.py"))]
    for path in paths:
        rel = path.relative_to(ROOT)
        if "__pycache__" in rel.parts:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        if PATTERN.search(text):
            out.add(rel.as_posix())
    return out


def test_propose_create_callers_match_the_list():
    found = _found()
    added = sorted(found - CALLERS)
    gone = sorted(CALLERS - found)
    assert not added, (
        f"propose_create 를 새로 부르는 파일이 생겼다: {added}. "
        "새 길이면 links= 로 딸린 연결을 실었는지 확인하고 목록에 더하라"
    )
    assert not gone, f"목록에 있는데 더는 부르지 않는 파일: {gone}. 목록에서 빼라"
