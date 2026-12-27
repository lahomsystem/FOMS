"""옛 마법사 화면과 새 화면이 그린 글에서 일부러 바꾼 자리를 같은 글로 바꾼다. 남은 글은 한 글자도 달라지면 안 된다."""

from __future__ import annotations

import json
import re

from tests.support.area_paths import ROOT

WIZARD = "dist/drawing-wizard.js"
#: 옛 화면이 싣던 파일 → 새 화면이 싣는 파일.
ASSETS: dict[str, str] = json.loads((ROOT / "tools/qa/moves/drawing/R19-w11.json").read_text(encoding="utf-8"))["assets"]
_LINK = re.compile(r'<link rel="stylesheet" href="/static/([^"?]+)[^"]*">')
_SCRIPT = re.compile(r'<script\b([^>]*?) ?\bsrc="(?:/static/([^"?]+)[^"]*|(https:[^"]+))"([^>]*)></script>')
_HEAD_URL = re.compile(r' data-head-url="([^"]*)"')


def loaded(page: str) -> list[str]:
    """화면이 싣는 스크립트를 차례대로. 새 이름으로 적고, 여러 스크립트가 된 마법사 묶음은 한 번만 적는다."""
    names = [ASSETS.get(found[2], found[2]) or found[3] for found in _SCRIPT.finditer(page)]
    return [name for at, name in enumerate(names) if name != WIZARD or WIZARD not in names[:at]]


def styles(page: str) -> list[str]:
    """화면이 싣는 모양을 차례대로. 새 이름으로 적는다."""
    return [ASSETS.get(found[1], found[1]) for found in _LINK.finditer(page)]


def head_url(page: str) -> list[str]:
    """그림 종류 분류기의 주소. 옛것은 스크립트 태그에, 새것은 화면 뿌리에 적는다."""
    return _HEAD_URL.findall(page)


def _script(found: re.Match[str]) -> str:
    name = ASSETS.get(found[2], found[2]) or found[3]
    if name.startswith("dist/"):
        return ""
    return f"<스크립트 {name}{found[1]}{found[4]}>"


def without_moved(page: str) -> str:
    """싣는 이름을 맞추고, 화면에 보이지 않는 설명을 걷어 낸 화면. 이어진 빈칸은 하나로 줄인다."""
    page = _HEAD_URL.sub("", page)
    page = _LINK.sub(lambda found: f"<모양 {ASSETS.get(found[1], found[1])}>", page)
    page = _SCRIPT.sub(_script, page)
    page = re.sub(r"<!--.*?-->", "", page, flags=re.S)
    return re.sub(r"\s+", " ", page)
