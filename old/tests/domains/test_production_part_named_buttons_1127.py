"""도면 카드 [같이 작업] · [시작 취소]에도 파트 이름(사장님 2026-11-27 "둘 다 파트 이름 붙이기") + 확인 창의 '안 봄' → '미정'
(같은 날 "창 글을 '미정'으로").

* 카드 단추(서버 home_parts.html pp_act · JS claim.special / crew.render · 크게 보기는 카드 단추 복사): [엣지 같이 작업] · [엣지 시작 취소].
  파트 이름은 [<파트> 시작] · [<파트> 완료]와 같은 원본(판 ``part_label`` → JS cfg.label). 카드 글의 "같이 작업" · "시작 취소"는 칸 없는
  띄어쓰기 — 칸이 모자라면 파트 이름 뒤에서만 두 줄("엣지" / "같이 작업").
* 확인 창: "엣지 같이 작업할까요?" [엣지 같이 작업] · "엣지 시작을 취소할까요?" [엣지 시작 취소], 끝난 뒤 알림 = 누른 단추 말
  ("엣지 같이 작업 시작했어요" · "엣지 시작 취소했어요").
* 창 줄: 네 파트 모두 "미정 → 작업 중 · 이름" · "미정 → 기본 · 이름" · "기본 → 미정" · "미정 → <파트> 완료 · 이름"(옛 재단 "안 봄", 그 밖 앞말 없음).
* 그대로(대조군): 반장 고르기 창 [{이름} 시작 취소] · [같이 작업](사람 이름 · 제목이 이미 말한다) · '안 본 도면 N장' · [남은 N장 모두 기본] ·
  감사 글 '안 봄' · PC 창 낱말 · 서버 거절 글.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from foms.services.production.part_constants import PRODUCTION_PART_KEYS, WORK_PART_KEYS
from tests.support.asset_urls import asset_url_call
from tests.domains.test_production_multi_holder_board import _act, _card, _node, _page, _post, cohort  # noqa: F401
from tests.support import production_words_work as work_words
from tests.support.production_factory_seed import HOME_NONE
from tests.support.production_part_claim_seed import HOME_MINE, login, make_order, make_user, mark
from tests.support.production_roles import label as part_label

ROOT = Path(__file__).resolve().parents[2]
JS = ROOT / "static/js/production"
TPL = ROOT / "templates/production/partials"
CSS = ROOT / "static/css/contexts/production/parts.css"
PARTS = tuple((part, part_label(part)) for part in WORK_PART_KEYS)  # 엣지는 보기만 하는 공정(2026-12-10) — 누르는 단추가 없다


def _press(client, who, order, j, part, action, seen, **extra):
    login(client, who)
    resp = mark(client, order, j, part, action, seen, **extra)
    assert resp.status_code == 200, resp.get_json()
    return resp.get_json()["data"]


@pytest.mark.parametrize("part,label", PARTS)
def test_part_account_card_buttons_say_part_name(client, cohort, part, label):
    order = make_order(3, steps_done=PRODUCTION_PART_KEYS[:-1] if part == "inspect" else ())
    me, other = make_user(f"김{label}", part=part), make_user(f"최{label}", part=part)
    _press(client, me, order, 0, part, "take", "none")  # 도면 1 = 내 작업 한 층
    _press(client, other, order, 1, part, "take", "none")  # 도면 2 = 남이 작업 중
    html = _page(client, me) + _page(client, me, HOME_MINE)  # 내 작업 카드는 '내 공정' 탭(2026-11-28 흐름) — 같은 조각
    mine, theirs = _act(_card(html, order.keys[0])), _act(_card(html, order.keys[1]))
    assert f'data-pp-act="release">{label} 시작&nbsp;취소</button>' in mine
    assert f'data-pp-act="done">{label} 완료</button>' in mine  # 짝 [<파트> 완료]는 그대로
    assert f'data-pp-act="join">{label} 같이&nbsp;작업</button>' in theirs
    assert ">시작 취소<" not in html and ">같이 작업<" not in html  # 옛 글 없음
    others = [lb for _, lb in PARTS if lb != label]
    assert not any(f">{lb} 시작&nbsp;취소<" in html or f">{lb} 같이&nbsp;작업<" in html for lb in others)  # 음성 대조


def test_js_redraw_windows_and_notices_follow_the_button(client, cohort, tmp_path):
    order = make_order(3)
    me, choi = make_user("박재단", part="cut"), make_user("최재단", part="cut")
    _press(client, choi, order, 1, "cut", "take", "none")
    page = tmp_path / "cut.html"
    page.write_text(_page(client, me), encoding="utf-8")
    k = order.keys
    replies = [_post(client, me, {"order_id": order.id, "drawing_key": k[1], "part": "cut", "action": "join", "seen": "need",
                                  "seen_me": "none", "seen_by": choi.id}),
               _post(client, me, {"order_id": order.id, "drawing_key": k[0], "part": "cut", "action": "take", "seen": "none",
                                  "seen_me": "none"}),
               _post(client, me, {"order_id": order.id, "drawing_key": k[0], "part": "cut", "action": "release", "seen": "need",
                                  "seen_me": "held", "seen_by": me.id})]
    assert all(r.get("success") is True for r in replies), replies
    res = _node(page, {"posts": replies, "steps": [
        {"do": "parity"},
        {"do": "click", "key": k[1], "act": "join"}, {"do": "run"}, {"do": "card", "key": k[1]},
        {"do": "click", "key": k[1], "act": "release"}, {"do": "close"},
        {"do": "click", "key": k[0], "act": "take"}, {"do": "run"}, {"do": "card", "key": k[0]},
        {"do": "click", "key": k[0], "act": "release"}, {"do": "run"}]})
    out = res["out"]
    assert out[0]["diffs"] == []  # 서버 칸 = JS 가 다시 그린 칸
    join = out[1]["modal"]
    assert (join["title"], join["run"]["text"]) == (f"{part_label('cut')} 같이 작업할까요?", f"{part_label('cut')} 같이 작업")
    assert join["line"] == "최재단 작업 중 → 최재단 · 박재단 작업 중"
    assert out[2]["status"] == f"{part_label('cut')} 같이 작업 시작했어요"  # 누른 단추 말 + 시작했어요
    assert [b["text"] for b in out[3]["card"]["act"][0]["kids"]] == [work_words.start_cancel("cut"), work_words.done("cut")]  # JS 다시 그리기도 파트 이름
    crew_rel = out[4]["modal"]  # 남은 사람이 있는 내 시작 취소(crew 창)
    assert (crew_rel["title"], crew_rel["run"]["text"]) == (f"{part_label('cut')} 시작을 취소할까요?", work_words.start_cancel("cut"))
    assert crew_rel["line"] == "최재단 · 박재단 작업 중 → 최재단 작업 중"
    assert out[6]["modal"]["line"] == "미정 → 작업 중 · 박재단"  # 옛 "→ 작업 중 · 박재단"(앞말 없음)
    assert [b["text"] for b in out[8]["card"]["act"][0]["kids"]] == [work_words.start_cancel("cut"), work_words.done("cut")]
    solo = out[9]["modal"]
    assert (solo["title"], solo["line"], solo["run"]["text"]) == (f"{part_label('cut')} 시작을 취소할까요?", "담당 박재단 → 미정", work_words.start_cancel("cut"))
    assert out[10]["status"] == f"{work_words.start('cut')} 취소했어요"


def test_lead_windows_say_mijeong_for_every_part_and_picker_keeps_names(client, cohort, tmp_path):
    order = make_order(4)
    lead, kim = make_user("박반장", lead=True), make_user("김재단", part="cut")
    _press(client, kim, order, 1, "cut", "take", "none")  # 도면 2 = 김재단 작업 중(반장 고르기 창)
    _press(client, kim, order, 2, "cut", "basic", "none")  # 도면 3 = 기본
    k = order.keys
    cut = tmp_path / "cut.html"
    cut.write_text(_page(client, lead, HOME_NONE + "&tab=parts&part=cut"), encoding="utf-8")
    out = _node(cut, {"steps": [
        {"do": "click", "key": k[0], "act": "take"}, {"do": "direct"}, {"do": "close"},
        {"do": "click", "key": k[0], "act": "basic"}, {"do": "direct"}, {"do": "close"},
        {"do": "click", "key": k[2], "act": "undo"}, {"do": "close"},
        {"do": "click", "key": k[1], "act": "held"}, {"do": "direct"}]})["out"]
    assert out[0]["modal"]["line"] == "미정 → 작업 중 · 박반장"  # 옛 "안 봄 → 작업 중 · 박반장"
    assert out[1]["direct"]["hidden"] is False  # 11-28 흐름: 미정 칸 [재단 완료]는 카드에 없고 [재단 시작] 창 안 작은 글
    assert out[3]["modal"]["line"] == "미정 → 기본 · 박반장" and out[4]["direct"]["hidden"] is True  # 다른 창에는 없다
    assert (out[6]["modal"]["title"], out[6]["modal"]["line"], out[6]["modal"]["run"]["text"]) == ("기본을 취소할까요?", "기본 → 미정", "기본 취소")
    assert out[9]["direct"]["hidden"] is True
    picks = [c["text"] for c in out[8]["modal"]["choices"]]
    assert "김재단 시작 취소" in picks and "같이 작업" in picks  # 대조군 — 고르기 창은 사람 이름 그대로(파트 이름을 덧붙이지 않음)
    asm = tmp_path / "assemble.html"
    asm.write_text(_page(client, lead, HOME_NONE + "&tab=parts&part=assemble"), encoding="utf-8")
    out = _node(asm, {"steps": [{"do": "click", "key": k[0], "act": "take"}, {"do": "direct"}]})["out"]
    assert out[0]["modal"]["line"] == "미정 → 작업 중 · 박반장"  # 조립도 같은 꼴(옛 앞말 없음)
    assert out[1]["direct"] == {"hidden": False, "text": "이미 끝난 작업이면 바로 완료", "disabled": False}  # 바로 완료는 이 창 안(11-28 흐름 §3-7)
    edge_html = _page(client, lead, HOME_NONE + "&tab=parts&part=edge")  # 엣지는 보기만 — 누르는 단추가 하나도 없다(2026-12-10)
    assert 'data-pp-act="' not in edge_html or 'data-pp-act="take"' not in _act(_card(edge_html, k[0]))


def test_source_contract_words_kept_and_changed():
    modal = (JS / "foms-production-parts-modal.js").read_text(encoding="utf-8")
    crew = (JS / "foms-production-parts-crew.js").read_text(encoding="utf-8")
    claim = (JS / "foms-production-parts-claim.js").read_text(encoding="utf-8")
    parts = (JS / "foms-production-parts.js").read_text(encoding="utf-8")
    code = [ln for ln in modal.splitlines() if not ln.lstrip().startswith(("/*", "*", "//"))]
    assert not any("'안 봄" in ln or "안 봄'" in ln for ln in code)  # 창 글에 '안 봄' 없음
    assert "IS_CUT" not in modal  # 파트마다 앞말이 다르던 갈래 없음
    assert modal.count("'미정 → ' + BASIC.word + ' · ' + NAME") == 2 and "line: BASIC.word + ' → 미정'" in modal  # 하나 · 모두 기본 · 기본 취소(글은 서버 설정 — 11-28)
    assert "run: LABEL + ' 시작 취소'" in modal and "run: '시작 취소'" not in modal
    assert "LABEL + ' 같이\\u00a0작업', 'join'" in crew and "run: LABEL + ' 같이 작업'" in crew
    assert "c.label + ' 시작\\u00a0취소', 'release'" in claim
    assert "['remove', p.name + ' 시작 취소', 'release', p.uid]" in crew  # 대조군 — 반장 고르기 창 사람 이름 단추
    assert "['join', '같이 작업', 'join', null, true]" in crew
    assert "/ 같이 작업$/.test(p.run || '') ? p.run + ' 시작했어요'" in parts
    assert "BASIC.unseen + (look ? ' ' : ' 없어요')" in parts  # 대조군 — '안 본 도면 N장' 글 그대로(글은 서버 설정에서 — 11-28 조립 판은 "미정 도면")
    tpl = (TPL / "home_parts.html").read_text(encoding="utf-8")
    assert "{{ pb.basic.unseen }} <b>{{ pp.counts.unseen }}</b>장" in tpl
    assert '"unseen": "안 본 도면"' in (ROOT / "foms/services/production/part_constants.py").read_text(encoding="utf-8")
    sheet = (JS / "foms-production-sheet-parts.js").read_text(encoding="utf-8")
    assert "join: '같이 작업'" in sheet and "release: '시작 취소'" in sheet  # 대조군 — 바뀐 기록 낱말(PC · 작업 시트)
    notes = (ROOT / "foms/services/production/part_mark_notes.py").read_text(encoding="utf-8")
    assert '"안 봄" if part == BASIC_ALLOWED_PART' in notes  # 대조군 — 감사 글 낱말 그대로


def test_css_fits_longer_words_without_new_font_sizes_and_assets():
    css = CSS.read_text(encoding="utf-8")
    assert ".pp-two.pp-two--join { grid-template-columns: minmax(0, 1.2fr) minmax(0, 1fr); }" in css
    assert ".pp-two.is-mine { display: flex; }" in css and ".pp-two.is-mine > .pp-release { flex: 0 1 auto; }" in css
    assert ".pp-two.is-mine > .pp-fin { min-width: max-content; }" in css
    rule = ".pp-two.is-mine > .pp-release, .pp-two--join > .foms-prod-home__btn { padding: 0 4px; white-space: normal; word-break: keep-all;"
    assert rule in css and "font-size" not in css[css.index(rule):css.index("\n", css.index(rule))]  # 글자 크기는 그대로
    scripts = (TPL / "home_scripts.html").read_text(encoding="utf-8")
    for name in ("parts", "parts-claim", "parts-modal"):
        assert asset_url_call(f"js/production/foms-production-{name}.js") in scripts, name
    assert asset_url_call("js/production/foms-production-parts-crew.js") in scripts  # 11-27 [<파트> 시작] 진하게 · 11-28 [담당 바꾸기 ›] 다음 창 · x 반장 미정 칸 시작만
    assert "parts.css') }}" in (TPL / "home_styles.html").read_text(encoding="utf-8")  # 11-28 "누구에게 줄까요?" 사람 칸 굴림 · x 바로 완료 글
