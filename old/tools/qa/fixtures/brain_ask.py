"""회사 지식 화면의 준비물 — 새 화면 스위치를 켜고 ADMIN 으로 들어가 물어보기 · 지식 화면을 연다.

할 일 대본(`tools/qa/scenarios/brain_fix_wrong_answer.json`)이 쓴다. 지식 자료는 따로 심지 않는다
(로컬에 AI 연결이 없으므로 답 화면은 나오지 않고, 화면 틀과 단추 동작만 본다).
실행: python -m tools.qa.fixtures.brain_ask --db <파일> --egress-log <파일> [--port N]
"""
from __future__ import annotations

import os
from typing import Any

from tools.qa.fixtures import serve

SWITCHES = ("FOMS_GRAFT_BRAIN_UI", "FOMS_GRAFT_ACTIONS", "FOMS_GRAFT_BRAIN_CHANGE_REQUEST")


def seed(ctx: Any) -> None:
    """새 화면 스위치를 모두에게 켠다(스위치는 요청마다 환경변수에서 읽는다)."""
    for name in SWITCHES:
        os.environ[f"{name}_ENABLED"] = "1"
        os.environ[f"{name}_COHORT"] = "all"


if __name__ == "__main__":
    serve(seed)
