"""작은 칸의 품목 취소 표는 짧게 "취소 1"(사장님 2026-12-02 답 230 ②, 글자 그대로 "작은 칸은 표 글을 짧게" — 질문 창 설명 "작은 칸에서만
표 글을 \"취소 1\"처럼 짧게 적어 번호와 품목이 보이게 합니다.").

답 218 로 태블릿 날짜 탭(과 도면 카드 판)의 '제작 완료' · '도면 · 컨펌 기다림' 작은 칸 이름 뒤에 빨간 표 "화장대 취소"가 붙었는데, 칸이
좁아 표가 '#번호 · 품목'을 거의 가렸다. 작은 칸에서만 표 글을 "취소 N"(N = 확정 뒤 취소한 품목 수)으로 줄인다. 글은 서버가 짓는다
(``item_cancel_tag.cancel_short`` → 행 ``item_cancel_short``). 큰 날짜 줄 · 도면 카드 · PC 줄(작은 줄 포함) · 인쇄 시트 · 작업 시트는
"화장대 취소" 그대로.

글을 "품목 취소 N"으로 바꿨다(사장님 2026-12-02 답 235 (나), 글자 그대로 "(나) 작은 칸 글을 다르게" — 질문 창 설명 "취소 1" →
"품목 취소 1", "칸이 조금 더 좁아짐"은 사장님이 알고 고르심). 날짜 띠 숫자 아래 "취소 N"(통째로 취소된 주문 수)과 낱말을 가른다 —
띠 글은 그대로(test_production_cancel_pane_1201.py).

품목 취소는 진짜 API 로 한다. 이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

from tests.domains.test_production_item_cancel_more_1202 import PRINT, _chip, _pc_row, _people, _stage
from tests.domains.test_production_item_cancel_tag_1202 import (  # noqa: F401  _cohort = 준비물(새 흐름 셸)
    HOME, PC, TABLET, TAG, UIDS, _cancel, _cohort, _day_row, _get, _iso, _order,
)

SHORT = '<em class="fph-rwk">품목 취소 1</em>'  # 답 235 (나) — 옛: "취소 1"


def test_짧은_표_글() -> None:
    from foms.services.production.item_cancel_tag import cancel_short  # noqa: PLC0415

    assert cancel_short(["화장대"]) == "품목 취소 1"  # 답 235 (나) — 옛: "취소 1"
    assert cancel_short(["화장대", "신발장"]) == "품목 취소 2"
    assert cancel_short([]) == ""


def test_태블릿_작은_칸만_짧게_큰_줄은_그대로(client) -> None:
    lead, sales = _people()
    done, _k1 = _order("완료칸가짜")
    wait, _k2 = _order("기다림칸가짜")
    making, _k3 = _order("만드는가짜")
    _stage(wait, "CONFIRM")
    for oid in (done, wait, making):
        _cancel(client, sales, oid)
    _stage(done, "CONSTRUCTION")
    pane = _get(client, lead, HOME + f"?day={_iso(2)}&view=day")
    assert f'<b class="fph-wi__nm">완료칸가짜</b>{SHORT}<small>#{done} · 붙박이장, 드레스룸</small>' in _chip(pane, done)  # 옛: 화장대 취소
    assert f'<b class="fph-wi__nm">기다림칸가짜</b>{SHORT}<small>#{wait} · 붙박이장, 드레스룸</small>' in _chip(pane, wait)
    assert TAG in _day_row(pane, making)  # 대조군 — 큰 날짜 줄은 "화장대 취소" 그대로
    board = _get(client, lead, HOME + f"?tab=parts&part=cut&day={_iso(2)}", TABLET)  # 도면 카드 판의 작은 칸도 같은 조각
    assert SHORT in _chip(board, done) and SHORT in _chip(board, wait) and "화장대 취소" not in _chip(board, done)
    assert '<em class="pp-chg">화장대 취소</em>' in board  # 대조군 — 도면 카드 표는 그대로


def test_대조군_PC_작은_줄_인쇄는_그대로(client) -> None:
    lead, sales = _people()
    done, _k = _order("PC완료가짜")
    _cancel(client, sales, done)
    _stage(done, "CONSTRUCTION")
    mini = _pc_row(_get(client, lead, HOME + f"?day={_iso(2)}&view=day", PC), done)
    assert '<span class="fpc-pr"><em class="fph-rwk">화장대 취소</em> 붙박이장, 드레스룸</span>' in mini and "취소 1" not in mini
    printed = _get(client, lead, PRINT.format(done))
    assert "<td>화장대</td>" in printed and "취소 1" not in printed


def test_둘을_취소하면_취소_2(client) -> None:
    lead, sales = _people()
    done, _k = _order("둘취소가짜")
    _cancel(client, sales, done, UIDS[2])
    _cancel(client, sales, done, UIDS[1])
    _stage(done, "CONSTRUCTION")
    chip = _chip(_get(client, lead, HOME + f"?day={_iso(2)}&view=day"), done)
    assert f'<em class="fph-rwk">품목 취소 2</em><small>#{done} · 붙박이장</small>' in chip  # 옛: "드레스룸 외 1 취소" → "취소 2"(답 230 ②) → 답 235 (나)
    mini = _pc_row(_get(client, lead, HOME + f"?day={_iso(2)}&view=day", PC), done)
    assert '<em class="fph-rwk">드레스룸 외 1 취소</em>' in mini  # 대조군 — PC 작은 줄은 긴 글 그대로
