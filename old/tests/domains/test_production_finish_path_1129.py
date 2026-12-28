"""검수 직원의 제작 완료 길 · 공장 둘 주문 · 2공장 창 글 · 0/4 한 번 더 묻기(사장님 2026-11-29 답 62 · 63 · 64, UI 다시 평가 R1 ·
운영 시뮬 걸림 ① · ② · 다듬기 ③).

* 답 63 "두 곳 다": 공정 넷이 실제로 다 끝났는데 제작 완료 전인 생산 주문 — 검수 파트 계정의 완료 검수 카드(날짜 판 · '내 공정' 오늘 끝낸 것)에
  [제작 완료](되돌릴 수 있는 카드는 [검수 완료 취소][제작 완료] 한 층 · 카드 키 그대로), 작업 시트에도 [제작 완료]. 섞인 주문은 자기 공장만
  [N공장 제작 완료]. 다른 주문 전체 단추(제작 시작 · 취소 · 보류)는 계속 반장 · 관리자만. 0/4 주문 · 보류 주문 · 재단 · 엣지 · 조립 계정 ·
  반장 · 관리자 카드에는 새 단추 0(대조군).
* 2공장 창 글: 다른 공장이 공정을 다 끝냈고 공장 완료만 안 눌렀으면 "1공장은 아직 제작 완료 전이에요"(전엔 "아직 제작 중이에요").
* 답 64 "한 번 더 묻기": 공정 0/4 시트의 [제작 완료] 물음 글 = "공정이 하나도 완료되지 않았어요. 그래도 제작 완료할까요?"(서버는 11-21 결정대로
  막지 않는다 — 200).

되돌리면 실패: 검수 카드에 [제작 완료]가 없음 · 작업 시트에 [제작 완료]가 없음 · 2공장 검수 계정에 [2공장 제작 완료]가 없음 · 남의 공장 단추가
보임 · 0/4 · 보류 · 다른 파트 · 반장 카드에 단추가 생김 · JS 가 다시 그린 칸이 서버와 다름 · 창 글이 "제작 중" · 0/4 물음이 그대로.
이름 · 번호는 모두 지어낸 값이다.
"""
from __future__ import annotations

import copy

from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from foms.services.production.part_constants import WORK_PART_KEYS
from models import Order
from tests.domains.test_production_multi_holder_board import _act, _card, _node, _page, cohort  # noqa: F401
from tests.support import production_words_complete as complete_words, production_words_work as work_words
from tests.support.production_factory_seed import HOME_NONE, PART_NONE, TABLET, factory_user, mixed_order, put_mark, set_cookies, set_factory_done
from tests.support.production_home_step_panel_seed import add_order, get_html
from tests.support.production_open_sheet import SHEET
from tests.support.production_part_claim_seed import HOME_MINE, login, mark

PARTS = WORK_PART_KEYS  # 엣지는 보기 전용(2026-12-10) — 공정 칸 · 완료 판정에 안 든다
FINISH = 'data-pp-act="finish"'
SHEET_DONE = 'data-tablet-sheet-action="production-complete"'


def _all_done(seed, sheets, who, *, inspect=True) -> None:
    for j in sheets:
        for part in PARTS if inspect else PARTS[:2]:
            put_mark(seed, j, part, "DONE", who)


def _sheet(client, oid: int) -> str:
    set_cookies(client, TABLET)
    page = get_html(client, f"{SHEET}/{oid}")
    return page.split('class="foms-prod-page__foot"', 1)[1].split('class="foms-prod-page__statusrow"', 1)[0]


def _hold(oid: int) -> None:
    order = db_session.get(Order, oid)
    sd = copy.deepcopy(order.structured_data)
    sd["production"]["hold"] = {"active": True, "reason": "자재 기다림"}
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()


# --------------------------------------------------------------------------- #
# 도면 카드 — 검수 파트 계정만, 공정 셋(재단 · 조립 · 검수)이 다 끝난 생산 주문만
# --------------------------------------------------------------------------- #
def test_검수_카드에_제작_완료가_보이고_다른_사람에게는_없다(client, cohort, tmp_path) -> None:  # noqa: F811
    han, oh = factory_user("한검수", part="inspect"), factory_user("오검수", part="inspect")
    ready, zero, half, held = mixed_order(2, f2=()), mixed_order(2, f2=()), mixed_order(2, f2=()), mixed_order(2, f2=())
    _all_done(ready, (0,), han)
    _all_done(ready, (1,), oh)  # 둘째 장은 남이 끝냄 — 되돌릴 수 없는 카드 = [완료 글][제작 완료]
    _all_done(half, (0,), han)
    _all_done(half, (1,), han, inspect=False)  # 검수 한 장 남음 — 아직
    _all_done(held, (0, 1), han)
    _hold(held.id)
    board = _page(client, han)
    mine, other = _act(_card(board, ready.keys[0])), _act(_card(board, ready.keys[1]))
    assert mine.strip() == (f'<span class="fph-wi pp-act pp-st-done pp-not-done">{work_words.done("inspect")} · 한검수</span><div class="pp-two is-mine pp-mkdone pp-only-done">'
                            f'<button type="button" class="foms-prod-home__btn pp-release" data-pp-act="undo">{work_words.done("inspect")}&nbsp;취소</button>'
                            f'<button type="button" class="fph-qr__done pp-act pp-fin is-pair" data-pp-act="finish">{complete_words.COMPLETE}</button></div></div>')
    assert other.strip() == (f'<div class="pp-two is-mine pp-mkdone"><span class="fph-wi pp-act pp-st-done">{work_words.done("inspect")} · 오검수</span>'
                             f'<button type="button" class="fph-qr__done pp-act pp-fin is-pair" data-pp-act="finish">{complete_words.COMPLETE}</button></div></div>')
    for seed in (zero, half, held):  # 0/4 · 검수 남음 · 보류 — 대조군
        for key in seed.keys:
            assert FINISH not in _card(board, key), (seed.id, key)
    assert board.count(FINISH) == 2
    # '내 공정' 오늘 끝낸 것(쓰기 없는 카드)에도 — 같은 조각
    flow = _page(client, han, HOME_MINE)
    done = flow.split("data-flow-done", 1)[1]
    assert done.count(FINISH) == 1 and "검수 완료&nbsp;취소" not in done
    # 서버가 그린 칸 = JS 가 다시 그린 칸(날짜 판 · '내 공정')
    for name, html in (("board", board), ("mine", flow)):
        page = tmp_path / f"{name}.html"
        page.write_text(html, encoding="utf-8")
        out = _node(page, {"steps": [{"do": "parity"}]})["out"][0]
        assert out["diffs"] == [] and out["cards"] > 0, (name, out["diffs"])
    # 대조군 — 재단 · 엣지 · 조립 계정, 반장 · 관리자의 검수 판
    for who, url in ((factory_user("김재단", part="cut"), PART_NONE), (factory_user("박엣지", part="edge"), PART_NONE),
                     (factory_user("최조립", part="assemble"), PART_NONE),
                     (factory_user("박반장", lead=True), HOME_NONE + "&tab=parts&part=inspect"),
                     (factory_user("정관리", role="ADMIN", team=None), HOME_NONE + "&tab=parts&part=inspect")):
        assert FINISH not in _page(client, who, url), who.name


def test_검수_카드_제작_완료를_누르면_묻고_제작_완료_API(client, cohort, tmp_path) -> None:  # noqa: F811
    han = factory_user("한검수", part="inspect")
    seed = mixed_order(2, f2=())
    _all_done(seed, (0, 1), han)
    page = tmp_path / "han.html"
    page.write_text(_page(client, han), encoding="utf-8")
    login(client, han)
    reply = client.post(f"/api/orders/{seed.id}/production/complete", json={})
    assert reply.status_code == 200, reply.get_json()
    res = _node(page, {"posts": [reply.get_json()], "steps": [{"do": "click", "key": seed.keys[0], "act": "finish"}, {"do": "timers"},
                                                             {"do": "run"}]})
    modal = res["out"][0]["modal"]
    assert modal["title"] == complete_words.COMPLETE_ASK and modal["run"]["text"] == complete_words.COMPLETE and modal["close"] == "나중에"
    assert modal["body"] == "가짜고객 #%d · 도면 2장이 모두 완료됐어요. 제작 완료하면 시공 대기로 넘어가요." % seed.id
    assert modal["run"]["locked"] is True  # 0.8초 잠금(마지막 장 물음과 같다)
    assert [(c["method"], c["url"], c["body"]) for c in res["calls"]] == [("POST", f"/api/orders/{seed.id}/production/complete", {})]
    assert res["out"][2]["status"].startswith("제작 완료했어요")


def test_2공장_검수_카드는_자기_공장_제작_완료만(client, cohort, tmp_path) -> None:  # noqa: F811
    one, two = factory_user("한검수", part="inspect"), factory_user("강검수", factory=2, part="inspect")
    seed = mixed_order(3, f2=(2,))
    _all_done(seed, (2,), two)  # 2공장 장 끝 · 1공장 장은 아직
    board = _page(client, two)
    assert _act(_card(board, seed.keys[2])).count('data-pp-act="finish">2공장 제작 완료</button>') == 1
    assert board.count(FINISH) == 1
    assert FINISH not in _page(client, one)  # 1공장 검수 계정 — 1공장 장이 안 끝남
    page = tmp_path / "two.html"
    page.write_text(board, encoding="utf-8")
    login(client, two)
    reply = client.post(f"/api/orders/{seed.id}/production/factory-done", json={"factory": 2, "done": True})
    assert reply.status_code == 200, reply.get_json()
    res = _node(page, {"posts": [reply.get_json()], "steps": [{"do": "parity"}, {"do": "click", "key": seed.keys[2], "act": "finish"},
                                                             {"do": "timers"}, {"do": "run"}]})
    assert res["out"][0]["diffs"] == []
    modal = res["out"][1]["modal"]
    assert modal["title"] == f"2공장 {complete_words.COMPLETE_ASK}" and modal["run"]["text"] == f"2공장 {complete_words.COMPLETE}"
    assert "1공장은 아직 제작 중이에요." in modal["body"]
    assert [(c["url"], c["body"]) for c in res["calls"]] == [(f"/api/orders/{seed.id}/production/factory-done", {"factory": 2, "done": True})]


# --------------------------------------------------------------------------- #
# 2공장 창 글
# --------------------------------------------------------------------------- #
def test_다른_공장이_공정을_다_끝냈으면_제작_완료_전이라고_말한다(client) -> None:
    one, two = factory_user("한검수", part="inspect"), factory_user("강검수", factory=2, part="inspect")
    seed = mixed_order(3, f2=(2,))
    _all_done(seed, (0, 1), one)  # 1공장 공정 셋 끝 — [1공장 제작 완료]만 안 누름
    _all_done(seed, (2,), two, inspect=False)
    login(client, two)
    assert mark(client, seed, 2, "inspect", "take", "none").status_code == 200
    ready = mark(client, seed, 2, "inspect", "done", "need").get_json()["data"]["factory_ready"]
    assert ready["message"] == "2공장 도면 1장이 모두 완료됐어요. 1공장은 아직 제작 완료 전이에요."
    set_factory_done(seed.id, 1, seed.keys[:2])  # 대조군 — 이미 완료했으면 지금 글 그대로
    login(client, two)
    assert mark(client, seed, 2, "inspect", "undo", "done").status_code == 200
    ready = mark(client, seed, 2, "inspect", "done", "need").get_json()["data"]["factory_ready"]
    assert ready["message"] == "2공장 도면 1장이 모두 완료됐어요. 1공장은 이미 완료했어요. 제작 완료하면 시공 대기로 넘어가요."


# --------------------------------------------------------------------------- #
# 작업 시트 — 검수 파트 계정의 [제작 완료] · [N공장 제작 완료]
# --------------------------------------------------------------------------- #
def test_검수_파트_계정_작업_시트_제작_완료(client) -> None:
    han = factory_user("한검수", part="inspect")
    making = add_order("정하늘", 2, done=PARTS, pngs=0).id
    zero = add_order("윤봄", 2, pngs=0).id
    held = add_order("서가을", 2, done=PARTS, hold="자재 기다림", pngs=0).id
    login(client, han)
    foot = _sheet(client, making)
    assert foot.count(SHEET_DONE) == 1 and "foms-prod-page__btn--pri" in foot.split(SHEET_DONE)[0].rsplit("<button", 1)[1]
    for btn in ("production-cancel", "production-hold", "production-start"):  # 다른 주문 전체 단추는 반장 · 관리자만(답 46 · 54)
        assert f'data-tablet-sheet-action="{btn}"' not in foot, btn
    assert SHEET_DONE not in _sheet(client, zero) and SHEET_DONE not in _sheet(client, held)  # 0/4 · 보류 — 대조군
    for who in (factory_user("김재단", part="cut"), factory_user("박엣지", part="edge"), factory_user("최조립", part="assemble")):
        login(client, who)
        assert SHEET_DONE not in _sheet(client, making), who.name
    login(client, factory_user("박반장", lead=True))  # 반장은 0/4 에도 지금처럼(파란 단추 — 누르면 한 번 더 묻는다)
    foot = _sheet(client, zero)
    assert foot.count(SHEET_DONE) == 1 and 'data-tablet-sheet-action="production-cancel"' in foot


def test_2공장_검수_파트_계정_작업_시트는_자기_공장_단추만(client) -> None:
    one, two = factory_user("한검수", part="inspect"), factory_user("강검수", factory=2, part="inspect")
    seed = mixed_order(3, f2=(2,))
    _all_done(seed, (2,), two)
    login(client, two)
    foot = _sheet(client, seed.id)
    assert foot.count('data-foms-sheet-factory="2"') == 1 and "data-foms-sheet-factory=\"1\"" not in foot and SHEET_DONE not in foot
    assert '<em class="foms-fac foms-fac--2">2공장</em> 제작 완료</b>' in foot and "완료 취소" not in foot
    login(client, one)
    assert "data-foms-sheet-factory=" not in _sheet(client, seed.id)  # 1공장 장이 안 끝남
    login(client, factory_user("이재단", factory=2, part="cut"))
    assert "data-foms-sheet-factory=" not in _sheet(client, seed.id)  # 재단 계정 — 대조군
    # 1공장이 이미 공장 완료 → 남은 공장이 내 공장 하나 = [제작 완료](마지막)
    _all_done(seed, (0, 1), one)
    set_factory_done(seed.id, 1, seed.keys[:2])
    login(client, two)
    foot = _sheet(client, seed.id)
    assert foot.count(SHEET_DONE) == 1 and "data-foms-sheet-factory=" not in foot


# --------------------------------------------------------------------------- #
# 0/4 한 번 더 묻기(답 64)
# --------------------------------------------------------------------------- #
def test_공정_0_4_제작_완료_물음_글(client) -> None:
    from pathlib import Path

    js = (Path(__file__).resolve().parents[2] / "static/js/foms/tablet-domain-sheets.js").read_text(encoding="utf-8")
    body = js.split("function productionComplete(orderId, btn) {", 1)[1].split("\n  }\n", 1)[0]
    assert '"공정이 하나도 완료되지 않았어요. 그래도 제작 완료할까요?"' in body and '"제작을 완료할까요?"' in body
    assert 'querySelector("[data-foms-sheet-steps-count]")' in body and "/^0\\//.test(" in body and "confirm(" not in body
    # 서버는 막지 않는다(11-21 결정) — 도면 없는 · 있는 주문 둘 다 0/4 시트 "공정 0/3" 그대로(엣지는 보기 전용이라 칸이 셋) · 제작 완료 200
    login(client, factory_user("박반장", lead=True))
    for pngs in (0, 2):
        oid = add_order(f"강단비{pngs}", 2, pngs=pngs).id
        set_cookies(client, TABLET)
        page = get_html(client, f"{SHEET}/{oid}")
        assert "<small data-foms-sheet-steps-count>0/3</small>" in page and SHEET_DONE in page, pngs
        assert client.post(f"/api/orders/{oid}/production/complete", json={}).status_code == 200, pngs
