"""사용자 관리(/admin/users) — 쓰는 계정만, 팀마다 묶어서 보여 준다(2026-12-09 사장님 요청)."""

from __future__ import annotations

import re

import pytest
from werkzeug.security import generate_password_hash

from db import db_session
from models import User
from tests.support.session_login import login_by_user_id as _login


def _make(username, *, team=None, active=True, role="STAFF"):
    user = User(username=username, password=generate_password_hash("Abcdef12"), role=role, team=team,
                name=f"{username}-nm", is_active=active)
    db_session.add(user)
    db_session.commit()
    return user.id


@pytest.fixture
def html(client):
    admin_id = _make("ulg-admin", role="ADMIN", team="SALES")
    _make("ulg-prod1", team="PRODUCTION")
    _make("ulg-prod2", team="PRODUCTION")
    _make("ulg-none", team=None)
    _make("ulg-gone", team="PRODUCTION", active=False)
    _login(client, admin_id)
    resp = client.get("/admin/users")
    assert resp.status_code == 200
    return resp.get_data(as_text=True)


def test_inactive_account_hidden(html):
    assert "ulg-prod1" in html and "ulg-gone" not in html


def test_team_header_rows_in_team_order_with_counts(html):
    heads = re.findall(r'erp-userlist-teamhead">\s*<th[^>]*>([^<]+)(?:<a[^>]*>[^<]*</a>\s*)?</th>', html)
    heads = [h.strip() for h in heads]
    assert "영업팀 · 1명" in heads and "생산팀 · 2명" in heads and heads[-1] == "팀 없음 · 1명"
    assert heads.index("영업팀 · 1명") < heads.index("생산팀 · 2명")
    assert "도면팀" not in " ".join(heads)
