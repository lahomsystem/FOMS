"""반장 · 관리자 카드에도 "도면 수정 중"은 한 번만(사장님 2026-12-02 답 242 (가), 글자 그대로 "(가) 반장 카드도 한 번만").

선택지 설명: "반장 · 관리자 카드에서도 빨간 표를 빼고 막힌 칸 글만 남깁니다."

답 207 ② 는 파트 직원 카드만 고쳤다(``home_parts.html`` 의 ``said_below`` 가 ``pb.mine`` 일 때만). 반장 · 관리자가 보는 미정 카드도
단추 자리 막힌 칸이 "도면 수정 중"이라 시공일 줄 빨간 표와 같은 말이 두 번 보였다. 이제 누가 보든 막힌 칸이 표와 **같은 말**을
그릴 때만 표를 뺀다. 그대로 두는 것(대조군): 막힌 칸이 없는 카드(읽기만 하는 사람 · 완료한 장)의 표, 막힌 칸과 다른 말 표(보류
카드의 "도면 수정 중"). 카드 단추를 다시 그리는 JS(parts.js renderAct · setBlock)는 단추 칸만 고치고 빨간 표는 안 그린다 —
표는 서버가 그릴 때 한 번뿐이라 같은 규칙이다.

진짜 API(파트 계정 [재단 시작] · [재단 완료] · 도면팀 [수정 시작])로 만든 주문을 진짜 화면(태블릿 도면 카드 판)으로 본다. 되돌리면
실패: 반장 · 관리자 카드에 빨간 표가 다시 서거나, 막힌 칸이 빠지거나, 대조군 카드의 표가 빠짐. 이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

from tests.domains.test_production_changed_sheet_tag_1201 import _on_board
from tests.domains.test_production_part_card_one_revising_1202 import BLOCK, BOARD, REVISING, _card, _fix_start, _press, _tag
from tests.domains.test_production_restart_card_1201 import _html, cohort  # noqa: F401  cohort = 준비물
from tests.support.drawing_fix_transfer_seed import key, make_order, quiet, team  # noqa: F401  quiet · team = 준비물
from tests.support.production_part_claim_seed import make_user, patch_sd


def test_lead_and_admin_cards_say_revising_once(client, cohort, quiet, team):
    lead = make_user("박반장", lead=True)
    oid = make_order(3, assignees=(team.drawer.id,))
    _on_board(oid)
    _fix_start(client, team, oid, "s1")
    for who in (lead, team.admin):
        card = _card(_html(client, who, BOARD), key(oid, "s1"))  # 미정 카드 — 단추 자리 막힌 칸 "도면 수정 중"
        assert BLOCK in card and f">{REVISING}</button>" in card
        assert _tag(card) == []  # 옛: ['도면 수정 중']
        other = _card(_html(client, who, BOARD), key(oid, "s0"))  # 고치지 않는 장 — 표도 막힌 칸도 없음(그대로)
        assert BLOCK not in other and _tag(other) == []


def test_controls_keep_the_tag_when_no_cell_or_other_words(client, cohort, quiet, team):
    oh, lead = make_user("오재단", part="cut"), make_user("박반장", lead=True)
    sales = make_user("영업서", team="SALES", role="MANAGER")
    oid = make_order(3, assignees=(team.drawer.id,))
    _on_board(oid)
    _press(client, oh, oid, key(oid, "s2"), "take", "none")
    _press(client, oh, oid, key(oid, "s2"), "done", "need")  # 도면 3 = 오재단 완료
    _fix_start(client, team, oid, "s1", "s2")
    done = _card(_html(client, lead, BOARD), key(oid, "s2"))  # 반장이 보는 완료 카드 — 막힌 칸 없음 = 표 그대로
    assert BLOCK not in done and _tag(done) == [REVISING]
    seen = _card(_html(client, sales, BOARD), key(oid, "s1"))  # 읽기만 하는 사람 — 단추 칸이 없어 막힌 칸도 없음 = 표 그대로
    assert BLOCK not in seen and _tag(seen) == [REVISING]
    patch_sd(oid, hold={"active": True, "reason": "자재 기다림", "by_name": "박반장"})
    held = _card(_html(client, lead, BOARD), key(oid, "s1"))  # 보류 카드 — 막힌 칸 "보류 · 자재 기다림"은 다른 말 = 표 그대로
    assert 'pp-st-hold" aria-disabled="true"' in held and ">보류 · 자재 기다림</button>" in held
    assert _tag(held) == [REVISING]
