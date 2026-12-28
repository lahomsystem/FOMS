"""AI 도면팀원 구역 시험이 쓰는 이름마다 옛 자리와 새 자리를 적은 표."""
from __future__ import annotations

from types import ModuleType
from typing import Any

from tests.support.area_paths import AreaPaths

_ACCOUNT = "foms.services.drawing_agent_account"
_NEW_ACCOUNT = "foms.areas.drawing_agent.service.account"

_CODE = {
    # 시험이 통째로 부르는 모듈
    "agent_digest": ("foms.services.drawing_agent_digest", "foms.areas.drawing_agent.service.digest"),
    "notes": ("foms.services.drawing_agent_notes", "foms.areas.drawing_agent.service.notes"),
    # AI 도면팀원 계정
    "AGENT_NAME": (f"{_ACCOUNT}:AGENT_NAME", f"{_NEW_ACCOUNT}:AGENT_NAME"),
    "AGENT_USERNAME": (f"{_ACCOUNT}:AGENT_USERNAME", f"{_NEW_ACCOUNT}:AGENT_USERNAME"),
}

#: 이 구역 시험은 바꿔 끼우는 이름이 없다.
_PATCHES: dict[str, tuple[str, str]] = {}

_FILES = {
    # static 폴더에서부터 적은 길
    "NOTE_SCRIPT": ("js/drawing/agent-note.js", "../frontend/drawing_agent/note/main.ts"),
}

_TABLE = AreaPaths("drawing_agent", _CODE, _PATCHES, _FILES)


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)


def patch_target(name: str) -> tuple[ModuleType, str]:
    """바꿔치기할 (모듈, 속성 이름)을 준다."""
    return _TABLE.patch_target(name)
