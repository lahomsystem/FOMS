"""재단 '기본'과 작업이 한 장에 같이 있는 규칙(사장님 2026-12-23) — ``POST /api/production/part-marks``.

기본 도면에도 재단할 조립장 · 커스텀장이 있어, 한 사람이 [기본]을 누른 장에 다른 사람이 [재단 같이 작업]을 누르고, 거꾸로 작업 중인
장에 [기본]도 누른다. 되돌리면 실패: 기본인 장 같이 작업을 409 로 거절 · 작업 취소가 기본까지 지움 · 조립 '조립 없음'에도 허용 ·
검수 완료 장을 다시 미완료로 돌림. 이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import pytest

from tests.support.production_factory_seed import HOME_NONE, PART_NONE
from tests.support.production_part_claim_seed import HOME_MINE, finish, login, make_order, make_user, mark, row
from tests.support.production_roles import rest_after
from tests.support.subprocess_helpers import run_multi_holder_node_check as _node
from tests.support.web_page_helpers import tablet_page_html


def _state(oid: int, key: str, part: str = "cut") -> tuple:
    r = row(oid, key, part)
    return r.state, r.basic_by_name, [m["name"] for m in (r.holders or [])]


def _basic_then_join(client):
    order = make_order(1)
    lee, kim = make_user("이시영", part="cut"), make_user("김재단", part="cut")
    login(client, lee)
    assert mark(client, order, 0, "cut", "basic", "none").status_code == 200
    login(client, kim)
    res = mark(client, order, 0, "cut", "join", "basic")
    assert res.status_code == 200, res.get_json()
    return order, lee, kim


def test_join_on_basic_keeps_basic_and_release_returns_to_basic(client):
    order, _, _ = _basic_then_join(client)
    assert _state(order.id, order.keys[0]) == ("NEED", "이시영", ["김재단"])
    assert mark(client, order, 0, "cut", "release", "need").status_code == 200
    saved = row(order.id, order.keys[0], "cut")
    assert (saved.state, saved.done_by_name) == ("BASIC", "이시영")  # 끝낸 사람은 취소한 사람이 아니라 기본 누른 사람


def test_done_keeps_basic_name(client):
    order, _, _ = _basic_then_join(client)
    assert mark(client, order, 0, "cut", "done", "need").status_code == 200
    assert _state(order.id, order.keys[0]) == ("DONE", "이시영", ["김재단"])


def test_basic_on_working_sheet_keeps_worker_and_second_basic_is_refused(client):
    order = make_order(1)
    lee, kim, choi = (make_user(n, part="cut") for n in ("이시영", "김재단", "최재단"))
    login(client, kim)
    assert mark(client, order, 0, "cut", "take", "none").status_code == 200
    login(client, lee)
    assert mark(client, order, 0, "cut", "basic", "need").status_code == 200
    assert _state(order.id, order.keys[0]) == ("NEED", "이시영", ["김재단"])
    login(client, choi)
    late = mark(client, order, 0, "cut", "basic", "need")
    assert late.status_code == 409 and "이시영이 먼저 기본으로 했어요" in str(late.get_json())


def test_basic_undo_still_clears_when_nobody_works(client):
    order = make_order(1)
    login(client, make_user("이시영", part="cut"))
    assert mark(client, order, 0, "cut", "basic", "none").status_code == 200
    assert mark(client, order, 0, "cut", "undo", "basic").status_code == 200
    saved = row(order.id, order.keys[0], "cut")
    assert saved is None or (saved.state, saved.basic_by_name) == ("NONE", None)


def test_assemble_none_does_not_mix_with_work(client):
    order = make_order(1)
    lee, kim = make_user("이조립", part="assemble"), make_user("김조립", part="assemble")
    login(client, lee)
    assert mark(client, order, 0, "assemble", "basic", "none").status_code == 200
    login(client, kim)
    assert mark(client, order, 0, "assemble", "join", "basic").status_code in (400, 409)
    assert _state(order.id, order.keys[0], "assemble")[0] == "BASIC"


def test_join_is_refused_after_inspect_done(client):
    order = make_order(1)
    login(client, make_user("이시영", part="cut"))
    assert mark(client, order, 0, "cut", "basic", "none").status_code == 200
    login(client, make_user("박반장", lead=True))
    for part in rest_after("cut"):  # 엣지는 보기만
        res = finish(client, order, 0, part)
        assert res.status_code == 200, (part, res.get_json())
    login(client, make_user("김재단", part="cut"))
    res = mark(client, order, 0, "cut", "join", "basic")
    assert res.status_code == 409 and "검수" in str(res.get_json())
    assert _state(order.id, order.keys[0])[0] == "BASIC"


# --------------------------------------------------------------------------- #
# 화면 — 시안(2026-12-23)과 같은 '기본' 표시
# --------------------------------------------------------------------------- #
@pytest.fixture
def cohort(monkeypatch):
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", "all")


def _card(html: str, key: str) -> str:
    start = html.index(f'data-key="{key}"')
    return html[html.rindex("<article", 0, start):html.index("</article>", start)]


def _screen_seed(client):
    """재단 도면 4장: 0 = 기본(이시영) + 김재단 작업 중, 1 = 기본(이시영) + 김재단 완료, 2 = 기본만, 3 = 김재단 작업만."""
    order = make_order(4)
    lee, kim, lead = make_user("이시영", part="cut"), make_user("김재단", part="cut"), make_user("박반장", lead=True)
    for who, j, act, seen in ((lee, 0, "basic", "none"), (lee, 1, "basic", "none"), (lee, 2, "basic", "none"),
                              (kim, 0, "join", "basic"), (kim, 1, "join", "basic"), (kim, 1, "done", "need"), (kim, 3, "take", "none")):
        login(client, who)
        assert mark(client, order, j, "cut", act, seen).status_code == 200, (j, act)
    return order, lee, kim, lead


def test_lead_card_names_basic_beside_worker_and_js_matches(client, cohort, tmp_path):
    order, lee, kim, lead = _screen_seed(client)
    html = tablet_page_html(client, lead, HOME_NONE + "&tab=parts&part=cut")
    assert "<small>기본 이시영</small>" in _card(html, order.keys[0])
    assert "기본 이시영" not in _card(html, order.keys[3])  # 대조군 — 기본이 없는 장
    for who, url in ((lead, HOME_NONE + "&tab=parts&part=cut"), (lee, PART_NONE), (kim, PART_NONE), (kim, HOME_MINE)):
        page = tmp_path / f"b{who.id}.html"
        page.write_text(tablet_page_html(client, who, url), encoding="utf-8")
        out = _node(page, {"steps": [{"do": "parity"}]})["out"][0]
        assert out["cards"] and out["diffs"] == [], (who.name, url, out["diffs"])


def test_release_window_says_it_returns_to_basic(client, cohort, tmp_path):
    order, _, kim, _ = _screen_seed(client)
    page = tmp_path / "kim.html"
    page.write_text(tablet_page_html(client, kim, HOME_MINE), encoding="utf-8")
    out = _node(page, {"steps": [{"do": "click", "key": order.keys[0], "act": "release"}, {"do": "close"},
                                 {"do": "click", "key": order.keys[3], "act": "release"}]})["out"]
    assert out[0]["modal"]["line"] == "담당 김재단 → 기본 · 이시영"
    assert out[2]["modal"]["line"] == "담당 김재단 → 미정"


def test_sheet_i_marked_basic_stays_in_my_done_tab(client, cohort):
    order, lee, kim, _ = _screen_seed(client)
    choi = make_user("최재단", part="cut")
    seen = {}
    for who in (lee, kim, choi):
        card = _card(tablet_page_html(client, who, PART_NONE), order.keys[1])
        seen[who.name] = 'data-in-done="1"' in card
    assert seen == {"이시영": True, "김재단": True, "최재단": False}


def test_done_sheet_uses_green_box_only_in_cut(client, cohort):
    """재단 완료 = 초록 상자 두 줄(사장님 2026-12-23 "목업대로 초록 상자"). 다른 파트는 글만(11-29)."""
    order, lee, _, _ = _screen_seed(client)
    card = _card(tablet_page_html(client, lee, PART_NONE), order.keys[1])
    assert "pp-donebox" in card and "김재단" in card and "기본 <span" in card
    joiner = make_user("정조립", part="assemble")
    login(client, joiner)
    assert mark(client, order, 1, "assemble", "take", "none").status_code == 200
    assert mark(client, order, 1, "assemble", "done", "need").status_code == 200
    other = make_user("오조립", part="assemble")
    page = tablet_page_html(client, other, PART_NONE.replace("part=cut", "part=assemble"))
    assert "정조립" in _card(page, order.keys[1]) and "pp-donebox" not in page
