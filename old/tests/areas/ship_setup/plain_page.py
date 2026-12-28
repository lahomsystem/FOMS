"""화면 HTML 에서 스크립트와 모양을 싣는 자리를 뺀다. 옛 화면과 새 화면은 그 자리만 다르다."""

from __future__ import annotations

import re
from typing import Any

from tests.areas.ship_assign.both_ways import answer

#: 싣는 자리. 새 화면은 옛 화면이 따로 싣던 파일 몇 개를 하나로 묶어 싣는다.
_LOADED = re.compile(r"<script\b[^>]*>.*?</script>|<style\b[^>]*>.*?</style>|<link\b[^>]*rel=\"stylesheet\"[^>]*>", re.S)


def without_loaded(page: str) -> str:
    """싣는 자리를 빼고, 이어진 빈칸은 화면에 보이는 대로 하나로 줄인다."""
    return re.sub(r"\s+", " ", _LOADED.sub(" ", page)).strip()


def loaded(page: str) -> list[str]:
    """화면이 싣는 파일의 자리와, 그 파일을 싣는 방법. 적힌 차례 그대로다. 파일 내용에서 나온 판 표시는 뺀다."""
    return [re.sub(r"\?v=[^\"]*", "", tag) for tag in _LOADED.findall(page)]


def page_answer(response: Any) -> tuple[int, list[tuple[str, str]], str]:
    """답을 적되, 화면이면 싣는 자리를 빼고, 글자마다 달라지는 머리글(글자 수 · 내용 표시)도 뺀다."""
    status, headers, text = answer(response)
    if response.mimetype != "text/html":
        return status, headers, text
    return status, [pair for pair in headers if pair[0] not in {"Content-Length", "ETag"}], without_loaded(text)
