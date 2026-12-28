"""생산 화면 시험 — 로그인하고 기기 쿠키를 심은 뒤 화면을 받아 글로 돌려주는 도우미(5개 파일의 같은 복사본을 모았다)."""

from __future__ import annotations

from tests.support.production_factory_seed import TABLET, set_cookies
from tests.support.production_floor_assets import with_old_tags
from tests.support.production_part_claim_seed import login


def get_page(client, who, url: str, cookies: dict = TABLET) -> str:
    login(client, who)
    set_cookies(client, cookies)
    resp = client.get(url)
    assert resp.status_code == 200, (url, resp.status_code)
    return with_old_tags(resp.get_data(as_text=True))
