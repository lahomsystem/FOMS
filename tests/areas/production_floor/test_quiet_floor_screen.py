"""공장 화면 값(내 공정 탭의 판 머리 · 아침 칩 · 영어 날짜 띠)의 드문 갈래를 새 코드와 옛 코드에 같이 넣어 견준다."""
from __future__ import annotations

import datetime
from types import SimpleNamespace
from typing import Any

import pytest

from db import db_session
from foms.areas.production_floor.routes import home_flow as new_flow
from foms.areas.production_floor.service import lang_date as new_date
from foms.areas.production_floor.service import part_screen as new_screen
from foms.services.production import lang_date as old_date
from foms.services.production import part_screen as old_screen
from foms.services.production.ship_dates import PANE_NONE
from foms.web.production import home_flow as old_flow
from models import User
from tests.support.production_part_claim_seed import make_user

TODAY = datetime.date(2027, 3, 10)


@pytest.mark.parametrize("account, query", [
    ({"production_parts": ["edge", "assemble"]}, "part=edge"),
    ({"production_part": "edge"}, "part=edge"),
    ({"production_parts": ["cut", "inspect"]}, ""),
    ({"team": "SALES"}, ""),
    ({"is_active": False}, ""),
])
@pytest.mark.parametrize("tab", ["mine", "crew"])
def test_flow_tab_head_matches_old_code(account: dict[str, Any], query: str, tab: str, app) -> None:
    user_id = make_user("홍길동").id
    stored = db_session.get(User, user_id)
    for column, value in account.items():
        setattr(stored, column, value)
    db_session.commit()
    answers = []
    for module in (old_flow, new_flow):
        with app.test_request_context(f"/erp/production?{query}"):
            user = db_session.get(User, user_id)
            answers.append(module.flow_tab(db_session, user, tab, [], [], TODAY))
    assert answers[1] == answers[0]


@pytest.mark.parametrize("claim", [
    SimpleNamespace(order_id=99, drawing_key="a/d0.png", part="cut"),
    SimpleNamespace(order_id=1, drawing_key="gone.png", part="cut"),
])
def test_morning_chip_ignores_stale_claims_like_old_code(claim: SimpleNamespace, monkeypatch) -> None:
    rows = [{"id": 1, "home_view": "prod"}]
    answers = []
    for module in (old_screen, new_screen):
        monkeypatch.setattr(module, "my_old_claims", lambda *a, **k: [claim])
        answers.append(module.morning_chip(db_session, SimpleNamespace(id=5), "cut", rows, TODAY))
    assert answers == [None, None]


@pytest.mark.parametrize("key", [PANE_NONE, "2027-03-11"])
def test_english_day_strip_with_note_matches_old_code(key: str) -> None:
    buckets = []
    for module in (old_date, new_date):
        bucket = {"key": key, "hidden": 2, "note": "안 보임", "ship": 3, "load": 1, "sep": 0, "wait_head": {"text": "x"}}
        module.localize_bucket(bucket, TODAY)
        buckets.append(bucket)
    assert buckets[1] == buckets[0]
