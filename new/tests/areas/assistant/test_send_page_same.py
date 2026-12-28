"""상담 AI 보내기 · 수정하기 화면의 옛 템플릿과 새 템플릿을 같은 자료로 그려, 스크립트 줄 말고는 글자까지 같은지 본다."""

from __future__ import annotations

import importlib
import re
from types import SimpleNamespace
from typing import Any

import pytest
import requests
from flask import render_template

from db import db_session
from models import CsAgentTurn
from tests.domains.test_cs_drafting import channel  # noqa: F401 — fixture
from tests.domains.test_cs_edit_detail import detail_on
from tests.domains.test_cs_send import posted, ready, switches, user  # noqa: F401 — ready 는 fixture
from tests.support.cs_agent_fakes import keys  # noqa: F401 — fixture
from tests.support.frame_paths import with_old_tags

AREA_ENV = "FOMS_NEW_AREAS"
OLD, NEW = "cs/cs_agent_send.html", "assistant/send.html"
VERSION = r'(\?v=\w+)?" defer></script>'
#: 두 쪽이 싣는 스크립트. 옛 화면은 둘을 차례로 싣고 새 화면은 하나로 묶어 싣는다. 내용에 따라 달라지는 뒤쪽 번호는 보지 않는다.
SCRIPTS = {
    OLD: rf'<script src="/static/js/cs-agent/send-screen\.js{VERSION}\s*<script src="/static/js/cs-agent/edit-detail\.js{VERSION}',
    NEW: rf'<script src="/static/dist/assistant-send\.js{VERSION}',
}
MARKUP = "<b>\"합성\" & '글'</b>\n둘째 줄"
DETAIL = {"photos": False, "max_detail": 1000, "max_photos": 5, "max_photo_bytes": 5242880}
VIEW: dict[str, Any] = {
    "turn_id": 7, "desk_url": "https://desk.example/7?a=1&b=2", "status": {"memo_id": "m-1"}, "blocked": None, "draft": "합성 초안",
    "fresh_note": None, "token": "t-1", "checking": False, "edit_reasons": [("tone", "말투"), ("etc", MARKUP)], "rewrite_left": 3,
    "max_text": 900, "max_note": 200, "detail": None,
}
#: 이름 → 여느 화면에서 바꿀 칸.
CASES: dict[str, dict[str, Any]] = {
    "여느 초안": {},
    "꺾쇠가 든 초안": {"draft": MARKUP},
    "초안을 못 찾음": {"draft": None},
    "손님이 더 씀": {"fresh_note": MARKUP},
    "막힌 초안": {"blocked": MARKUP, "token": None, "draft": None},
    "보냈는지 확인하는 중": {"blocked": "보냈는지 확인하고 있어요", "checking": True},
    "막혔는데 자세한 칸이 있음": {"blocked": "꺼져 있어요", "detail": DETAIL},
    "메모 번호가 없음": {"status": {"memo_id": None}},
    "다시 쓰기를 다 씀": {"rewrite_left": 0},
    "까닭 목록이 빔": {"edit_reasons": []},
    "자세한 이유만": {"detail": DETAIL},
    "사진까지": {"detail": {**DETAIL, "photos": True, "max_photos": 3}},
}


def without_script(html: str, template: str) -> str:
    """스크립트 자리가 꼭 하나인지 보고 같은 글로 바꾼다. 요청마다 새로 만드는 열쇠도 지운다.

    새 공용 틀을 켜면 바탕 CSS 를 묶어 싣는다. 묶음은 대신하는 옛 파일 줄로 펼쳐 차례까지 견주고, 그 줄의 들여쓰기만 보지 않는다.
    """
    html = re.sub(r'(?m)^ +(?=<link rel="stylesheet")', "", with_old_tags(html))
    html, count = re.subn(SCRIPTS[template], "<스크립트>", html)
    assert count == 1, template
    return re.sub(r'(name="csrf-token" content="|nonce="|data-token=")[^"]*"', r'\1"', html)


@pytest.mark.parametrize("hint", [None, "uc-1", "a&b"])
@pytest.mark.parametrize("mode", ["send", "edit"])
@pytest.mark.parametrize("changes", CASES.values(), ids=CASES)
def test_the_templates_draw_the_same_page(app, changes, mode, hint):
    """갈래마다 두 템플릿이 그린 글이 같다."""
    with app.test_request_context("/"):
        old, new = (without_script(render_template(name, view={**VIEW, **changes}, mode=mode, denied=False, chat_hint=hint), name)
                    for name in (OLD, NEW))
    assert new == old
    assert f'data-mode="{mode}"' in new


@pytest.fixture
def visit(client, monkeypatch, ready):  # noqa: F811 — fixture 를 받는다
    """스위치를 옛 쪽 · 새 쪽으로 두고 화면을 연다. 상담 읽기는 가짜 채널톡으로 간다."""
    for module in ("foms.services.cs_agent.edit_detail", "foms.areas.assistant.service.edit.detail"):
        monkeypatch.setattr(importlib.import_module(module), "get_storage", lambda: SimpleNamespace(storage_type="r2"))
    monkeypatch.setattr(requests, "get", ready)
    monkeypatch.setattr(requests.Session, "request", lambda *_a, **_k: pytest.fail("바깥으로 요청을 보내려 했다"))

    def both(path: str) -> tuple[int, str]:
        seen = []
        for template, areas in ((OLD, ""), (NEW, "assistant")):
            monkeypatch.setenv(AREA_ENV, areas)
            db_session.expire_all()
            response = client.get(path)
            page = response.get_data(as_text=True)
            kept = [response.headers.get(name) for name in ("Content-Type", "Cache-Control", "Referrer-Policy", "X-Robots-Tag", "Location")]
            seen.append((response.status_code, kept, without_script(page, template) if "cs-send-body" in page else page))
        assert seen[0] == seen[1]
        return seen[1][0], seen[1][2]

    return both


def sign_in(client, role: str = "STAFF", team: str | None = "CS") -> None:
    row = user(role=role, team=team, name="send-page")
    with client.session_transaction() as session:
        session["user_id"] = row.id


def leave_off(_turn: int) -> None:
    """차례를 그대로 둔다."""


def mark(**changes: Any):
    """차례 줄의 칸을 바꾼다."""
    def change(turn: int) -> None:
        row = db_session.get(CsAgentTurn, turn)
        for name, value in changes.items():
            setattr(row, name, value)
        db_session.commit()
    return change


#: 이름 → (차례를 만든 뒤 할 일, 보내기 화면에 있어야 할 글, 수정하기 화면에 있어야 할 글).
STATES = {
    "보낼 수 있음": (leave_off, "data-cs-send-draft", "data-cs-send-text"),
    "이미 보냄": (mark(send_state="sent"), "손님께 보냈어요", "손님께 보냈어요"),
    "보냈는지 확인하는 중": (mark(send_state="sending"), 'data-checking="1"', 'data-checking="1"'),
    "버림": (mark(outcome="discarded"), "버린 초안이에요", "버린 초안이에요"),
    "보내기 스위치가 꺼져 막힘": (lambda _turn: switches(buttons=False), "alert-warning", "alert-warning"),
    "자세한 이유와 사진": (lambda _turn: detail_on(), "data-cs-send-draft", "data-cs-detail-file"),
}


@pytest.mark.parametrize("mode", ["send", "edit"])
@pytest.mark.parametrize("state", STATES.values(), ids=STATES)
def test_the_address_shows_the_same_page_for_every_state(client, visit, ready, state, mode):  # noqa: F811 — fixture
    """DB 에 든 차례를 읽어 그린 화면이 주소에서도 같다."""
    prepare, *needles = state
    turn = posted(ready)
    prepare(turn)
    sign_in(client)
    status, page = visit(f"/cs-agent/turns/{turn}/{mode}?c=uc-1")
    assert status == 200
    assert needles[mode == "edit"] in page
    assert "<스크립트>" in page


@pytest.mark.parametrize("mode", ["send", "edit"])
def test_a_wrong_link_is_not_found_and_other_teams_are_refused(client, visit, ready, mode):  # noqa: F811 — fixture
    """상담 번호(c)가 없거나 다르면, 없는 차례면 404. 다른 팀은 403 화면을 보고, 로그인하지 않은 사람은 로그인으로 간다."""
    turn = posted(ready)
    path = f"/cs-agent/turns/{turn}/{mode}"
    assert visit(f"{path}?c=uc-1")[0] == 302
    sign_in(client)
    assert [visit(end)[0] for end in (path, f"{path}?c=other", f"/cs-agent/turns/{turn + 999}/{mode}?c=uc-1")] == [404, 404, 404]
    sign_in(client, "MANAGER", "DRAWING")
    status, page = visit(f"{path}?c=uc-1")
    assert status == 403 and "이 화면은 상담 직원 · 관리자만 쓸 수 있어요." in page
    assert "data-cs-send " not in page and "<스크립트>" in page
