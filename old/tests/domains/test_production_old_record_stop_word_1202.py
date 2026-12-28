"""[다시 시작]으로 닫은 옛 도면 작업 기록 글 — "옛 도면 작업 멈춤(이름)"(사장님 2026-12-02 답 196, 글자 그대로
"\"옛 도면 작업 멈춤(이름)\" (Recommended)").

도면이 바뀐 뒤 옛 도면 줄은 다시 시작 카드 · 날짜 탭 새 도면 시작 · 새 도면 그 파트가 끝남(답 104 · 195 — 사건 ``via: 'restart'``)으로 닫힌다.
닫힌 줄이 "옛 도면으로 재단 완료(오재단)"로 보여 다 자르지 않았어도 '완료'로 남았다 → 그렇게 닫힌 줄만 "옛 도면 작업 멈춤(오재단)".
진짜로 완료한 옛 줄은 지금 글 그대로("옛 도면으로 재단 완료(오재단)").

글이 나오는 곳:
* 도면 카드 옛 판 글(``part_board.replaced_info`` — 날짜 탭 도면 보기 · '내 공정' · 반장 '작업 중' · PC 도면 판이 같은 카드 조각).
* 바뀐 기록(``GET /api/production/part-history`` — 작업 시트 [바뀐 기록 보기] · PC 도면 목록 창이 같은 ``renderLog``): 닫은 사건 줄 =
  "오재단 작업 멈춤"(서버 낱말 ``word`` · 이름은 닫힌 몫 사람 — 남이 새 도면을 끝내 닫혔으면 끝낸 사람 이름이 아니다).

닫은 몫은 사람 목록 칸 완료 칸에 표지 ``stopped``(새 DB 열 없음 · 쿼리 0)를 남겨 가린다. 이 고침 전에 닫힌 옛 줄(표지 없음)은 카드에서
지금 글("재단 완료") 그대로다 — 바뀐 기록은 사건 ``via`` 로 가려 옛 사건도 새 글.

되돌리면 실패: 다시 시작 · 날짜 탭 시작 · 남이 끝냄으로 닫힌 줄이 "재단 완료" · 바뀐 기록이 "완료" · 남이 끝냈을 때 끝낸 사람 이름 ·
진짜 완료한 옛 줄까지 "작업 멈춤". 이름은 모두 지어낸 값이다(오재단 · 김재단 · 이재단 · 정하늘).
"""
from __future__ import annotations

import datetime

from sqlalchemy.exc import SQLAlchemyError

from db import db_session
from foms.api.production import part_history as old_history
from foms.areas.production_marks.routes import part_history as new_history
from foms.services.production import mark_crew as mc
from foms.services.production.step_expand import UNKNOWN_FINISHER
from models import OrderEvent, PartnerOrg
from tests.domains.test_production_restart_card_1201 import HOME, MINE, _board_card, _ctx, _mine_cards, _press, _send, cohort  # noqa: F401
from tests.support.drawing_fix_transfer_seed import key, login, make_order, quiet, team  # noqa: F401  quiet · team = 준비물
from tests.support.production_part_claim_seed import HISTORY, make_user, row
from tests.support.production_part_marks_play import old_and_new, own_answers

STOPPED = "옛 도면 작업 멈춤(오재단)"


def _history(client, who, oid: int) -> list[dict]:
    login(client, who)
    resp = client.get(f"{HISTORY}?order_id={oid}&part=cut")
    assert resp.status_code == 200, resp.get_json()
    return resp.get_json()["data"]["items"]


def _old_lines(items: list[dict], old: str) -> list[tuple]:
    return [(i["kind"], i["by_name"], i["word"]) for i in items if i["drawing_key"] == old]


def _seed(client, team):
    """정하늘 도면 3장 — 오재단이 도면 2(s1) 재단 작업 중 → 도면팀이 s1 을 고쳐 보냄(새 key ``s1-v2``)."""
    oh = make_user("오재단", part="cut")
    oid = make_order(3, assignees=(team.drawer.id,))
    _press(client, oh, oid, key(oid, "s1"), "take", "none")
    _send(client, team, oid)
    return oh, oid, key(oid, "s1"), key(oid, "s1-v2")


def test_restart_card_close_reads_stopped_on_cards_and_history(client, cohort, quiet, team):
    oh, oid, old, new = _seed(client, team)
    _press(client, oh, oid, new, "take", "none")  # '내 공정' 다시 시작 카드(= 새 도면 [재단 시작])
    assert row(oid, old, "cut").state == "DONE"
    assert _mine_cards(_ctx(client, oh, MINE))[0]["replaced"]["label"] == STOPPED  # 옛: "옛 도면으로 재단 완료(오재단)"
    lead = make_user("박반장", lead=True)
    assert _board_card(_ctx(client, lead, HOME + "?tab=parts&part=cut"), new)["replaced"]["label"] == STOPPED  # 반장 판도 같은 글
    lines = _old_lines(_history(client, lead, oid), old)
    assert lines == [("take", "오재단", None), ("done", "오재단", "작업 멈춤")]  # 옛: 마지막 줄 낱말 None(화면 '완료')


def test_closed_when_someone_else_finished_names_the_stopped_share(client, cohort, quiet, team):
    """답 195 ② — 김재단이 새 도면을 끝내 오재단 옛 몫이 닫힘: 카드 "작업 멈춤(오재단)" · 바뀐 기록 이름도 오재단(끝낸 김재단 아님)."""
    oh, oid, old, new = _seed(client, team)
    kim = make_user("김재단", part="cut")
    _press(client, kim, oid, new, "take", "none")
    _press(client, kim, oid, new, "done", "need", seen_by=kim.id, seen_me="held")
    closed = row(oid, old, "cut")
    assert closed.state == "DONE" and [m.get("stopped") for m in closed.holders] == [True]
    board = _board_card(_ctx(client, oh, HOME + "?tab=parts"), new)
    assert board["replaced"]["label"] == STOPPED
    assert _old_lines(_history(client, oh, oid), old)[-1] == ("done", "오재단", "작업 멈춤")  # 옛: ("done", "김재단", None)


def test_control_really_finished_old_sheet_keeps_finished_word(client, cohort, quiet, team):
    """대조군: 도면이 바뀌기 전에 진짜로 다 자른 옛 줄은 지금 글 그대로("옛 도면으로 재단 완료(오재단)") · 바뀐 기록도 '완료'(낱말 없음)."""
    oh = make_user("오재단", part="cut")
    oid = make_order(3, assignees=(team.drawer.id,))
    old, new = key(oid, "s1"), key(oid, "s1-v2")
    _press(client, oh, oid, old, "take", "none")
    _press(client, oh, oid, old, "done", "need", seen_by=oh.id, seen_me="held")
    _send(client, team, oid)
    kim = make_user("김재단", part="cut")
    _press(client, kim, oid, new, "take", "none")
    _press(client, kim, oid, new, "done", "need", seen_by=kim.id, seen_me="held")  # 새 도면이 끝나도 옛 줄은 이미 완료 — 안 건드린다
    assert [m.get("stopped") for m in row(oid, old, "cut").holders] == [None]
    board = _board_card(_ctx(client, kim, HOME + "?tab=parts"), new)
    assert board["replaced"]["label"] == "옛 도면으로 재단 완료(오재단)"
    assert _old_lines(_history(client, kim, oid), old) == [("take", "오재단", None), ("done", "오재단", None)]


def test_crew_stopped_mark_survives_reads_and_clears_on_unfinish():
    """사람 목록 칸 표지 — 다시 시작 닫기만 적고(:func:`mark_crew.finish` ``stopped``), 읽기 정규화가 남기고, 완료를 끄면 지운다."""
    now = datetime.datetime(2026, 12, 2, 1, 0)
    crew = [mc.member(31, "오재단", "2026-12-01T00:00:00+00:00"), mc.member(32, "김재단", "2026-12-01T00:10:00+00:00")]
    stopped = mc.finish(crew, 31, by_uid=31, by_name="오재단", now=now, stopped=True)
    plain = mc.finish(crew, 32, by_uid=32, by_name="김재단", now=now)
    assert [mc.is_stopped(m) for m in stopped] == [True, False] and not any(mc.is_stopped(m) for m in plain)
    assert mc._clean(stopped[0])["stopped"] is True and "stopped" not in mc._clean(plain[1])
    assert not any(mc.is_stopped(m) for m in mc.unfinish(stopped))


def _all_kinds_of_events(oid: int, uid: int) -> None:
    """화면이 가려 읽는 기록을 한 줄씩 심는다. 이름이 없는 옛 기록과 모양이 틀린 기록도 넣는다."""
    cut, assemble = {"part": "cut", "key": "K0", "sheet_id": "s0"}, {"part": "assemble", "key": "K1", "sheet_id": "s1"}
    stop = {**cut, "action": "done", "via": "restart", "by_name": "김재단"}
    kim, oh = {"uid": 1, "name": "김재단", "done": True}, {"uid": 2, "name": "오재단"}
    marks = [
        {**cut, "action": "take", "from": "NONE", "to": "NEED", "by_name": "김재단"}, {**cut, "action": "basic"},
        {**cut, "action": "takeover", "from_name": "김재단", "to_name": "오재단", "target_name": "김재단", "holder_name": "오재단",
         "joined_late": 1, "override": True, "trigger": "card"},
        {**assemble, "action": "basic"}, {**assemble, "action": "undo", "from": "BASIC"}, {**assemble, "action": "undo", "from": "DONE"},
        {**assemble, "action": "rework"}, {**assemble, "action": "uncomplete"}, {**cut, "action": "done", UNKNOWN_FINISHER: True, "by_name": "김도면"},
        {**cut, "action": "order_card", "via": "order_card"}, {**cut, "action": "take", "via": "order_card"},
        stop, {**stop, "holders_before": [kim, oh], "holders_after": [kim, {**oh, "done": True}]},
        {**stop, "holders_before": [oh, "글자"], "holders_after": [kim, {**oh, "done": True}, None, {"done": True}]},
        {**stop, "holders_after": [kim, kim]}, {**stop, "by_name": None}, None, [1], {}]
    steps = [{"key": "cut", "done": True, "by_name": "박반장"}, {"key": "cut", "done": False}, {"key": "assemble", "done": True, "via": "sheet"}, None]
    rows = [("PRODUCTION_PART_MARKED", p) for p in marks] + [("PRODUCTION_STEP_CHECKED", p) for p in steps] + [("STAGE_CHANGED", {"part": "cut"})]
    start = datetime.datetime(2026, 12, 1, 1, 0)
    for n, (kind, payload) in enumerate(rows):
        for minute, maker in ((0, uid), (1, None)):
            db_session.add(OrderEvent(order_id=oid, event_type=kind, payload=payload, created_by_user_id=maker,
                                      created_at=start + datetime.timedelta(minutes=2 * n + minute)))
    db_session.commit()


def test_new_history_answers_the_same(client, monkeypatch):
    """기록 종류마다, 거르는 값마다, 보는 사람마다 옛 주소와 새 주소의 답이 같다."""
    org = PartnerOrg(name="가짜협력")
    db_session.add(org)
    db_session.commit()
    who = [make_user("박반장", lead=True), make_user("김재단", part="cut"), make_user("남영업", team="SALES"),
           make_user("협력", role="PARTNER", team=None, partner_org_id=org.id), None]
    oid = make_order(2)
    _all_kinds_of_events(oid, who[1].id)
    asked = [{}, {"part": "cut"}, {"part": "ASSEMBLE"}, {"part": "없음"}, {"key": "K0"}, {"key": "K0", "part": "assemble"}, {"sheet_id": "s1"},
             {"key": "K0", "sheet_id": "s1"}, {"key": "x" * 501}, {"sheet_id": "x" * 65}, {"order_id": "0"}, {"order_id": "글자"},
             {"order_id": 999999}]

    def ask() -> list:
        seen = []
        for person in who:
            with client.session_transaction() as sess:
                sess.clear()
            if person:
                login(client, person)
            for sent in asked:
                resp = client.get(HISTORY, query_string={"order_id": oid, **sent})
                seen.append((resp.status_code, resp.get_json(), resp.headers.get("Cache-Control")))
        return seen

    old, new = old_and_new(client, monkeypatch, ask)
    assert new == old
    assert {seen[0] for seen in old} == {200, 400, 401, 403}
    items = old[0][1]["data"]["items"]
    assert len(items) == 2 * 22  # 옮긴 뒤 비운 기록과 다른 종류의 기록은 빠진다
    assert {"작업 멈춤", "수정 제작 — 미정으로", "완료 취소 — 미정으로", None} < {item["word"] for item in items}
    assert {"오재단", "김재단 · 오재단", "김재단", None} <= {item["by_name"] for item in items}


def test_new_history_says_the_same_when_reading_fails(client, monkeypatch):
    def fail(*_args):
        raise SQLAlchemyError("가짜 오류")

    for code in (old_history, new_history):
        monkeypatch.setattr(code, "fetch_history_events", fail)
    lead = make_user("박반장", lead=True)
    old, new = own_answers(client, "production_part_marks.api_part_history", {"order_id": make_order(1)}, lead.id)
    assert new == old
    assert old[0] == 500 and old[1]["data"] == {"code": "READ_FAILED"}
