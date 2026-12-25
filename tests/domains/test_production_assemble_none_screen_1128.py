"""조립할 것 없는 도면 — [조립 없음] 화면(설계서 2026-11-28 흐름 셋 §3-2 · §3-7 '실화면').

서버가 그린 판(템플릿)과 판 JS 를 같은 표시 줄 위에서 본다 — 조립 판이 재단 판과 같은 꼴(한 줄 [조립 없음][조립 시작], 반장 · 관리자는
그 아래 [조립 완료], 판 머리 "미정 도면 n장" [남은 n장 모두 조립 없음])이고 글만 조립 말인지. 서버 답은 진짜 API JSON 이다.
쓰기 · 판정 · DB 시험은 ``test_production_assemble_none_1128.py``. 1280 × 720 실화면(글자 배율 · 한 줄에 서는지)은 지휘가 본다.

되돌리면 실패: 조립 판에 [조립 없음]이 없기 · 서버가 그린 칸과 JS 가 다시 그린 칸이 다르기 · 조립 창 · 알림 글에 "기본"이 남기 ·
JS 에 "조립 없음" 글을 박기(글은 서버 설정 ``part_config.basic`` 하나 —
설정 글을 다른 글로 바꿔 넣고 눌러 본다). 대조군: 재단 판 글 · 엣지 판(단추 없음)은 그대로.
이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import json
import pathlib
import re
from html import unescape

from foms.services.production.part_constants import BASIC_WORDS
from tests.domains.test_production_multi_holder_board import _act, _card, _node, _page, cohort  # noqa: F401
from tests.support import production_css as css
from tests.support import production_words_work as work_words
from tests.support.node_check_runners import run_node_check
from tests.support.production_factory_seed import HOME_NONE, factory_user, mixed_order
from tests.support.production_floor_assets import with_old_tags
from tests.support.production_floor_paths import current
from tests.support.production_page_scripts import production_scripts
from tests.support.production_part_claim_seed import BULK, HISTORY, ONE, login, make_order, make_user, mark
from tests.support.production_record_log import log_lines
from tests.support.production_roles import label

ROOT = pathlib.Path(__file__).resolve().parents[2]
JS = ROOT / "static/js/production"
#: 설정 글을 바꿔 넣을 낱말 — 앱 어디에도 없는 글. 토씨('으로' · '을')가 맞게 받침으로 끝난다.
NEW_WORDS = {"cut": {"full": "밑작업", "short": "밑작", "ask": "밑작업으로 넘길까요?", "unseen": "손 안 댄 도면"},
             "assemble": {"full": "조립 생략", "short": "생략", "ask": "조립을 건너뛸 도면인가요?", "unseen": "남은 도면"}}


def _board(part: str) -> str:
    return f"{HOME_NONE}&tab=parts&part={part}"


def _config(html: str) -> dict:
    return json.loads(unescape(re.search(r'data-foms-parts-config="([^"]+)"', html).group(1)))


def _api(client, who, url: str, body: dict) -> dict:
    login(client, who)
    resp = client.post(url, json=body)
    assert resp.status_code == 200, resp.get_json()
    return resp.get_json()


def test_assemble_board_is_drawn_like_the_cut_board(client, cohort):  # noqa: F811
    order = make_order(3)
    choi, lead = make_user("최조립", part="assemble"), make_user("박반장", lead=True)
    login(client, choi)
    assert mark(client, order, 2, "assemble", "basic", "none").status_code == 200
    mine = _page(client, choi)  # 조립 계정 자기 판(날짜 탭)
    row = (f'<div class="pp-two"><button type="button" class="foms-prod-home__btn pp-pick-basic" data-pp-act="basic">{work_words.NO_ASSEMBLY}</button>'
           f'<button type="button" class="foms-prod-home__btn foms-prod-home__btn--pri" data-pp-act="take">{work_words.start("assemble")}</button></div>')
    assert _act(_card(mine, order.keys[0])).strip() == row + "</div>"  # 재단 [기본][재단 시작]과 같은 꼴 · 같은 색(진한 단추는 [조립 시작] 하나)
    done = _act(_card(mine, order.keys[2]))
    assert f">{work_words.NO_ASSEMBLY} · 최조립</span>" in done and f'data-pp-act="undo">{work_words.NO_ASSEMBLY} 취소</button>' in done and "기본" not in done
    assert '<span class="pp-unseen" data-pp-unseen-text="2">미정 도면 <b>2</b>장</span>' in mine
    assert f'<span>미정 <span data-pp-count="unseen">2</span>장<span data-pp-all> 모두</span> {work_words.NO_ASSEMBLY}</span>' in mine  # 한 장이면 '모두' 숨김(D6 ①) · '남은' → '미정'(12-01 답 100)
    assert _config(mine)["basic"] == {"word": work_words.NO_ASSEMBLY, "short": "없음", "toward": f"{work_words.NO_ASSEMBLY}으로", "ask": "조립할 것이 없는 도면인가요?",
                                      "undo": f"{work_words.NO_ASSEMBLY} 취소", "undo_ask": f"{work_words.NO_ASSEMBLY}을 취소할까요?", "unseen": "미정 도면"}
    board = _page(client, lead, _board("assemble"))  # 반장 — 재단 판과 같은 한 줄 꼴(11-28 흐름: [조립 완료]는 시작 창 안)
    assert '<div class="fph-parts" data-pp-pane=' in board and "pp-finrow" not in board
    assert _act(_card(board, order.keys[0])).strip() == (
        f'<div class="pp-two"><button type="button" class="foms-prod-home__btn pp-pick-basic" data-pp-act="basic">{work_words.NO_ASSEMBLY}</button>'
        f'<button type="button" class="foms-prod-home__btn" data-pp-act="take">{work_words.start("assemble")}</button></div></div>')
    edge = _page(client, lead, _board("edge"))  # 대조군 — 엣지 · 검수 판에는 없다(사장님 "조립만")
    assert 'data-pp-act="basic"' not in edge and 'data-pp-act="bulk"' not in edge and "pp-finrow" not in edge and _config(edge)["basic"] is None
    assert f'<i>{label("assemble")}</i> 없음' in _card(edge, order.keys[2]) and f'<i>{label("assemble")}</i> 미정' in _card(edge, order.keys[0])  # 다른 파트 줄 낱말
    cut = _page(client, lead, _board("cut"))  # 대조군 — 재단 판 글은 한 글자도 안 바뀐다
    assert 'data-pp-act="basic">기본</button>' in cut and "안 본 도면 <b>3</b>장" in cut
    assert '<span>미정 <span data-pp-count="unseen">3</span>장<span data-pp-all> 모두</span> 기본</span>' in cut and _config(cut)["basic"]["word"] == "기본"


def test_js_assemble_none_windows_and_toasts(client, cohort, tmp_path):  # noqa: F811
    order = make_order(4)
    choi = make_user("최조립", part="assemble")
    page = tmp_path / "choi.html"
    page.write_text(_page(client, choi), encoding="utf-8")
    k = order.keys
    one = {"order_id": order.id, "drawing_key": k[0], "part": "assemble", "action": "basic", "seen": "none", "seen_me": "none"}
    undo = {"order_id": order.id, "drawing_key": k[0], "part": "assemble", "action": "undo", "seen": "basic", "seen_me": "none", "seen_cancel": False}
    bulk = {"part": "assemble", "seen": "none", "items": [{"order_id": order.id, "drawing_key": key} for key in k]}
    replies = [_api(client, choi, ONE, one), _api(client, choi, ONE, undo), _api(client, choi, BULK, bulk)]
    res = _node(page, {"posts": replies, "steps": [
        {"do": "parity"},                                                                              # 0
        {"do": "click", "key": k[0], "act": "basic"}, {"do": "run"}, {"do": "card", "key": k[0]},     # 1 2 3
        {"do": "click", "key": k[0], "act": "undo"}, {"do": "run"}, {"do": "card", "key": k[0]},      # 4 5 6
        {"do": "bulk"}, {"do": "run"}, {"do": "card", "key": k[3]}, {"do": "parity"}, {"do": "head"}]})  # 7 8 9 10 11
    out, calls = res["out"], res["calls"]
    assert out[0]["cards"] == 4 and out[0]["diffs"] == []  # 서버가 그린 칸 = JS 가 다시 그린 칸
    ask = out[1]["modal"]
    assert (ask["title"], ask["line"], ask["run"]["text"], ask["close"]) == ("조립할 것이 없는 도면인가요?", f"미정 → {work_words.NO_ASSEMBLY} · 최조립", work_words.NO_ASSEMBLY, "닫기")
    assert out[2]["sent"] == 1 and calls[0]["body"] == one and out[2]["status"] == f"{work_words.NO_ASSEMBLY}으로 처리했어요"
    done = out[3]["card"]
    assert done["state"] == "basic" and done["act"][0]["text"] == f"{work_words.NO_ASSEMBLY} · 최조립" and done["act"][1]["kids"][1]["text"] == f"{work_words.NO_ASSEMBLY} 취소"
    assert out[3]["counts"]["unseen"] == ["3"]  # 판 머리 일괄 단추 숫자도 같이 준다
    back = out[4]["modal"]
    assert (back["title"], back["line"], back["run"]["text"]) == (f"{work_words.NO_ASSEMBLY}을 취소할까요?", f"{work_words.NO_ASSEMBLY} → 미정", f"{work_words.NO_ASSEMBLY} 취소")
    assert out[5]["sent"] == 1 and calls[1]["body"] == undo and out[5]["status"] == f"{work_words.NO_ASSEMBLY} 취소했어요"
    assert [kid["text"] for kid in out[6]["card"]["act"][0]["kids"]] == [work_words.NO_ASSEMBLY, work_words.start("assemble")]
    many = out[7]["modal"]
    assert (many["title"], many["line"], many["run"]["text"]) == (f"4장을 {work_words.NO_ASSEMBLY}으로 할까요?", f"미정 → {work_words.NO_ASSEMBLY} · 최조립", f"4장 {work_words.NO_ASSEMBLY}으로")
    assert out[8]["sent"] == 1 and calls[2]["body"] == bulk and out[8]["status"] == f"4장 {work_words.NO_ASSEMBLY}으로 했어요"
    assert out[9]["card"]["state"] == "basic" and out[10]["diffs"] == []
    assert out[11]["text"] == "미정 도면 없어요"  # 판 머리 글도 조립 말(재단 판 "안 본 도면 없어요")

    lead = tmp_path / "lead.html"  # 반장 — 남이 조립 없음으로 한 도면: 칸 · 취소 창 · 한 줄 더
    lead.write_text(_page(client, make_user("박반장", lead=True), _board("assemble")), encoding="utf-8")
    res = _node(lead, {"steps": [{"do": "parity"}, {"do": "click", "key": k[1], "act": "undo"}]})
    assert res["out"][0]["cards"] == 4 and res["out"][0]["diffs"] == []
    theirs = res["out"][1]["modal"]
    assert (theirs["title"], theirs["line"], theirs["note"]) == (f"{work_words.NO_ASSEMBLY}을 취소할까요?", f"{work_words.NO_ASSEMBLY} → 미정", f"최조립이 {work_words.NO_ASSEMBLY}으로 한 도면이에요")


def _file(tmp_path, name: str, html: str) -> pathlib.Path:
    page = tmp_path / f"{name}.html"
    page.write_text(html, encoding="utf-8")
    return page


def _press_with_new_words(client, tmp_path, part: str, names: tuple[str, str]) -> None:
    """파트 계정 판에서 [기본 꼴] → 취소 → 일괄, 반장 판에서 남의 장 취소 창 — 모든 글이 바꿔 넣은 설정 글이다."""
    word, unseen = NEW_WORDS[part]["full"], NEW_WORDS[part]["unseen"]
    order = make_order(3)
    me, boss = make_user(names[0], part=part), make_user(names[1], lead=True)
    k = order.keys
    one = {"order_id": order.id, "drawing_key": k[0], "part": part, "action": "basic", "seen": "none", "seen_me": "none"}
    undo = {**one, "action": "undo", "seen": "basic", "seen_cancel": False}
    bulk = {"part": part, "seen": "none", "items": [{"order_id": order.id, "drawing_key": key} for key in k]}
    html = _page(client, me)
    assert f"미정 3장 모두 {word}" in re.sub(r"<[^>]+>", "", html)  # 판 머리의 일괄 단추 글
    if part == "assemble":
        assert work_words.NO_ASSEMBLY not in html  # 템플릿도 글을 따로 적지 않는다
    page = _file(tmp_path, part, html)
    replies = [_api(client, me, ONE, one), _api(client, me, ONE, undo), _api(client, me, BULK, bulk)]
    out = _node(page, {"posts": replies, "steps": [
        {"do": "parity"},                                                                        # 0
        {"do": "click", "key": k[0], "act": "basic"}, {"do": "run"}, {"do": "card", "key": k[0]},  # 1 2 3
        {"do": "click", "key": k[0], "act": "undo"}, {"do": "run"}, {"do": "card", "key": k[0]},   # 4 5 6
        {"do": "bulk"}, {"do": "run"}, {"do": "head"}]})["out"]                                    # 7 8 9
    assert out[0]["diffs"] == []  # 서버가 그린 칸 = JS 가 다시 그린 칸
    ask, back, many = out[1]["modal"], out[4]["modal"], out[7]["modal"]
    assert (ask["title"], ask["line"], ask["run"]["text"]) == (NEW_WORDS[part]["ask"], f"미정 → {word} · {me.name}", word)
    assert out[2]["status"] == f"{word}으로 처리했어요"
    done = out[3]["card"]["act"]
    assert (done[0]["text"], done[1]["kids"][-1]["text"]) == (f"{word} · {me.name}", f"{word} 취소")
    assert (back["title"], back["line"], back["run"]["text"]) == (f"{word}을 취소할까요?", f"{word} → 미정", f"{word} 취소")
    assert out[5]["status"] == f"{word} 취소했어요"
    assert [kid["text"] for kid in out[6]["card"]["act"][0]["kids"]] == [word, work_words.start(part)]
    assert (many["title"], many["line"], many["run"]["text"]) == (f"3장을 {word}으로 할까요?", f"미정 → {word} · {me.name}", f"3장 {word}으로")
    assert (out[8]["status"], out[9]["text"]) == (f"3장 {word}으로 했어요", f"{unseen} 없어요")
    lead = _file(tmp_path, f"{part}-lead", _page(client, boss, _board(part)))
    theirs = _node(lead, {"steps": [{"do": "click", "key": k[1], "act": "undo"}]})["out"][0]["modal"]
    assert theirs["note"] == f"{me.name}이 {word}으로 한 도면이에요"


def _lose_the_race(client, tmp_path, part: str, names: tuple[str, str]) -> None:
    """내 창이 열린 사이 남이 먼저 처리했으면(409) 창 계획 줄이 "지금: <설정 글> · 이름"."""
    word = NEW_WORDS[part]["full"]
    order = make_order(1)
    me, boss = make_user(names[0], part=part), make_user(names[1], lead=True)
    page = _file(tmp_path, f"{part}-lost", _page(client, me))
    login(client, boss)
    assert mark(client, order, 0, part, "basic", "none").status_code == 200
    login(client, me)
    lost = mark(client, order, 0, part, "basic", "none")
    assert lost.status_code == 409, lost.get_json()
    out = _node(page, {"posts": [{"__status": 409, "body": lost.get_json()}],
                       "steps": [{"do": "click", "key": order.keys[0], "act": "basic"}, {"do": "run"}]})["out"]
    assert out[1]["modal"]["line"] == f"지금: {word} · {boss.name}"


def _sync_other_factory(client, tmp_path, part: str, names: tuple[str, str]) -> None:
    """받아 오기로 남의 공장 카드 글을 다시 그릴 때도 설정 글."""
    word = NEW_WORDS[part]["full"]
    order = mixed_order(2, f2=(1,))
    me, other = factory_user(names[0], part=part), factory_user(names[1], factory=2, part=part)
    page = _file(tmp_path, f"{part}-far", _page(client, me))
    login(client, other)
    assert mark(client, order, 1, part, "basic", "none").status_code == 200
    login(client, me)
    synced = client.get(f"{ONE}?order_ids={order.id}&since=2000-01-01T00:00:00").get_json()
    out = run_node_check(ROOT / "tests/support/production_multi_holder_node_checks.js", page,
                         [{"do": "elsewhere"}, {"do": "sync"}, {"do": "elsewhere"}], sync=True, gets=[synced])
    assert (out[0]["lines"], out[2]["lines"]) == (["미정"], [f"{word} · {other.name}"])


def _walk_with_new_words(client, tmp_path, monkeypatch, part: str, names: tuple[str, ...]) -> None:
    """설정 글을 바꿔 넣고 판을 눌러 본다 — 누르기 · 진 경합 · 받아 오기."""
    monkeypatch.setitem(current("BASIC_WORDS"), part, {**BASIC_WORDS[part], **NEW_WORDS[part]})
    _press_with_new_words(client, tmp_path, part, names[0:2])  # 판의 장 수를 세니 주문이 하나뿐인 처음에
    _lose_the_race(client, tmp_path, part, names[2:4])
    _sync_other_factory(client, tmp_path, part, names[4:6])


def _beside_another_worker(client, tmp_path) -> None:
    """남이 먼저 시작한 재단 도면에도 남는 [기본] 단추까지 설정 글."""
    order = make_order(1)
    me, other = make_user("오재단", part="cut"), make_user("육재단", part="cut")
    login(client, other)
    assert mark(client, order, 0, "cut", "take", "none").status_code == 200
    html = _page(client, me)
    assert f'data-pp-act="basic">{NEW_WORDS["cut"]["full"]}</button>' in _act(_card(html, order.keys[0]))
    assert _node(_file(tmp_path, "cut-beside", html), {"steps": [{"do": "parity"}]})["out"][0]["diffs"] == []


def test_js_keeps_no_assemble_words_and_cut_words_come_from_the_same_setting(client, cohort, tmp_path, monkeypatch):  # noqa: F811
    for name in ("parts", "parts-crew", "parts-modal", "parts-sync", "parts-claim", "parts-cancel", "parts-give", "drawing-request",
                 "sheet-parts"):  # 눌러 보지 않는 갈래까지 — JS 어디에도 조립 글을 따로 적지 않는다
        text = (JS / f"foms-production-{name}.js").read_text(encoding="utf-8")
        code = "\n".join(re.sub(r"//.*$", "", line) for line in re.sub(r"/\*.*?\*/", "", text, flags=re.S).splitlines())
        assert work_words.NO_ASSEMBLY not in code and "'없음'" not in code, name
    _walk_with_new_words(client, tmp_path, monkeypatch, "assemble", ("최조립", "박반장", "정조립", "윤반장", "삼조립", "사조립"))


def test_js_cut_words_come_from_the_same_setting_too(client, cohort, tmp_path, monkeypatch):  # noqa: F811
    _walk_with_new_words(client, tmp_path, monkeypatch, "cut", ("김재단", "강반장", "손재단", "문반장", "일재단", "이재단"))
    _beside_another_worker(client, tmp_path)


def test_assemble_history_line_and_script_tags_and_long_word_wraps(client, cohort, monkeypatch):  # noqa: F811
    monkeypatch.setitem(current("BASIC_WORDS"), "assemble", {**BASIC_WORDS["assemble"], **NEW_WORDS["assemble"]})
    word = NEW_WORDS["assemble"]["full"]
    order = make_order(1)
    me = make_user("최조립", part="assemble")
    login(client, me)
    assert mark(client, order, 0, "assemble", "basic", "none").status_code == 200
    assert mark(client, order, 0, "assemble", "undo", "basic").status_code == 200
    items = client.get(HISTORY, query_string={"order_id": order.id, "part": "assemble"}).get_json()["data"]["items"]
    html = _page(client, me)
    log = log_lines(items, order.keys)
    assert re.search(rf": {me.name} {word} [0-9/: ]+ → {me.name} {word} 취소 [0-9:]+$", log[-1]), log
    loaded = [name for name, _defer in production_scripts(with_old_tags(html))]
    assert {"drawing-request", "parts-claim", "parts-modal", "parts-crew", "parts", "parts-sync"} <= set(loaded), loaded
    at = loaded.index  # parts.js 는 읽히는 순간 claim · modal · crew 를 잡는다
    assert at("parts-claim") < min(at("parts-modal"), at("parts-crew")) and max(at("parts-modal"), at("parts-crew")) < at("parts")
    pick = ".pp-two > .pp-pick-basic"  # 긴 글은 넘치지 않고 낱말에서만 두 줄
    assert [css.value("parts.css", pick, p) for p in ("white-space", "word-break", "line-height")] == ["normal", "keep-all", "1.05"]


def test_history_line_words_for_none_and_rework():
    from foms.api.production.part_history import REWORK_WORD, history_word

    assert history_word({"action": "basic", "part": "assemble"}) == "조립 없음"
    assert history_word({"action": "undo", "part": "assemble", "from": "BASIC"}) == "조립 없음 취소"
    assert history_word({"action": "undo", "part": "assemble", "from": "DONE"}) is None  # 조립 완료 취소는 화면 낱말 그대로
    assert history_word({"action": "basic", "part": "cut"}) is None and history_word({"action": "undo", "part": "cut", "from": "BASIC"}) is None
    assert history_word({"action": "take", "part": "assemble"}) is None
    # 수정 제작이 고른 도면을 미정으로 돌린 줄(약속 9 — 이벤트는 수정 제작 쪽이 쓴다): "박반장 수정 제작 — 미정으로 11/28 10:20"
    assert history_word({"action": "rework", "part": "cut", "from": "DONE", "to": "NONE"}) == REWORK_WORD == "수정 제작 — 미정으로"
