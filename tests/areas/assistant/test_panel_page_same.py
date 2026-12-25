"""상담 AI 관리 화면의 옛 템플릿과 새 템플릿을 같은 자료로 그려, 스크립트 주소 말고는 글자까지 같은지 본다."""

from __future__ import annotations

import copy
import datetime
import importlib
import re
from typing import Any

import pytest
from flask import render_template

from db import db_session
from foms.areas.assistant.routes import panel_page
from foms.services.cs_agent import brain_spend, loop, turns
from foms.services.cs_agent.panel import panel_state
from foms.services.datetime_kst import now_kst, now_utc_naive
from models import SideEffectWorkerHeartbeat, User

AREA_ENV = "FOMS_NEW_AREAS"
PAGE = "/admin/cs-agent"
NOW = datetime.datetime(2026, 1, 5, 9, 30, tzinfo=now_kst().tzinfo)
OLD, NEW = "admin/cs_agent.html", "assistant/panel.html"
#: 두 쪽이 싣는 스크립트 한 줄. 내용에 따라 달라지는 뒤쪽 번호는 보지 않는다.
SCRIPTS = {
    OLD: r'<script src="/static/js/admin/cs-agent-panel\.js(\?v=\w+)?" defer></script>',
    NEW: r'<script src="/static/dist/assistant-panel\.js(\?v=\w+)?" defer></script>',
}
MARKUP = "<b>\"합성\" & '글'</b>"


def field(name: str, kind: str, **changes: Any) -> dict[str, Any]:
    """설정 칸 하나."""
    return {"name": name, "kind": kind, "label": f"칸 {name}", "group": "가", "locked": False, "help": "", "unit": "", "low": 0,
            "high": 9, "choices": [], "default": 1, "default_label": "처음", "value": 1, **changes}


NUMBERS = [{"value": 1, "label": "하나"}, {"value": 2, "label": MARKUP}]
WORDS = [{"value": "a", "label": "에이"}, {"value": "b", "label": "비"}]
FIELDS = [
    field("number_choice", "choice", choices=NUMBERS, value=2),
    field("word_choice", "choice", choices=WORDS, default="a", value="b", help=MARKUP),
    field("on", "bool", value=True),
    field("off", "bool", value=False, locked=True),
    field("daily_cap_usd_panel", "money", value=None, high=50),
    field("other_money", "money", value="1.50", high=7, group="나"),
    field("count", "int", value=3, unit="개", help="도움말", group="나"),
    field("later", "int", locked=True, group="다"),
    field("later_choice", "choice", choices=WORDS, default="a", value="a", locked=True, group="다"),
]
TURNS = {"total": 7, "by_state": {"posted": 3, "모르는 상태": 4},
         "by_code": [{"state": "failed", "code": "timeout", "count": 2}, {"state": "처음 보는 것", "code": None, "count": 1}]}
IMAGES = {"sent": 3, "cost_usd": "0.0120", "avg_latency_ms": 840, "by_state": {"ok": 2, "failed": 1},
          "by_skip": {"too_big": 1, "face": 2}, "personal": {"phone": 1, "address": 1}}
CHANGES = [{"at": None if number == 3 else f"01-05 09:{number:02}", "who": f"합성 직원 {number}", "what": MARKUP,
            "detail": f"값 {number}", "version": number} for number in range(20)]
BRANDS = [{"brand": "가 브랜드", "turns": 2, "rows": [("초안 뜸", "28초"), (MARKUP, "—")]}, {"brand": "나 브랜드", "turns": 0, "rows": []}]
CHANGED = {"at": "01-05 09:00", "by": "합성 관리자", "source": "panel"}
OUTSIDE = {"at": "01-05 09:00", "by": None, "source": "outside"}

#: 이름 → 빈 화면에서 바꿀 칸("바깥.안" 꼴).
CASES: dict[str, dict[str, Any]] = {
    "아무것도 없음": {},
    "기록 많음": {"records.turns": TURNS, "records.images": IMAGES, "changes": CHANGES, "records.metrics.brands": BRANDS,
              "records.report": {"title": MARKUP, "at": "01-05 08:30"}, "records.push": {"staff": 5, "subscribed": 2}},
    "하트비트 정상": {"records.heartbeat": {"at": "01-05 09:29", "age_minutes": 1, "stale": False, "outcome": "ok", "last_success": "01-05 09:29"}},
    "하트비트 늦음": {"records.heartbeat": {"at": "01-04 09:29", "age_minutes": 1441, "stale": True, "outcome": "처음 보는 결과", "last_success": None}},
    "하트비트에 결과 없음": {"records.heartbeat": {"at": "01-05 09:29", "age_minutes": 1, "stale": False, "outcome": None, "last_success": None}},
    "돈 기록이 틀림": {"records.spend.problem": "bad_value"},
    "지표와 그림을 못 셈": {"records.metrics.error": True, "records.images.error": True},
    "멈춤": {"switch.loop": "off", "switch.loop_changed": CHANGED},
    "화면 밖에서 멈춤": {"switch.loop": "off", "switch.loop_changed": OUTSIDE},
    "안전장치가 초안을 내림": {"switch.draft": "store", "switch.draft_changed": OUTSIDE, "switch.draft_reason": "memo_public"},
    "까닭이 관리 화면": {"switch.draft": "memo", "switch.draft_changed": OUTSIDE, "switch.draft_reason": "admin_panel"},
    "초안을 화면에서 바꿈": {"switch.draft": "learn", "switch.draft_changed": CHANGED, "switch.draft_reason": "admin_panel"},
    "모르는 초안 값": {"switch.draft": "처음 보는 값"},
    "계산기 확인함": {"quote_check": {"changed": "01-01", "checked": "01-02", "checked_by": MARKUP, "confirmed": "2026-01-02",
                                "fresh_days": 14, "needs_check": False, "pending": False, "seed": False}},
    "계산기 값이 바뀜": {"quote_check.pending": True, "quote_check.seed": False},
    "계산기 제품 설정 없음": {"quote_check.pending": False, "quote_check.seed": True},
    "서버 상한 있음": {"caps": {"effective": "3", "panel": "3", "worker": "7", "worker_seen": "01-05 09:29", "worker_state": "ok"}},
    "화면 상한 비움": {"caps": {"effective": "7", "panel": None, "worker": "7", "worker_seen": None, "worker_state": "ok"}},
    "서버 상한 틀림": {"caps": {"effective": None, "panel": "3", "worker": None, "worker_seen": "01-05 09:29", "worker_state": "missing"}},
    "설정 칸 갈래마다": {"settings.fields": FIELDS, "settings.version": 4},
    "설정 칸 갈래마다 · 서버 상한": {"settings.fields": FIELDS, "caps.worker": "0"},
    "처음 값으로 돌아간 칸": {"settings.fallback_fields": ["count", MARKUP]},
    "설정 칸 없음": {"settings.fields": []},
}


def changed(state: dict[str, Any], changes: dict[str, Any]) -> dict[str, Any]:
    """자료를 베껴 그 칸만 바꾼다."""
    state = copy.deepcopy(state)
    for path, value in changes.items():
        *folders, last = path.split(".")
        box = state
        for name in folders:
            box = box[name]
        box[last] = value
    return state


def without_script(html: str, template: str) -> str:
    """스크립트 줄이 꼭 하나인지 보고 같은 글로 바꾼다. 요청마다 새로 만드는 열쇠도 지운다."""
    html, count = re.subn(SCRIPTS[template], "<스크립트>", html)
    assert count == 1, template
    return re.sub(r'(name="csrf-token" content="|nonce=")[^"]*"', r'\1"', html)


@pytest.mark.parametrize("changes", CASES.values(), ids=CASES)
def test_the_templates_draw_the_same_page(app, changes):
    """갈래마다 두 템플릿이 그린 글이 같고, 빈 화면이 아닌 갈래는 정말 다른 화면을 그린다."""
    with app.test_request_context(PAGE):
        # 계산기 칸은 앞서 돈 시험이 남긴 설정에 따라 달라진다. 처음 값을 여기서 정한다.
        empty = changed(panel_state(db_session, now=NOW), {"quote_check.pending": False, "quote_check.seed": False})
        state = changed(empty, changes)

        def draw(template: str, data: dict[str, Any]) -> str:
            return without_script(render_template(template, state=data, state_labels=panel_page.STATE_LABELS,
                                                  outcome_labels=panel_page.OUTCOME_LABELS), template)

        assert draw(NEW, state) == draw(OLD, state)
        assert (draw(NEW, state) == draw(NEW, empty)) is (not changes)


@pytest.fixture
def visit(client, monkeypatch):
    """스위치를 옛 쪽 · 새 쪽으로 두고 관리 화면을 연다. 시각은 두 쪽이 같다."""
    for module in ("foms.web.admin.cs_agent", panel_page.__name__):
        monkeypatch.setattr(importlib.import_module(module), "now_kst", lambda: NOW)

    def open_page(template: str):
        monkeypatch.setenv(AREA_ENV, "assistant" if template == NEW else "")
        db_session.expire_all()
        return client.get(PAGE)

    return open_page


def sign_in(client, role: str) -> None:
    person = User(username=f"panel-{role.lower()}", password="x", role=role, team="CS", name="합성 직원", is_active=True)
    db_session.add(person)
    db_session.commit()
    with client.session_transaction() as session:
        session["user_id"] = person.id


@pytest.mark.parametrize("on", [True, False])
@pytest.mark.parametrize("draft", ["off", "learn", "store", "memo"])
def test_an_admin_sees_the_same_page_for_every_switch(client, visit, on, draft):
    """DB 에 든 스위치를 읽어 그린 화면이 주소에서도 같다."""
    sign_in(client, "ADMIN")
    loop.set_switch(db_session, on=on)
    turns.set_draft_mode(db_session, draft, reason="admin_panel", now=NOW)
    db_session.merge(SideEffectWorkerHeartbeat(worker_kind="CS_LOOP", last_heartbeat_at=now_utc_naive(),
                                               metadata_json={"outcome": "ok", brain_spend.HEARTBEAT_CAP_KEY: "7"}))
    db_session.commit()
    old, new = (visit(template) for template in (OLD, NEW))
    assert (old.status_code, old.content_type) == (new.status_code, new.content_type) == (200, "text/html; charset=utf-8")
    page = without_script(new.get_data(as_text=True), NEW)
    assert page == without_script(old.get_data(as_text=True), OLD)
    assert f'data-cs-draft-state="{draft}"' in page and f'data-cs-loop-state="{"on" if on else "off"}"' in page


@pytest.mark.parametrize("role", [None, "MANAGER", "STAFF", "VIEWER"])
def test_everyone_else_is_turned_away_the_same_way(client, visit, role):
    """로그인하지 않은 사람과 관리자가 아닌 사람은 같은 자리로 돌려보내고 같은 안내를 남긴다."""
    seen = {}
    for template in (OLD, NEW):
        with client.session_transaction() as session:
            session.clear()
        if role:
            db_session.query(User).delete()
            sign_in(client, role)
        response = visit(template)
        with client.session_transaction() as session:
            notices = session.get("_flashes")
        seen[template] = response.status_code, response.headers.get("Location"), response.get_data(), notices
    assert seen[OLD] == seen[NEW]
    assert seen[NEW][0] != 200 and b"data-cs-agent-panel" not in seen[NEW][2]
