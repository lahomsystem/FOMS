"""흐름 · 말 다듬기(사장님 답 62 "나머지 다듬기" — UI 다시 평가 D6 · D7, 로컬 복제 시뮬 ③ · ⑤ · ⑥ · ⑦, 2026-11-29).

* D6 ① 일괄 단추: 한 장이면 "남은 1장 기본"('모두' 숨김) — 서버 그림과 누른 뒤 숫자가 바뀐 JS 둘 다.
* D6 ⑥ [완료 취소] 옆 글: "재단 완료 · 김재단"이 "재단 완료 ·" / "김재단"으로 꺾이던 것 → 이름 앞에서 줄바꿈(점은 화면에서 숨김) ·
  날짜 줄 큰 글 "재단 작업 중"은 '작업 중'을 붙여 둔다(150% 에서 "재단 작업" / "중").
* ③ 반장 · 관리자 자기 카드: 사람을 안 고르고 [재단 시작] → 자기 카드가 [시작 취소][재단 완료]뿐이라 넘기려면 취소하고 다시 시작해야 했다 →
  반장이 남의 카드에서 보는 그 이름 칸 · 그 고르기 창([시작 취소] [담당 바꾸기 ›] [재단 완료]) · 그 "누구에게 줄까요?" 길.
* ⑤ 도면 한 장 주문 [도면 수정 요청] 창: 골라진 '도면 1'을 누르면 풀려 "수정할 도면을 골라 주세요."만 떴다 → 한 장이면 안 풀림.
* ⑥ 작업 시트 [제작 시작] · [제작 완료] · [완료 취소] · [제작 시작 취소] · [보류] · [보류 해제] 뒤 다시 받은 화면 상태 줄에 한 줄 · 6초 뒤 지움.
* ⑦ 수정 제작으로 돌아온 장: 카드 바뀜 표 자리에 "수정 제작"(고른 도면만).
되돌리면 실패: '모두'를 늘 붙임 · 이름을 같은 줄에 · '작업 중'을 떼어 둠 · 반장 자기 카드를 [시작 취소][완료]로 · 한 장 고르기 토글 ·
시트 알림 없음 · 수정 제작 표 없음. 이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

from db import db_session
from foms.services.production.part_mark_gates import HOLD_MESSAGE
from models import Order
from tests.domains.test_drawing_request_js import BOARD_CHECK, _node as _rq_node
from tests.domains.test_production_multi_holder_board import CUT_ADMIN, _act, _card, _node, _page, _post, cohort  # noqa: F401
from tests.support import production_words_work as work_words
from tests.support import production_words_complete as complete_words
from tests.support.production_factory_seed import HOME_NONE, PART_NONE, TABLET, factory_user, mixed_order, set_cookies
from tests.support.production_part_claim_seed import login, make_order, make_user, mark, patch_sd, row
from tests.support.production_roles import label

ROOT = Path(__file__).resolve().parents[2]
RECEIVERS = "/api/production/part-marks/receivers"
NOTICE_CHECK = ROOT / "tests/support/production_sheet_notice_node_checks.js"


def _body(order, j: int, action: str, **extra) -> dict:
    return {"order_id": order.id, "drawing_key": order.keys[j], "part": "cut", "action": action, "seen": "none", **extra}


# --------------------------------------------------------------------------- #
# D6 ① 일괄 단추 — 한 장이면 '모두' 없음
# --------------------------------------------------------------------------- #
def test_bulk_button_drops_all_word_for_one_sheet(client, cohort, tmp_path):  # noqa: F811
    order = make_order(2)
    kim = make_user("김재단", part="cut")
    html = _page(client, kim, PART_NONE)
    assert '장<span data-pp-all> 모두</span> 기본</span>' in html  # 두 장 = "남은 2장 모두 기본"
    page = tmp_path / "kim.html"
    page.write_text(html, encoding="utf-8")
    basic = _post(client, kim, _body(order, 0, "basic"))
    assert basic["success"] is True
    res = _node(page, {"posts": [basic], "steps": [{"do": "bulkword"}, {"do": "click", "key": order.keys[0], "act": "basic"},
                                                   {"do": "run"}, {"do": "bulkword"}]})
    first, after = res["out"][0], res["out"][3]
    assert (first["count"], first["all_hidden"]) == ("2", False)
    assert (after["count"], after["all_hidden"], after["hidden"]) == ("1", True, False)  # "남은 1장 기본"
    again = _page(client, kim, PART_NONE)
    assert '장<span data-pp-all hidden> 모두</span> 기본</span>' in again  # 서버가 다시 그려도 같은 글


# --------------------------------------------------------------------------- #
# D6 ⑥ 꺾임 — [완료 취소] 옆 이름 줄 · 날짜 줄 큰 글
# --------------------------------------------------------------------------- #
def test_undo_row_puts_name_on_its_own_line_server_and_js(client, cohort, tmp_path):  # noqa: F811
    order = make_order(2)
    kim = make_user("김재단", part="cut")
    login(client, kim)
    assert mark(client, order, 0, "cut", "take", "none").status_code == 200
    assert mark(client, order, 0, "cut", "done", "need").status_code == 200
    html = _page(client, kim, PART_NONE)
    card = _card(html, order.keys[0])
    assert f'<span>{work_words.done("cut")}<span class="pp-who"><span class="pp-sep"> · </span>김재단</span></span>' in card
    assert f'>{work_words.done("cut")} · 김재단</span>' in card  # 완료 칸 글(넓은 칸 · 다른 칸 보기)은 지금 글 그대로
    page = tmp_path / "kim.html"
    page.write_text(html, encoding="utf-8")
    res = _node(page, {"steps": [{"do": "parity"}]})
    assert res["out"][0]["diffs"] == []  # JS 가 다시 그려도 같은 꼴(undoRow)
    css = (ROOT / "static/css/contexts/production/parts.css").read_text(encoding="utf-8")
    assert ".pp-actbox .pp-undo-row > span > .pp-who { display: block; }" in css
    assert ".pp-actbox .pp-undo-row > span > .pp-who > .pp-sep { display: none; }" in css


def test_day_row_keeps_work_in_progress_words_together(client, cohort):  # noqa: F811
    order = make_order(2)
    lead = make_user("박반장", lead=True)
    login(client, lead)
    assert mark(client, order, 0, "cut", "take", "none").status_code == 200
    html = _page(client, lead, HOME_NONE)
    assert f'<span class="fph-dr__ing">{label("cut")} 작업&nbsp;중</span>' in html
    css = (ROOT / "static/css/contexts/production/home.css").read_text(encoding="utf-8")
    assert ".fph-dr__ing { word-break: keep-all; }" in css


# --------------------------------------------------------------------------- #
# ③ 반장 자기 카드 — 이름 칸 · 고르기 창 · 누구에게 줄까요?
# --------------------------------------------------------------------------- #
def test_lead_own_card_can_be_handed_over(client, cohort, tmp_path):  # noqa: F811
    order = make_order(2)
    lead, kim, oh = make_user("박반장", lead=True), make_user("김재단", part="cut"), make_user("오재단", part="cut")
    login(client, lead)
    assert mark(client, order, 0, "cut", "take", "none").status_code == 200  # 사람을 안 고르고 [재단 시작] = 반장 이름
    html = _page(client, lead, CUT_ADMIN)
    act = _act(_card(html, order.keys[0]))
    assert 'data-pp-act="held"' in act and 'data-pp-act="check"' in act and 'data-pp-act="release"' not in act
    assert "박반장 작업" + chr(0xA0) + "중" in act  # 이름 줄 = 서버 crew head(작업 중은 안 쪼개짐)
    login(client, lead)
    people = client.get(RECEIVERS, query_string={"order_id": order.id, "drawing_key": order.keys[0], "part": "cut",
                                                 "target_user_id": lead.id}).get_json()
    assert [p["name"] for p in people["data"]["people"]] == ["김재단", "오재단"]  # '나'는 이미 든 사람이라 없다
    page = tmp_path / "lead.html"
    page.write_text(html, encoding="utf-8")
    res = _node(page, {"gets": [people], "posts": [{"success": True, "data": {}}], "steps": [
        {"do": "parity"}, {"do": "click", "key": order.keys[0], "act": "held"},
        {"do": "choice", "text": "담당 바꾸기 ›"}, {"do": "wait"}, {"do": "who", "index": 1}, {"do": "run"}]})
    out, calls = res["out"], res["calls"]
    assert out[0]["diffs"] == []  # 서버 그림 = JS 그림(반장 자기 카드도 이름 칸)
    picker = out[1]["modal"]
    assert [(c["text"], c["choice"], c["target"], c["next"]) for c in picker["choices"]] == [
        ("시작 취소", "release", None, False), ("담당 바꾸기 ›", "give", str(lead.id), True), ("재단 완료", "check", None, False)]
    give = out[4]["modal"]
    assert give["title"] == "누구에게 줄까요?" and give["line"] == "담당 박반장 → 담당 오재단"
    sent = [c["body"] for c in calls if c["method"] == "POST"]
    assert len(sent) == 1 and sent[0]["action"] == "takeover"
    assert (sent[0]["target_user_id"], sent[0]["to_user_id"]) == (lead.id, oh.id)
    resp = _post(client, lead, sent[0])  # 화면이 보낸 몸 그대로 — 서버가 받는다
    assert resp["success"] is True, resp
    assert [m["name"] for m in row(order.id, order.keys[0], "cut").holders] == ["오재단"]
    assert kim.id != oh.id


def test_lead_start_window_shows_me_pressed_source():
    give = (ROOT / "static/js/production/foms-production-parts-give.js").read_text(encoding="utf-8")
    assert "var on = start && p.me;" in give and "b.setAttribute('aria-pressed', on ? 'true' : 'false');" in give


# --------------------------------------------------------------------------- #
# ⑤ 도면 한 장 주문 [도면 수정 요청]
# --------------------------------------------------------------------------- #
def test_request_window_keeps_the_only_sheet_picked(client, cohort, tmp_path):  # noqa: F811
    seed = mixed_order(1, f2=())
    part = factory_user("최엣지", part="edge")
    login(client, part)
    set_cookies(client, TABLET)
    page = tmp_path / "one.html"
    page.write_text(client.get(PART_NONE).get_data(as_text=True), encoding="utf-8")
    sid = db_session.get(Order, seed.id).structured_data["drawing_current_files"][0]["sheet_id"]
    ok = {"success": True, "data": {"keys": [seed.keys[0]], "block": {"kind": "revise", "text": "도면 고치는 중", "why": "-"},
                                    "request": {"id": "fr_1", "numbers": [1]}}}
    out = _rq_node(BOARD_CHECK, page, {"oid": seed.id, "card_no": 1, "mode": "one", "posts": [ok]})
    assert out["open"] == out["afterTap"] == out["afterTwo"] == [["도면 1", "true"]]  # 눌러도 안 풀린다
    assert out["err"] == "" and out["targets"] == [[{"sheet_id": sid}]]


# --------------------------------------------------------------------------- #
# ⑥ 작업 시트 결과 글
# --------------------------------------------------------------------------- #
def test_sheet_buttons_leave_one_line_after_reload():
    node = shutil.which("node")
    assert node, "node must be on PATH for JS checks"
    cases = [[5, "", "/production/start"], [5, "제작이 완료됐어요. (시공 대기로 바뀜)", "/production/complete"],
             [5, "", "/production/uncomplete"], [5, "", "/production/cancel"], [5, "", "hold"], [5, "", "unhold"],
             [5, "수정 제작을 시작했어요. 도면 1장을 다시 만들어요.", "/production/rework"]]
    proc = subprocess.run([node, str(NOTICE_CHECK), json.dumps({"cases": cases}, ensure_ascii=False)], capture_output=True,
                          text=True, encoding="utf-8", timeout=60, cwd=str(ROOT))
    assert proc.returncode == 0, proc.stderr
    out = json.loads(proc.stdout)
    assert [o["text"] for o in out] == [f"{work_words.START_ORDER}했어요", f"{complete_words.COMPLETE}했어요",
                                        f"{complete_words.COMPLETE} 취소했어요", f"{work_words.START_ORDER} 취소했어요",
                                        "보류했어요", "보류 해제했어요", "수정 제작을 시작했어요. 도면 1장을 다시 만들어요."]
    assert all(o["cls"] == "is-ok" and o["ms"] == [6000] and o["later"] == "" and o["left"] == 0 for o in out)  # 6초 뒤 지움 · 한 번만
    sheets = (ROOT / "static/js/foms/tablet-domain-sheets.js").read_text(encoding="utf-8")
    assert sheets.count("window.FomsSheetRework.done(orderId, data.message, path)") == 1
    assert sheets.count("window.FomsSheetRework.done(orderId, (again.data || {}).message, path)") == 1
    assert 'window.FomsSheetRework.done(orderId, "", active ? "hold" : "unhold")' in sheets


# --------------------------------------------------------------------------- #
# ⑦ 수정 제작으로 돌아온 장
# --------------------------------------------------------------------------- #
def test_rework_sheet_card_says_rework(client, cohort):  # noqa: F811
    order = make_order(2)
    kim = make_user("김재단", part="cut")
    patch_sd(order.id, rework={"active": True, "count": 1, "reason": "치수", "keys": [order.keys[0]]})
    html = _page(client, kim, PART_NONE)
    picked, other = _card(html, order.keys[0]), _card(html, order.keys[1])
    assert '<em class="pp-chg">수정 제작</em>' in picked and "수정 제작" not in other  # 고른 도면만
    patch_sd(order.id, rework={"active": False, "count": 1, "reason": "치수", "keys": [order.keys[0]]})
    assert "수정 제작" not in _card(_page(client, kim, PART_NONE), order.keys[0])  # 제작 완료로 끝난 회차는 표 없음


def test_hold_why_says_who_to_ask():
    assert HOLD_MESSAGE == "보류 중인 주문이에요. 반장에게 풀어 달라고 해 주세요."  # 12-02 답 193 — 직원 글(반장 · 관리자 글은 test_production_hold_message_by_role_1202)
    assert re.search("보류가 풀리면", HOLD_MESSAGE) is None


def test_replaced_label_says_old_drawing(app):
    """D6 ③ — "바뀐 도면 · 전 도면 재단 완료(김재단)"('전 도면' = 모든 도면으로 읽힘) → "옛 도면으로 …" · 기본은 "옛 도면은 기본(…)"."""
    from tests.domains.test_production_part_board import _board, _mark, _order, _today, _user
    from tests.domains.test_production_part_board import _card as _pane_card

    me = _user("박재단", part="cut")
    order = _order("바뀜기본", [{"key": "ob/new.png", "sheet_id": "S-B"}, {"key": "ob/new2.png", "sheet_id": "S-D"}])
    _mark(order, "ob/old.png", "cut", "BASIC", done=me, sheet_id="S-B")
    _mark(order, "ob/old2.png", "cut", "DONE", picked=me, done=me, sheet_id="S-D")
    pane = _today(_board(me))
    assert _pane_card(pane, "ob/new.png")["replaced"]["label"] == "옛 도면은 기본(박재단)"
    assert _pane_card(pane, "ob/new2.png")["replaced"]["label"] == f"옛 도면으로 {work_words.done('cut')}(박재단)"
