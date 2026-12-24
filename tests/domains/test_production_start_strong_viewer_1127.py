"""생산 태블릿 두 가지 작은 고침(사장님 2026-11-27 질문 창 답).

일 1 "재단처럼 진하게": 조립 · 검수 계정 자기 판의 미정 칸 [<파트> 시작]이 재단 계정 [재단 시작]처럼 진한 남색
  (``foms-prod-home__btn--pri``). 반장 · 관리자 칸은 그대로 옅게(비평 C59 — 2026-11-28 흐름부터 미정 칸은 시작만, 바로 완료는 시작 창 안).
  서버(home_parts.html pp_act)와 JS(crew.render) 그림이 같은 클래스 — 크게 보기는 카드 단추를 복사하므로 따라 진해진다.
일 2 "둘 다 고치기" → "단추는 그대로, 글만 더하기"(사장님 11-27 두 번째 답, 지휘 마무리 고침): 완료된 도면의 카드에 완료 줄
  (글 + [<파트> 완료 취소])이 보이면 크게 보기에도 그 글("재단 완료 · 박재단", 카드 글 칸 그대로)을 단추 앞에 한 번. 단추 목록은 그대로.
  계정을 가르지 않는다. 자기 몫만 완료("재단 1/2 완료" — 이름 칸 둘째 줄에 이미 있음) · 카드가 완료 줄을 안 보여 줄 때(작업 중 칸) ·
  기본 · 남이 작업 중 · 미정 · 내 작업 · 남의 완료 글 칸은 지금 그대로.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from html import unescape
from pathlib import Path

import pytest

from foms.services.production.part_constants import BASIC_WORDS, WORK_PART_KEYS
from tests.domains.test_production_multi_holder_board import _act, _card, _node, _page, _post, cohort  # noqa: F401
from tests.support import production_css as css
from tests.support import production_words_work as work_words
from tests.support.production_factory_seed import HOME_NONE
from tests.support.production_part_claim_seed import HOME_MINE, login, make_order, make_user, mark
from tests.support.production_roles import BEFORE_LAST, label as part_label

ROOT = Path(__file__).resolve().parents[2]
JS = ROOT / "static/js/production"
VIEWER_CHECK = ROOT / "tests/support/production_viewer_zoom_node_checks.js"
PRI = "foms-prod-home__btn foms-prod-home__btn--pri"
LEAD_CUT = HOME_NONE + "&tab=parts&part=cut"
_BTN = re.compile(r'<button\b[^>]*?class="([^"]*)"[^>]*>(.*?)</button>', re.S)


def _plain(text: str) -> str:
    return unescape(text).replace("\xa0", " ")


def _buttons(html: str, drawing_key: str) -> list[tuple[str, bool]]:
    """그 장 카드의 아래 단추 → (단추 글, 진한 남색인가). 이름 칸 · [완료] 칸은 진해지는 일이 없어 목록에서 뺀다."""
    act = _act(_card(html, drawing_key))
    found = [(_plain(body), "foms-prod-home__btn--pri" in cls.split())
             for cls, body in _BTN.findall(act) if "foms-prod-home__btn" in cls.split()]
    assert act.count("btn--pri") == sum(strong for _, strong in found), act  # 그 밖의 칸은 진하지 않다
    return found


def _redraw_diffs(tmp_path, name: str, html: str) -> list:
    """서버가 그린 칸과 JS 가 다시 그린 칸의 다른 곳(클래스까지 본다)."""
    page = tmp_path / f"{name}.html"
    page.write_text(html, encoding="utf-8")
    return _node(page, {"posts": [], "steps": [{"do": "parity"}]})["out"][0]["diffs"]


def _press(client, who, order, j, action, seen, part="cut"):
    login(client, who)
    resp = mark(client, order, j, part, action, seen)
    assert resp.status_code == 200, resp.get_json()


# --------------------------------------------------------------------------- #
# 일 1 — [<파트> 시작] 진하게
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("part,label", (("inspect", part_label("inspect")),))  # 조립은 11-28 부터 재단 꼴([조립 없음][조립 시작]) · 엣지는 12-10 부터 보기만(단추 없음)
def test_part_account_start_is_strong_like_cut(client, cohort, part, label):
    order = make_order(2, steps_done=BEFORE_LAST if part == "inspect" else ())
    act = _act(_card(_page(client, make_user(f"가짜{label}", part=part)), order.keys[0]))
    assert f'<button type="button" class="{PRI} pp-act" data-pp-act="take">{label} 시작</button>' in act
    assert act.count("btn--pri") == 1  # 진한 단추는 한 칸에 하나


def test_edge_account_board_has_no_start_button(client, cohort):
    order = make_order(2)
    act = _act(_card(_page(client, make_user("가짜엣지", part="edge")), order.keys[0]))
    assert "<button" not in act and "시작" not in act  # 엣지는 보기만 — 맡기는 단추가 없다


def test_cut_account_and_lead_boards_are_unchanged(client, cohort):
    order = make_order(2)
    cut = _act(_card(_page(client, make_user("김재단", part="cut")), order.keys[0]))
    assert f'<button type="button" class="{PRI}" data-pp-act="take">{work_words.start("cut")}</button>' in cut  # 본보기 = 그대로
    lead = make_user("박반장", lead=True)
    for part in (p for p in WORK_PART_KEYS if p in BASIC_WORDS):  # 미정 칸이 [기본 꼴][시작]인 공정
        label = part_label(part)
        act = _act(_card(_page(client, lead, HOME_NONE + "&tab=parts&part=" + part), order.keys[0]))
        assert f'data-pp-act="take">{label} 시작</button>' in act and "btn--pri" not in act  # 반장 칸 [<파트> 시작]은 옅게 그대로
        assert 'data-pp-act="check"' not in act  # 11-28 흐름: 미정 칸에 [<파트> 완료] 없음(시작 창 안 바로 완료)
    edge = _act(_card(_page(client, lead, HOME_NONE + "&tab=parts&part=edge"), order.keys[0]))
    assert "<button" not in edge  # 엣지 판은 반장 칸에도 단추가 없다(보기만)
    admin = _act(_card(_page(client, make_user("관리", team="CS", role="ADMIN"), HOME_NONE + "&tab=parts&part=assemble"),
                       order.keys[0]))
    assert f'<button type="button" class="foms-prod-home__btn" data-pp-act="take">{work_words.start("assemble")}</button>' in admin and "btn--pri" not in admin  # 조립 = [조립 없음][조립 시작] 한 줄
    view = _act(_card(_page(client, make_user("상담", team="CS"), HOME_NONE + "&tab=parts&part=assemble"), order.keys[0]))
    assert "<button" not in view  # 보기만 = 단추 없음


def test_js_redraw_draws_the_same_strong_start(client, cohort, tmp_path):
    order = make_order(3, steps_done=BEFORE_LAST)
    me = make_user("박검수", part="inspect")
    page = tmp_path / "inspect.html"
    page.write_text(_page(client, me), encoding="utf-8")
    took = _post(client, me, {"order_id": order.id, "drawing_key": order.keys[0], "part": "inspect", "action": "take",
                              "seen": "none", "seen_me": "none"})
    assert took["success"] is True
    out = _node(page, {"posts": [took], "steps": [{"do": "parity"}, {"do": "card", "key": order.keys[1]}]})["out"]
    assert out[0]["cards"] == 3 and out[0]["diffs"] == []  # 서버 칸 = JS 가 다시 그린 칸
    assert out[1]["card"]["act"] == [{"tag": "button", "cls": PRI + " pp-act", "act": "take", "text": work_words.start("inspect"), "kids": []}]
    lead = tmp_path / "lead.html"
    lead.write_text(_page(client, make_user("박반장", lead=True), HOME_NONE + "&tab=parts&part=inspect"), encoding="utf-8")
    res = _node(lead, {"posts": [], "steps": [{"do": "parity"}, {"do": "card", "key": order.keys[1]}]})["out"]
    assert res[0]["diffs"] == []
    assert res[1]["card"]["act"] == [{"tag": "button", "cls": "foms-prod-home__btn pp-act", "act": "take", "text": work_words.start("inspect"), "kids": []}]  # 반장 = 옅게 · 시작만


def test_strong_button_by_person_and_card_state(client, cohort, tmp_path):
    """미정 · 남이 작업 중 · 기본인 장 · 내가 끝낸 장 · 내 작업 — 진한 단추는 파트 계정의 [시작]과 [같이 작업]뿐이다."""
    order = make_order(5)
    me, other = make_user("김재단", part="cut"), make_user("이재단", part="cut")
    for who, j, action, seen in ((other, 1, "take", "none"), (other, 2, "basic", "none"), (me, 3, "take", "none"),
                                 (me, 3, "done", "need"), (me, 4, "take", "none")):
        _press(client, who, order, j, action, seen)
    basic, take = (work_words.BASIC, False), work_words.start("cut")
    join, undone = _plain(work_words.join("cut")), (f"{work_words.done('cut')} 취소", False)
    lead_on_basic = [(f"{work_words.BASIC} 취소", False), ("같이 작업", False)]
    states = ("미정", "남이 작업 중", "기본인 장", "내가 끝낸 장", "내 작업")  # 도면 차례 그대로
    staff = {"미정": [basic, (take, True)], "남이 작업 중": [basic, (join, True)], "기본인 장": [(join, True)],
             "내가 끝낸 장": [undone], "내 작업": [(work_words.start_cancel("cut"), False)]}
    boss = {"미정": [basic, (take, False)], "남이 작업 중": [], "기본인 장": lead_on_basic, "내가 끝낸 장": [undone], "내 작업": []}
    nothing = dict.fromkeys(states, [])
    for who, url, want in ((me, None, staff), (make_user("박반장", lead=True), LEAD_CUT, boss),
                           (make_user("상담", team="CS"), LEAD_CUT, nothing)):
        html = _page(client, who, url) if url else _page(client, who)
        assert dict(zip(states, (_buttons(html, k) for k in order.keys))) == want, (who.name, url)
        if who.name != "상담":  # JS 가 다시 그려도 같은 진하기(보기만 판은 단추가 없다)
            assert _redraw_diffs(tmp_path, f"board{who.id}", html) == [], url
    pri = ".pp-vact .foms-prod-home__btn--pri"  # 크게 보기에서도 진한 단추는 재단 계정과 같은 너비
    assert css.value("parts.css", pri, "min-width") == "250px"


# --------------------------------------------------------------------------- #
# 일 2 — 완료된 도면 크게 보기 = 카드 완료 줄(글 + [완료 취소])
# --------------------------------------------------------------------------- #
def _viewer(html: str, tmp_path: Path, steps: list[dict]) -> list[dict]:
    page = tmp_path / "board.html"
    page.write_text(html, encoding="utf-8")
    node = shutil.which("node")
    assert node, "node must be on PATH for JS checks"
    proc = subprocess.run([node, str(VIEWER_CHECK), str(page), json.dumps({"steps": steps}, ensure_ascii=False)],
                          capture_output=True, text=True, encoding="utf-8", timeout=60, cwd=str(ROOT))
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout)["out"]


def _acts(snap: dict) -> list[tuple[str, str]]:
    """창 아래 줄 — (단추면 대신 누를 이름 · 글 칸이면 '', 글)."""
    return [(a["proxy"], a["text"]) for a in snap["acts"]]


def _seed(client):
    """도면 7장(재단): 0 = 박재단 완료, 1 = 오재단 완료, 2 = 박재단 기본, 3 = 박재단 작업 중, 4 = 미정,
    5 = 박반장 시작 → 박재단 같이 작업 → 박반장 자기 몫 완료("재단 1/2 완료"), 6 = 박재단 시작 → 오재단 같이 → 박재단 자기 몫 완료."""
    park, oh, lead = make_user("박재단", part="cut"), make_user("오재단", part="cut"), make_user("박반장", lead=True)
    order = make_order(7)
    _press(client, park, order, 0, "take", "none")
    _press(client, park, order, 0, "done", "need")
    _press(client, oh, order, 1, "take", "none")
    _press(client, oh, order, 1, "done", "need")
    _press(client, park, order, 2, "basic", "none")
    _press(client, park, order, 3, "take", "none")
    _press(client, lead, order, 5, "take", "none")
    _press(client, park, order, 5, "join", "need")
    _press(client, lead, order, 5, "done", "need")
    _press(client, park, order, 6, "take", "none")
    _press(client, oh, order, 6, "join", "need")
    _press(client, park, order, 6, "done", "need")
    return park, oh, lead, order


def test_lead_done_drawing_viewer_shows_card_done_line(client, cohort, tmp_path):
    park, _oh, lead, order = _seed(client)
    html = _page(client, lead, LEAD_CUT)
    card = _act(_card(html, order.keys[0]))
    assert f'<span class="fph-wi pp-act pp-st-done pp-not-done">{work_words.done("cut")} · 박재단</span>' in card  # 카드 글(원본)
    out = _viewer(html, tmp_path, [{"do": "open", "no": n} for n in (1, 2, 3, 4, 5, 6)])
    done = out[0]
    assert _acts(done) == [("", f"{work_words.done('cut')} · 박재단"), ("undo", f"{work_words.done('cut')} 취소")]
    assert done["acts"][0]["cls"] == "fph-wi pp-st-done"  # 카드 완료 줄 색 클래스 그대로(새 배지 없음)
    assert _acts(out[1]) == [("", f"{work_words.done('cut')} · 오재단"), ("undo", f"{work_words.done('cut')} 취소")]
    # (나) 자기 몫만 완료 — 고치기 전과 글자까지 같다(글 칸 안 붙음, 단추 셋 그대로)
    half = _acts(out[5])
    assert [p for p, _ in half] == ["held", "check", "undo"] and half[1:] == [("check", work_words.done("cut")), ("undo", f"{work_words.done('cut')} 취소")]
    assert half[0][1].count(f"{part_label('cut')} 1/2 완료") == 1  # 이름 칸 둘째 줄 한 번뿐
    # 그대로인 것 — 기본(완료 아님) · 남이 작업 중(다) · 미정(라)
    assert _acts(out[2]) == [("", "기본 · 박재단"), ("undo", "기본 취소"), ("join", "같이 작업")]  # 기본인 장에도 같이 작업(2026-12-23)
    assert [p for p, _ in _acts(out[3])] == ["held", "check"] and "오재단" not in _acts(out[3])[0][1]  # 글 칸 안 붙음
    assert [p for p, _ in _acts(out[4])] == ["basic", "take"]  # 11-28 흐름: 미정 = 시작만


def test_part_account_viewer_adds_only_own_done_line(client, cohort, tmp_path):
    park, _oh, _lead, order = _seed(client)
    html = _page(client, park)
    out = _viewer(html, tmp_path, [{"do": "open", "no": n} for n in (1, 2, 5, 7)])
    assert _acts(out[0]) == [("", f"{work_words.done('cut')} · 박재단"), ("undo", f"{work_words.done('cut')} 취소")]  # 내 완료 — 지휘 11-27 이 한 가지만 바뀜
    assert _acts(out[1]) == [("", f"{work_words.done('cut')} · 오재단")]  # 남의 완료 글 칸 = 그대로(단추 없음)
    assert [p for p, _ in _acts(out[2])] == ["basic", "take"]
    assert _acts(out[3]) == [("undo", f"{work_words.done('cut')} 취소")]  # 내 몫만 완료 = 고치기 전 그대로(글 칸 안 붙음)
    mine = _viewer(_page(client, park, HOME_MINE), tmp_path, [{"do": "open", "no": 4}])  # 내 작업은 '내 공정' 탭(2026-11-28 흐름)
    assert [p for p, _ in _acts(mine[0])] == ["release", "done"]  # 내 작업 [재단 시작 취소][재단 완료] = 그대로


def test_need_view_hides_done_line_so_viewer_adds_nothing(client, cohort, tmp_path):
    _park, _oh, lead, order = _seed(client)
    html = _page(client, lead, LEAD_CUT)
    out = _viewer(html, tmp_path, [{"do": "view", "v": "need"}, {"do": "open", "no": 1}, {"do": "close"},
                                   {"do": "view", "v": "done"}, {"do": "open", "no": 1}])
    assert _acts(out[1]) == [("undo", f"{work_words.done('cut')} 취소")]  # 작업 중 칸 = 카드에 완료 줄이 숨어 있다 → 지금 그대로
    assert _acts(out[4]) == [("", f"{work_words.done('cut')} · 박재단"), ("undo", f"{work_words.done('cut')} 취소")]  # 완료 칸 = 완료 줄이 보인다


def test_source_contract_viewer_copies_card_text_only():
    viewer = (JS / "foms-production-parts-viewer.js").read_text(encoding="utf-8")
    fill = viewer.replace("\r\n", "\n").split("function fillActions(card) {", 1)[1].split("\n  }\n", 1)[0]
    assert "copy = el.cloneNode(true)" in fill and "createElement" not in fill and "textContent = '" not in fill.split("box.textContent = '';", 1)[1]
    assert "'완료" not in fill and "완료'" not in fill  # 글을 새로 짓지 않음(카드 칸 복사뿐)
    assert "card.getAttribute('data-state') === 'done'" in fill and "classList.contains('is-need')" in fill
    assert "style" not in fill and "fetch(" not in viewer
    assert len(viewer.splitlines()) <= 300
    scripts = (ROOT / "templates/production/partials/home_scripts.html").read_text(encoding="utf-8")
    assert "foms-production-parts-viewer.js') }}" in scripts  # 12-20 w: 화이트 JS 받기 · 12-19 d: 이름 단추는 pen-owners.js · 12-16 n: 칸에서 쓴 화살표 · 글 JS 받기 · 12-16 m: 돋보기 쓰기 칸 JS 받기 · 12-10 n: 태블릿 앱 다리 JS 받기 · 11-29 w: 쓰기 JS 넷(live → ink → touch → pen) 사슬 · 11-29 p: 보기 · 확대 한 핀(확대 [크게] 왼쪽 위 · '원래대로' D2) · 11-29 e: 아래 줄 [도면 수정 요청](G5)
    assert "foms-production-parts-crew.js') }}" in scripts
