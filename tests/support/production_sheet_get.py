"""생산 작업 시트 화면 받기 — 두 시험 파일의 같은 복사본을 모았다."""

from __future__ import annotations

import time

from foms.services.production.pc_view import EDIT_COOKIE, EDIT_COOKIE_PATH
from tests.support.production_home_step_panel_seed import get_html, set_cookies


def get_sheet(client, oid: int, device: dict, *, edit: bool = False) -> str:
    set_cookies(client, device)
    client.delete_cookie(EDIT_COOKIE, domain="localhost", path=EDIT_COOKIE_PATH)
    if edit:
        client.set_cookie(EDIT_COOKIE, str(int(time.time())), domain="localhost", path=EDIT_COOKIE_PATH)
    return get_html(client, f"/erp/production/sheet/{oid}")
