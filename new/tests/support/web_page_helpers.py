"""화면 · API 응답을 받아 오는 시험 도우미 — 본문이 같던 복사본을 한 곳으로 모았다."""

from __future__ import annotations

from tests.support.production_factory_seed import TABLET, set_cookies
from tests.support.production_part_claim_seed import login


def tablet_page_html(client, who, url: str) -> str:
    login(client, who)
    set_cookies(client, TABLET)
    resp = client.get(url)
    assert resp.status_code == 200, resp.status_code
    return resp.get_data(as_text=True)


def pending_items(client, endpoint):
    res = client.get(endpoint)
    assert res.status_code == 200, res.get_data(as_text=True)
    body = res.get_json()
    assert body["success"] is True
    assert body["error"] is None
    return body["data"]["items"]


def dashboard_grid_html(client, user, stage_label: str) -> str:
    with client.session_transaction() as sess:
        sess["user_id"] = user.id
        sess["username"] = user.username
        sess["role"] = user.role
    resp = client.get("/erp/dashboard", query_string={"stage": stage_label})
    assert resp.status_code == 200
    return resp.get_data(as_text=True)
