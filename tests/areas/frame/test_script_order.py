"""새 틀이 싣는 스크립트가 옛 틀과 같은 차례인지 본다.

모두 문서를 다 읽은 뒤 적힌 차례대로 돈다. 앞 파일이 만든 이름을 뒤 파일이 쓰므로 차례가 바뀌면 화면이 깨진다.
"""

from __future__ import annotations

import re

import pytest
from flask import g, render_template

from db import db_session
from models import User

#: 새 묶음 하나로 합치거나 이름을 바꾼 옛 파일. 여럿이 한 묶음이면 가장 앞 자리에서 돈다.
MOVED = {
    "js/foms/visual-viewport.js": "dist/frame-view-settings.js",
    "js/foms/theme.js": "dist/frame-view-settings.js",
    "js/foms/ui-zoom.js": "dist/frame-view-settings.js",
    "js/foms/font-scale.js": "dist/frame-view-settings.js",
    "js/foms/tablet-density-toggle.js": "dist/frame-view-settings.js",
    "js/foms/sync.js": "dist/frame-sync.js",
    "js/foms/offline-queue.js": "dist/frame-offline-queue.js",
    "js/foms/tablet-side-sheet.js": "dist/frame-side-sheet.js",
    "js/foms/erp-mine-only.js": "dist/frame-mine-only.js",
    "js/components/foms-mobile-select.js": "dist/frame-mobile-select.js",
    "js/global-nav-runtime.js": "dist/frame-nav.js",
    "js/foms/a2hs-prompt.js": "dist/frame-add-to-home.js",
    "js/foms/rum-baseline.js": "dist/frame-speed.js",
    "js/foms/scroll-stuck-probe.js": "dist/frame-scroll-stuck.js",
    "js/foms/foms-nav-triage-badge.js": "dist/frame-triage-badge.js",
    "js/erp-sub-nav-sticky.js": "dist/frame-sub-nav-sticky.js",
    "js/runtime/erp-shell.js": "dist/frame-shell.js",
    "js/foms/fragment-loader.js": "dist/frame-fragment-loader.js",
    "js/foms/photo-capture.js": "dist/frame-photo-capture.js",
    "js/foms/as-kind-toggle.js": "dist/frame-as-kind-toggle.js",
    "js/foms/partner-order-filter.js": "dist/frame-partner-filter.js",
    "js/foms/graft-cells.js": "dist/frame-graft-cells.js",
    "js/foms/foms-drawing-alert.js": "dist/frame-drawing-alert.js",
    "js/runtime/script.js": "dist/frame-common-form.js",
    "js/runtime/foms-release-watch.js": "dist/frame-release-watch.js",
}
#: 옛 틀에서는 줄 안에 있어 어느 파일보다도 먼저 돌던 것. 새 틀은 머리에서 가장 먼저 싣는다.
FIRST = "dist/frame-tail.js"
#: 옛 틀에서는 바로 앞 파일(Socket.IO) 뒤 줄 안에 있던 것.
AFTER_SOCKET = "dist/frame-socket.js"

SCRIPT = re.compile(r'<script\b[^>]*?\bsrc="([^"]+)"')
COMMENT = re.compile(r"<!--.*?-->", re.S)


def loaded(*templates: str) -> list[str]:
    """이 템플릿들이 싣는 스크립트 주소. 판 번호와 `/static/` 은 뗀다."""
    html = COMMENT.sub("", "\n".join(render_template(name) for name in templates))
    return [url.split("?")[0].removeprefix("/static/") for url in SCRIPT.findall(html)]


def expected(old: list[str]) -> list[str]:
    """옛 목록을 새 이름으로 바꾼 것."""
    new = [FIRST]
    for url in old:
        name = MOVED.get(url, url)
        if name not in new:
            new.append(name)
        if "socket.io" in url:
            new.append(AFTER_SOCKET)
    return new


@pytest.mark.parametrize("path", ["/", "/erp/dashboard", "/erp/dashboard?pane=1", "/admin"])
@pytest.mark.parametrize("role", [None, "ADMIN", "STAFF", "VIEWER"])
@pytest.mark.parametrize("rum", [True, False])
def test_same_order(app, monkeypatch, role, path, rum):
    """누가 어느 화면을 열어도 옛 틀과 같은 차례로 싣는다."""
    monkeypatch.setenv("FOMS_RUM_BASELINE_ENABLED", "1" if rum else "0")
    with app.test_request_context(path):
        if role:
            user = User(username="order-check", password="x", name="홍길동", role=role, team="SALES", is_active=True)
            db_session.add(user)
            db_session.commit()
            g.current_user = user
        old = loaded("partials/shared/layout_head.html", "partials/shared/layout_scripts.html")
        new = loaded("frame/head.html", "frame/scripts.html")
    assert ("js/foms/rum-baseline.js" in old) is rum
    assert ("js/runtime/foms-release-watch.js" in old) is bool(role)
    assert ("js/runtime/erp-shell.js" in old) is path.startswith("/erp/")
    assert new == expected(old)
