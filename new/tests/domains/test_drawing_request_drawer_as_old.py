"""서랍 AS 칸 — 차수 기록이 없는 옛 AS 알림은 [확인]으로 치운다(사장님 12-23 "확인 하면 없어지게 해")."""
from __future__ import annotations

import pytest

from tests.domains.test_drawing_request_drawer_api import _note, on, people  # noqa: F401 — on · people 은 픽스처
from tests.domains.test_drawing_request_drawer_as import REQ, _as_order, _rows
from tests.domains.test_drawing_request_drawer_dismiss import _dismiss
from tests.domains.test_drawing_request_drawer_screen import JS, TODAY, _it, needs_node
from tests.support.js_source_helpers import node_eval


@pytest.mark.parametrize("who", ["me", "admin"])
def test_note_without_round_can_be_confirmed_away(client, on, people, who):
    user = getattr(people, who)
    nid = _note(people.me.id, _as_order(), REQ, 0, people.sales)
    assert nid in _rows(client, user)
    assert _dismiss(client, user, [nid]).status_code == 200
    assert nid not in _rows(client, user)
    if who == "admin":  # 관리자가 눌러도 받은 사람 목록에는 그대로(거꾸로 받은 사람이 모두 치우면 관리자 목록에서도 빠진다)
        assert nid in _rows(client, people.me)


@needs_node
def test_confirm_button_on_old_note_but_not_on_unfinished_round():
    rows = [_it(i, src="as", status=st, visit="", as_box=False, sent_at="") for i, st in ((1, "new"), (2, "seen"), (3, "open"))]
    html = node_eval(JS, f"v.listHtml(data, {{src:'all',unseen:false,open:false,mine:false}}, '{TODAY}')", rows)
    assert 'data-dwrd-dismiss="1"' in html and 'data-dwrd-dismiss="2"' in html and 'data-dwrd-dismiss="3"' not in html
