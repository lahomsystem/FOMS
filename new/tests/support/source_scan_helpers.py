"""소스 문자열 훑기 도우미 — CSS 덩이 · script 태그 · 저장소 파일 목록(복사본을 모았다)."""

from __future__ import annotations

import re
from pathlib import Path


def css_blocks(css: str, head: str) -> str:
    """head 로 시작하는 덩이(@media · @container) 몸통 — 괄호 짝 맞춤. 같은 머리가 여럿이면 이어 붙인다."""
    out = []
    for m in re.finditer(re.escape(head) + r"\s*\{", css):
        depth, i = 1, m.end()
        while depth and i < len(css):
            depth += {"{": 1, "}": -1}.get(css[i], 0)
            i += 1
        out.append(css[m.end():i - 1])
    assert out, head
    return "\n".join(out)


def script_tag_containing(html: str, needle: str, tag_re: re.Pattern) -> str:
    """`tag_re` 로 찾은 script 태그 중 needle 이 든 첫 태그를 돌려준다(없으면 실패)."""
    for match in tag_re.finditer(html):
        tag = match.group(0)
        if needle in tag:
            return tag
    raise AssertionError(f"script tag not found: {needle}")


def repo_pin_scan_sources(root: Path, exclude: set[str]) -> list[Path]:
    """핀 일치 검사용 저장소 파일 목록(기존 관례와 동일한 제외 규칙)."""
    return [
        p
        for ext in ("*.html", "*.js", "*.py")
        for p in root.glob(f"**/{ext}")
        if not any(part in exclude for part in p.parts)
    ]
