"""'다시 시작' 카드에서 같은 말 두 번 — 빨간 "도면 바뀜" 표 빼기(사장님 2026-12-02 답 197, 글자 그대로 "이 카드에서만 빨간 표 빼기 (Recommended)").

'내 공정' 다시 시작 카드(답 98 · 104)에 빨간 "도면 바뀜" 표(``.pp-chg`` — 시공일 줄)와 단추 글 "도면이 바뀌었어요 — 다시 시작"이 함께 보였다 →
이 카드에서만 빨간 표를 뺀다. 단추 글 · 옛 판 글("옛 도면으로 재단 중(오재단)") 그대로, 다른 카드의 "도면 바뀜" 표도 그대로.

되돌리면 실패: 다시 시작 카드에 빨간 표 · 날짜 판(같은 장) · 다른 카드의 표가 빠짐 · 단추 글이 바뀜. 이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import re

from tests.domains.test_production_changed_sheet_tag_1201 import _on_board
from tests.domains.test_production_restart_card_1201 import HOME, MINE, RESTART, _html, _press, _send, cohort  # noqa: F401
from tests.support import production_words_factory as factory_words
from tests.support.drawing_fix_transfer_seed import key, make_order, quiet, team  # noqa: F401  quiet · team = 준비물
from tests.support.production_part_claim_seed import make_user
from tests.support.production_roles import label


def _card(html: str, drawing_key: str) -> str:
    at = html.index(f'data-key="{drawing_key}"')
    return html[html.rindex("<article", 0, at):html.index("</article>", at)]


def _tag(card: str) -> list[str]:
    return re.findall(r'<em class="pp-chg">(.*?)</em>', card)


def _seed(client, team):
    """정하늘 도면 3장(내일 시공) — 오재단이 도면 2(s1) 재단 작업 중 → 도면팀이 s1 을 고쳐 보냄(새 key ``s1-v2`` — 그 장 카드에 '도면 바뀜')."""
    oh = make_user("오재단", part="cut")
    oid = make_order(3, assignees=(team.drawer.id,))
    _on_board(oid)
    _press(client, oh, oid, key(oid, "s1"), "take", "none")
    _send(client, team, oid)
    return oh, oid, key(oid, "s1-v2")


def test_restart_card_has_no_red_changed_tag(client, cohort, quiet, team):
    oh, oid, new = _seed(client, team)
    card = _card(_html(client, oh, MINE), new)
    assert f'data-pp-act="take">{RESTART}</button>' in card  # 단추 글 그대로
    assert f'<span class="pp-replaced">옛 도면으로 {label("cut")} 중(오재단)</span>' in card  # 옛 판 글 그대로
    assert _tag(card) == []  # 옛: ['도면 바뀜']

    board = _card(_html(client, oh, HOME + "?tab=parts"), new)  # 대조군: 같은 장 날짜 판 카드(다시 시작 아님)는 표 그대로
    assert _tag(board) == [factory_words.DRAWING_CHANGED] and RESTART not in board


def test_control_plain_my_steps_card_keeps_tag(client, cohort, quiet, team):
    """대조군: 같은 '내 공정' 화면에서 다시 시작이 아닌 내 작업 카드(바뀐 장을 새로 시작한 카드)는 빨간 표 그대로."""
    oh, oid, new = _seed(client, team)
    _press(client, oh, oid, new, "take", "none")  # 다시 시작 → 보통 내 작업 카드
    card = _card(_html(client, oh, MINE), new)
    assert RESTART not in card and _tag(card) == [factory_words.DRAWING_CHANGED]
