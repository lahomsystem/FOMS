"""R3 '다시 시작' 카드 화면(사장님 2026-12-01 답 98 · 104) — 서버가 그린 진짜 '내 공정' 위에서 판 JS 를 Node 로 돌린다.

* 단추 하나 "도면이 바뀌었어요 — 다시 시작"(새 도면이 미정 = take · 남이 작업 중 = join). 누르면 지금 확인 창 그대로("재단 시작할까요?" ·
  "재단 같이 작업할까요?" — 새 창 글 없음) → 실행하면 [재단 시작]과 같은 몸이 가고 '내 공정'을 다시 받는다(12-02 답 195 — 옛 기록 닫기는
  표지 없이 서버가 한다, 몸 ``restart`` 표지 뺌).
* 30초 받아 오기로 새 도면이 남의 작업이 되면 JS(parts-crew.js render)가 서버와 같은 규칙으로 [다시 시작 = join]을 다시 그린다.
* 카드 꼴 그대로 — 새 그림 · 칩 · 요약 상자 없음, 단추 꺾기 규칙만 my-steps.css(인라인 스타일 없음 · 새 글자 크기 없음).

되돌리면 실패: 다시 그리면 [기본][재단 시작]으로 돌아감 · 날짜 판에도 다시 시작 단추.
이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import re
from pathlib import Path

from tests.support.asset_urls import asset_url_call
from tests.domains.test_production_flow_screen import _node
from tests.domains.test_production_restart_card_1201 import (  # noqa: F401  cohort = 준비물
    MINE,
    RESTART,
    _html,
    _press,
    _seed,
    _send,
    cohort,
)
from tests.support import production_words_work as work_words
from tests.support.drawing_fix_transfer_seed import key, make_order, quiet, team  # noqa: F401  quiet · team = 준비물
from tests.support.node_check_runners import run_node_check
from tests.support.production_open_home import HOME
from tests.support.production_part_claim_seed import login, make_user
from tests.support.production_roles import label

ROOT = Path(__file__).resolve().parents[2]
JS = ROOT / "static/js/production"
TPL = ROOT / "templates/production/partials"
CSS = ROOT / "static/css/contexts/production/my-steps.css"
REDRAW_CHECK = ROOT / "tests/support/production_multi_holder_node_checks.js"  # 서버가 그린 칸 ↔ JS 가 다시 그린 칸
SHOWN = RESTART.replace(chr(0xA0), " ")  # Node 시험 장치는 칸 글의 빈칸을 한 칸으로 줄인다


def _card(html: str, drawing_key: str) -> str:
    at = html.index(f'data-key="{drawing_key}"')
    return html[html.rindex("<article", 0, at):html.index("</article>", at)]


def test_restart_button_posts_a_plain_take_and_reloads_my_steps(client, cohort, quiet, team, tmp_path):
    oh = make_user("오재단", part="cut")
    oid = make_order(3, assignees=(team.drawer.id,))
    new = key(oid, "s1-v2")
    _press(client, oh, oid, key(oid, "s1"), "take", "none")
    _send(client, team, oid)
    html = _html(client, oh, MINE)
    card = _card(html, new)
    assert 'class="pp-card"' in card and "is-mine" not in card  # 카드 꼴 그대로(새 그림 · 칩 · 상자 없음)
    assert re.findall(r'data-pp-act="([a-z]+)"', card) == ["take"] and card.count("<button") == 2  # 크게 보기 + 단추 하나
    data = _press(client, oh, oid, new, "take", "none")
    after = _html(client, oh, MINE)
    res = _node(html, tmp_path, {"href": MINE, "posts": [{"success": True, "data": data}], "gets": [{"match": MINE, "html": after}],
                                 "steps": [{"do": "card", "key": new}, {"do": "click", "key": new, "act": "take"}, {"do": "run"}]})
    before = res["out"][0]["card"]
    assert before["acts"] == [["take", SHOWN]] and before["state"] == "none"
    assert res["out"][1]["modal"]["title"] == work_words.start_ask("cut") and res["out"][1]["modal"]["run"] == work_words.start("cut")  # 지금 창 글 그대로
    posted = [c["body"] for c in res["calls"] if c["method"] == "POST"]
    assert posted == [{"order_id": oid, "drawing_key": new, "part": "cut", "action": "take", "seen": "none", "seen_me": "none"}]
    shown = res["out"][2]["screen"]
    assert shown["cards"] == [new + "@cut"] and shown["status"].startswith(f"{label('cut')} 시작했어요") and res["left"] == []  # 화면을 다시 받음
    assert RESTART not in _card(after, new) and 'data-pp-act="release"' in _card(after, new)  # 보통 내 작업 칸


def test_sync_redraws_restart_as_join_when_someone_took_the_new_sheet(client, cohort, quiet, team, tmp_path):
    oh, kim = make_user("오재단", part="cut"), make_user("김재단", part="cut")
    oid = make_order(3, assignees=(team.drawer.id,))
    old, new = key(oid, "s1"), key(oid, "s1-v2")
    _press(client, oh, oid, old, "take", "none")
    _press(client, kim, oid, old, "join", "need")
    _send(client, team, oid)
    html = _html(client, kim, MINE)
    since = re.search(r'data-pp-since="([^"]+)"', html).group(1)
    _press(client, oh, oid, new, "take", "none")  # 오재단이 먼저 다시 시작
    login(client, kim)
    synced = client.get(f"/api/production/part-marks?order_ids={oid}&since={since}").get_json()
    res = _node(html, tmp_path, {"href": MINE, "gets": [{"match": "/api/production/part-marks?", "json": synced}],
                                 "steps": [{"do": "sync"}, {"do": "card", "key": new}, {"do": "click", "key": new, "act": "join"}]})
    card = res["out"][1]["card"]
    assert card["state"] == "need" and card["acts"] == [["join", SHOWN]]  # JS 다시 그리기 = 서버 규칙(남이 작업 중 → 같이 작업)
    assert res["out"][2]["modal"]["title"] == f"{label('cut')} 같이 작업할까요?"
    assert 'data-pp-act="join">' + RESTART in _html(client, kim, MINE)  # 서버가 다시 그려도 같은 단추


def test_restart_button_is_strong_like_start(client, cohort, quiet, team, tmp_path):
    """새 도면이 미정일 때도, 남이 먼저 작업 중일 때도 [다시 시작]은 [재단 시작]처럼 진한 남색이다. JS 가 다시 그려도 같다."""
    oh, kim, oid = _seed(client, team)
    new = key(oid, "s1-v2")
    page = tmp_path / "mine.html"
    for act in ("take", "join"):
        if act == "join":
            _press(client, kim, oid, new, "take", "none")
        html = _html(client, oh, MINE)
        (cls, got, text), = re.findall(r'<button\b[^>]*class="([^"]+)"[^>]*data-pp-act="([a-z]+)"[^>]*>(.*?)</button>', _card(html, new), re.S)
        assert (got, text) == (act, RESTART) and "foms-prod-home__btn--pri" in cls.split()
        page.write_text(html, encoding="utf-8")
        assert run_node_check(REDRAW_CHECK, page, [{"do": "parity"}])[0]["diffs"] == [], act


def test_date_board_has_no_restart_button_and_assets(client, cohort, quiet, team):
    """대조 · 계약: 날짜 판(파트 계정 도면 카드)에는 다시 시작 단추가 없다 · 단추 꺾기는 my-steps.css 한 줄 · JS 줄 상한 · 화면 파일 싣기."""
    oh = make_user("오재단", part="cut")
    oid = make_order(3, assignees=(team.drawer.id,))
    _press(client, oh, oid, key(oid, "s1"), "take", "none")
    _send(client, team, oid)
    board = _card(_html(client, oh, f"{HOME}?tab=parts"), key(oid, "s1-v2"))
    assert "data-pp-restart" not in board and RESTART not in board and 'data-pp-act="basic"' in board  # [기본][재단 시작] 그대로
    css = CSS.read_text(encoding="utf-8")
    assert ".fpf-mine .pp-restart { padding: 0 8px; white-space: normal; word-break: keep-all; line-height: 1.15; text-align: center; }" in css
    assert sum(".pp-restart" in line for line in css.splitlines()) == 1 and "font-size" not in css.split(".fpf-mine .pp-restart", 1)[1].split("}", 1)[0]
    crew = (JS / "foms-production-parts-crew.js").read_text(encoding="utf-8")
    parts = (JS / "foms-production-parts.js").read_text(encoding="utf-8")
    assert "attr(card, 'data-pp-restart')" in crew and "body.restart" not in parts and "fetch(" not in crew  # 표지 뺌(답 195)
    assert len(parts.splitlines()) <= 299 and len(crew.splitlines()) < 300
    scripts = (TPL / "home_scripts.html").read_text(encoding="utf-8")
    for name in ("parts-crew", "parts"):
        assert asset_url_call(f"js/production/foms-production-{name}.js") + '" defer' in scripts, name
    assert "my-steps.css') }}" in (TPL / "home_styles.html").read_text(encoding="utf-8")
    tpl = (TPL / "home_parts.html").read_text(encoding="utf-8")
    assert "style=" not in tpl.split("다시 시작 카드", 1)[1].split("{%- elif c.state == 'hand' -%}", 1)[0]
