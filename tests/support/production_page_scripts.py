"""그린 생산 화면이 싣는 JS 파일의 차례 — 템플릿 글 대신 서버가 그린 HTML 의 ``<script>`` 태그를 읽는다."""
from __future__ import annotations

import re

_COMMENT = re.compile(r"<!--.*?-->", re.S)
_TAG = re.compile(r"<script\b([^>]*)>")
_SRC = re.compile(r'\bsrc="[^"?]*/foms-production-([\w-]+)\.js')


def production_scripts(html: str) -> list[tuple[str, bool]]:
    """``(이름, defer 로 싣는가)`` 를 화면에 적힌 차례로. 이름은 ``foms-production-`` 뒤 토막이고 ``?v=`` 뒤는 보지 않는다.

    ``<!-- … -->`` 안에 적힌 태그는 브라우저가 싣지 않으므로 세지 않는다.
    """
    found = []
    for attrs in _TAG.findall(_COMMENT.sub("", html)):
        src = _SRC.search(attrs)
        if src:
            found.append((src.group(1), bool(re.search(r"\sdefer\b", attrs))))
    return found
