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

from foms.services.production import mark_crew as mc
from tests.domains.test_production_restart_card_1201 import HOME, MINE, _board_card, _ctx, _mine_cards, _press, _send, cohort  # noqa: F401
from tests.support.drawing_fix_transfer_seed import key, login, make_order, quiet, team  # noqa: F401  quiet · team = 준비물
from tests.support.production_part_claim_seed import HISTORY, make_user, row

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
