"""현황판의 옛 화면 글과 새 화면 글을 같은 꼴로 맞춘다. 일부러 다르게 적은 것만 맞추고 나머지는 그대로 둔다."""

from __future__ import annotations

import re
from typing import Any

#: 부를 때마다, 또는 싣는 파일의 이름에 따라 달라지는 머리글. 이름이 있는지만 견준다.
CHANGING_HEADERS = {"Content-Length", "ETag", "X-FOMS-REQ-DIAG", "X-Request-ID", "Set-Cookie", "Date"}
#: 걸린 시간이 든 머리글. 숫자만 가리고 이름과 차례는 견준다.
TIMED_HEADERS = {"Server-Timing", "X-FOMS-EPT-B7-RENDER-MS", "X-FOMS-EPT-B7-PHASES"}
#: 옛 화면이 따로따로 싣던 파일. 새 화면은 아래 두 묶음으로 싣는다.
OLD_FILES = re.compile(
    r'<(?:link|script)[^>]*/static/(?:css/components/foms-(?:v2-cs-hero|call-log|draft-resume)'
    r"|css/contexts/orders/dashboard-(?:grid|gateway-notifications|control-tower|tower-weather)|js/foms/mobile-(?:queue-scroll|queue-focus|tower|tower-colors))"
    r"\.(?:css|js)[^>]*>(?:</script>)?"
    r"|/static/js/foms/tablet-bulk-select\.js\S*"  # 한꺼번에 싣는 파일 목록에 적힌 주소
)
NEW_FILES = re.compile(
    r"<(?:link|script)[^>]*/static/dist/(?:board|board-phone)\.(?:css|js)[^>]*>(?:</script>)?"
    r'|\?v=[0-9a-f]+(?=" alt="[^"]*" class="erp-lahom-logo)'  # 새 화면은 로고 주소에도 판 번호를 붙인다
)
#: 옛 화면이 태그에 바로 적던 모양을 새 화면은 class 로 적는다. 어느 class 가 어느 모양인지까지 견준다.
MOVED_STYLES = {
    "board-head": "font-size: 1.1rem; font-weight: 700; color: #495057; background-color: #e9ecef;",
    "board-cell": "font-size: 1.1rem; color: #495057;",
    "board-cell-long": "font-size: 1.1rem; color: #495057; word-break: break-word;",
    "board-cell-customer": "font-size: 1.1rem; color: #212529; min-width: 120px;",
    "board-fit": "width: fit-content;",
    "board-dates": "line-height:1.6;",
    "board-date-input": "font-size: 1rem; max-width: 10rem;",
    "board-empty": "font-size: 1.1rem;",
    "board-file-count": "cursor: pointer; font-size: 1rem !important; padding: 0.4em 0.7em !important; text-align: center; display: inline-block;",
    "board-detail-link": "cursor: pointer; font-size: 1rem !important; padding: 0.4em 0.7em !important; text-align: center; display: inline-block; text-decoration: none;",
    "board-detail-icon": "font-size: 1rem !important;",
    "board-quest-mark": "font-size: 1rem; padding: 0.4em 0.7em;",
    "board-quest-toggle": "font-size: 1.1rem; padding: 0.5em 0.8em;",
    "board-quest-title": "font-size: 1.05rem;",
    "board-quest-state": "font-size: 0.9rem; padding: 0.4em 0.6em;",
    "board-quest-small": "font-size: 0.9rem;",
    "board-quest-team": "font-size: 1rem;",
    "board-quest-approved": "font-size: 0.9rem; padding: 0.3em 0.6em;",
    "board-quest-approve": "font-size: 0.9rem; padding: 0.3rem 0.6rem;",
    "board-bulk-status": "width: auto; min-width: 8rem;",
    "board-filters": "border-top: 1px solid #e9ecef; border-bottom-left-radius: 8px; border-bottom-right-radius: 8px; padding: 0.75rem 1.25rem;",
    "board-filter-name": "color: #6c757d; font-weight: 600; font-size: 0.95rem;",
    "board-filter-search": "width: auto; flex: 1; min-width: 200px; max-width: 320px;",
    "board-filter-choice": "width: auto; min-width: 110px;",
    "board-filter-check": "width: 1.1em; height: 1.1em; cursor: pointer;",
    "board-filter-check-name": "font-size: 0.9rem; cursor: pointer; padding-top: 2px;",
}
#: 다른 규칙의 !important 에 늘 져서 화면에 나타나지 않던 모양. 새 화면은 적지 않는다.
UNSEEN_STYLES = re.compile(r'(<span class="badge bg-[^"]*")\s+style="font-size: 1\.1rem; padding: 0\.5em 0\.[78]em;"')
#: 설정을 담은 빈 칸. 옛 화면은 style 로, 새 화면은 hidden 으로 숨긴다.
HIDDEN_BOX = re.compile(r'(<div id="erp-dashboard-config"[^\n]*) hidden(?= aria-hidden="true"></div>)')
TAG = re.compile(r"""<([a-z][a-z0-9]*)((?:\s+[^\s=<>"']+(?:=(?:"[^"]*"|'[^']*'))?)+)(\s*/?>)""")
MOVED_CLASS = re.compile(r'(?<=[ "])(?:' + "|".join(sorted(MOVED_STYLES, key=len, reverse=True)) + r')(?=[ "])')
#: 옛 화면이 태그에 바로 적던 움직임과, 새 화면이 그 자리에 두고 `board.js` 가 찾는 표시.
MOVED_ACTIONS = {
    'onchange="this.form.submit()"': "data-board-filter",
    'onclick="saveDraftsmanAssignment()"': "data-board-save-draftsmen",
    'onclick="submitDrawingRevision()"': "data-board-send-revision",
}


def without_files(body: bytes, files: re.Pattern[str]) -> bytes:
    """이름이 바뀐 스타일과 스크립트를 싣는 줄, 그 자리에 남는 빈 줄을 지운다."""
    # 새 화면은 설명글을 브라우저로 보내지 않는다. 설명글은 화면에 보이지 않으니 양쪽에서 빼고 견준다.
    shown = re.sub(r"<!-- .*? -->", "", body.decode())
    lines = (files.sub("", line) for line in shown.splitlines())
    return "\n".join(line for line in lines if line.strip()).encode()


def with_styles_first(body: bytes) -> bytes:
    """class 로 옮긴 모양을 옛 글로 되돌리고, 태그에 적은 모양을 모두 맨 앞에 둔다. 그 밖의 글은 그대로다."""

    def rewrite(tag: re.Match[str]) -> str:
        name, words, end = tag.groups()
        styles = re.findall(r'\sstyle="([^"]*)"', words)
        words = re.sub(r'(?:\n\s*|\s)style="[^"]*"', "", words)
        written = re.search(r'\sclass="([^"]*)"', words)
        for moved in MOVED_CLASS.findall(written[0]) if written else ():
            styles.append(MOVED_STYLES[moved])
            words = words.replace(f' class="{moved}"', "", 1).replace(f' {moved}"', '"', 1)
        return f"<{name}{''.join(f' style={style!r}' for style in styles)}{words}{end}"

    text = HIDDEN_BOX.sub(r'\1 style="display:none"', UNSEEN_STYLES.sub(r"\1", body.decode()))
    return TAG.sub(rewrite, text).encode()


def with_marks(body: bytes) -> bytes:
    """옛 화면의 움직임을 새 화면의 표시로 바꿔 적는다. 새 화면에 옛 글이 남거나 표시가 빠지면 어긋난다."""
    for action, mark in MOVED_ACTIONS.items():
        body = body.replace(action.encode(), mark.encode())
    return body


def steady(headers: Any) -> list[tuple[str, str]]:
    def shown(name: str, value: str) -> str:
        if name in CHANGING_HEADERS:
            return ""
        return re.sub(r"\d+(\.\d+)?", "0", value) if name in TIMED_HEADERS else value

    return sorted((name, shown(name, value)) for name, value in headers)
