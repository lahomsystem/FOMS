"""파트 직원 카드에 "도면 수정 중"은 한 번만(사장님 2026-12-02 답 207 ②, 글자 그대로 "\"도면 수정 중\" 한 번만").

선택지 설명: "파트 직원 카드에서 빨간 표를 빼고 막힌 칸 글만 남깁니다."

도면팀이 [수정 시작]을 누른 장(답 194 — 빨간 표 "도면 수정 중")은 파트 직원 카드의 막힌 칸도 "도면 수정 중"이라 같은 말이 두 번
보였다(시공일 줄 빨간 표 + 단추 자리 막힌 칸). 파트 직원 카드에서 막힌 칸이 그려질 때만 빨간 표를 뺀다 — 날짜 판 미정 카드 ·
'내 공정' 내 작업 카드([시작 취소] 옆 막힌 칸) 모두. 막힌 칸이 없는 카드(완료한 장)는 표 그대로. 반장 · 관리자 보기 카드도
같은 규칙으로 넓혔다(답 242 (가) — test_production_lead_card_one_revising_1202).

진짜 API(파트 계정 [재단 시작] · [재단 완료] · 도면팀 [수정 시작])로 만든 주문을 진짜 화면(태블릿)으로 본다. 되돌리면 실패: 파트 직원
카드에 빨간 표가 다시 서거나, 막힌 칸이 빠지거나, 대조군 카드의 표가 빠짐. 이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import re

from tests.domains.test_production_changed_sheet_tag_1201 import _on_board
from tests.domains.test_production_restart_card_1201 import HOME, MINE, _html, cohort  # noqa: F401  cohort = 준비물
from tests.support import production_words_work as work_words
from tests.support.drawing_fix_transfer_seed import key, login, make_order, quiet, team  # noqa: F401  quiet · team = 준비물
from tests.support.production_part_claim_seed import ONE, make_user

BOARD = HOME + "?tab=parts"
REVISING = work_words.REVISING_TAG
BLOCK = 'pp-st-revise" aria-disabled="true"'


def _card(html: str, drawing_key: str) -> str:
    at = html.index(f'data-key="{drawing_key}"')
    return html[html.rindex("<article", 0, at):html.index("</article>", at)]


def _tag(card: str) -> list[str]:
    return re.findall(r'<em class="pp-chg">(.*?)</em>', card)


def _press(client, who, oid: int, drawing_key: str, action: str, seen: str) -> None:
    login(client, who)
    res = client.post(ONE, json={"order_id": oid, "drawing_key": drawing_key, "part": "cut", "action": action, "seen": seen})
    assert res.status_code == 200, res.get_json()


def _fix_start(client, team, oid: int, *sheets: str) -> None:
    login(client, team.drawer)
    res = client.post(f"/api/orders/{oid}/drawing/fix/start", json={"targets": [{"key": key(oid, s)} for s in sheets]})
    assert res.status_code == 200, res.get_json()


def test_part_staff_cards_say_revising_once(client, cohort, quiet, team):
    oh = make_user("오재단", part="cut")
    oid = make_order(3, assignees=(team.drawer.id,))
    _on_board(oid)
    _press(client, oh, oid, key(oid, "s0"), "take", "none")  # 도면 1 = 오재단 작업 중('내 공정')
    _fix_start(client, team, oid, "s0", "s1")
    board = _card(_html(client, oh, BOARD), key(oid, "s1"))  # 날짜 판 미정 카드 — 막힌 칸
    assert BLOCK in board and f">{REVISING}</button>" in board
    assert _tag(board) == []  # 옛: ['도면 수정 중']
    mine = _card(_html(client, oh, MINE), key(oid, "s0"))  # '내 공정' 내 작업 카드 — [재단 시작 취소] 옆 막힌 칸
    assert f'data-pp-act="release">{work_words.start("cut")}&nbsp;취소</button>' in mine and BLOCK in mine
    assert _tag(mine) == []  # 옛: ['도면 수정 중']


def test_control_cards_without_a_blocked_cell_keep_the_tag(client, cohort, quiet, team):
    oh, lead = make_user("오재단", part="cut"), make_user("박반장", lead=True)
    oid = make_order(3, assignees=(team.drawer.id,))
    _on_board(oid)
    _press(client, oh, oid, key(oid, "s2"), "take", "none")
    _press(client, oh, oid, key(oid, "s2"), "done", "need")  # 도면 3 = 오재단 완료
    _fix_start(client, team, oid, "s1", "s2")
    done = _card(_html(client, oh, BOARD), key(oid, "s2"))  # 파트 직원 완료 카드 — 막힌 칸 없음 = 표 그대로
    assert BLOCK not in done and _tag(done) == [REVISING]
    for who in (lead, team.admin):  # 반장 · 관리자 보기 카드도 막힌 칸이 있으면 표를 뺀다(답 242 (가) — 옛: 표 그대로, 답 207 ② 는 파트 직원만)
        card = _card(_html(client, who, BOARD), key(oid, "s1"))
        assert BLOCK in card and _tag(card) == []
