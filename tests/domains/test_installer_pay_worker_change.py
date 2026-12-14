"""설치 시공비 — 시공자 바꾸기 · 지우기, 월급 AS 기사님 0원(순수 계산, 사장님 12-14 "시공자 바꾸거나, 아예 삭제 하는것도 해 봐"
· "자동 0원, 추가만 따로").

- 정해 둔 시공자(``WORKER``)는 시공자 칸이 찼어도 그 품목만 그 사람들로 바꾼다(여럿이면 자수를 똑같이 나눈다).
- 시공자를 지운 품목(``cleared``)은 줄도 '시공자 없음'도 없이 :attr:`LinesResult.cleared` 에만 남는다(되돌리기용).
- 지울 때 적어 둔 품목 이름 · 자수가 지금과 다르면 지우기를 쓰지 않는다(예전처럼 시공자 칸을 그대로 쓴다).
- 출고 설정 AS 기사(월급 받는 AS 전담) 줄은 확정이 없으면 저절로 0원으로 닫히고, 확정이 있으면 확정이 이긴다.

단가는 꾸민 숫자다(저장소 공개).
"""
from __future__ import annotations

from fractions import Fraction

from foms.services.installer_pay.item_picks import WorkerPick
from foms.services.installer_pay.lines import (
    REASON_AS_CHECK,
    REASON_NO_WORKER,
    REASON_WORKERS_CHANGED,
    AsConfirm,
    build_lines,
)
from tests.domains._installer_pay_support import AS_DAY, CONFIG, D, M, ROSTER, _as_order, it, od


def _build(orders, picks=(), confirms=()):
    return build_lines(M, list(orders), roster=ROSTER, config=CONFIG, worker_picks=list(picks),
                       as_confirms=list(confirms))


def _pick(*workers, order_id=1, ref="a", name="붙박이장", units="4", cleared=False, entry_id=77):
    return WorkerPick(D, order_id, ref, tuple(workers), name, units, entry_id=entry_id, cleared=cleared)


# ── 시공자 바꾸기 ───────────────────────────────────────
def test_pick_replaces_names_already_in_the_item():
    out = _build([od(1, it("a", 4, ("김일",)))], [_pick("이이")])
    assert [(ln.worker, ln.units, ln.amount) for ln in out.product_lines] == [("이이", Fraction(4), 40_000)]
    line = out.product_lines[0]
    assert line.workers_picked is True and line.worker_pick_entry_id == 77 and line.checks == ()
    assert out.cleared == []


def test_two_picked_names_split_a_one_name_item():
    out = _build([od(1, it("a", 4, ("김일",)))], [_pick("이이", "박삼")])
    assert sorted((ln.worker, ln.units, ln.amount) for ln in out.product_lines) == [
        ("박삼", Fraction(2), 20_000), ("이이", Fraction(2), 20_000)]


def test_picked_names_drop_the_workers_changed_reason():
    """정해 둔 이름은 담당자가 고른 이름이라 'AS 뒤 시공자 바뀜'을 다시 걸지 않는다."""
    order = od(1, it("a", 4, ("김일",)), status="AS", workers_changed=True)
    assert REASON_WORKERS_CHANGED in _build([order]).product_lines[0].checks
    out = _build([order], [_pick("이이")])
    assert [(ln.worker, ln.checks) for ln in out.product_lines] == [("이이", ())]


def test_pick_for_a_changed_item_falls_back_to_the_item_names():
    out = _build([od(1, it("a", 4, ("김일",)))], [_pick("이이", units="9")])
    assert [(ln.worker, ln.workers_picked) for ln in out.product_lines] == [("김일", False)]


# ── 시공자 지우기 ───────────────────────────────────────
def test_cleared_pick_drops_the_line_and_is_listed():
    out = _build([od(1, it("a", 4, ("김일",)), it("b", 3, ("김일",)))], [_pick(cleared=True)])
    assert [(ln.item_ref, ln.worker) for ln in out.product_lines] == [("b", "김일")]
    assert [(c.day, c.order_id, c.item_ref, c.item_name, c.item_units, c.workers, c.entry_id)
            for c in out.cleared] == [(D, 1, "a", "붙박이장", "4", ("김일",), 77)]
    assert out.checks == []


def test_cleared_pick_on_an_empty_item_raises_no_worker_check():
    out = _build([od(1, it("a", 4, ()))], [_pick(cleared=True)])
    assert out.product_lines == [] and out.checks == []
    assert [(c.item_ref, c.workers) for c in out.cleared] == [("a", ())]


def test_cleared_item_is_not_a_visit_for_freight():
    out = _build([od(1, it("a", 4, ("김일",)))], [_pick(cleared=True)])
    assert out.visits == {}


def test_stale_cleared_pick_is_not_applied():
    """지운 뒤 품목 이름이 바뀌었으면 지우기를 쓰지 않는다 — 예전처럼 시공자 칸 사람 줄이 선다."""
    out = _build([od(1, it("a", 4, ("김일",), name="붙박이장 큰 것"))], [_pick(cleared=True)])
    assert [(ln.worker, ln.item_ref) for ln in out.product_lines] == [("김일", "a")]
    assert out.cleared == []


def test_stale_cleared_pick_on_empty_item_brings_back_no_worker_with_old_id():
    out = _build([od(1, it("a", 4, (), name="다른 이름"))], [_pick(cleared=True)])
    assert [(c.reason, c.entry_id) for c in out.checks] == [(REASON_NO_WORKER, 77)]
    assert out.cleared == []


# ── 월급 AS 기사님 ─────────────────────────────────────
def test_salaried_as_technician_line_is_zero_and_closed():
    out = _build([_as_order(as_workers=("최에이", "김일"))])
    got = {ln.worker: (ln.amount, ln.confirmed, ln.checks, ln.salaried) for ln in out.as_lines}
    assert got == {"최에이": (0, True, (), True), "김일": (0, False, (REASON_AS_CHECK,), False)}
    assert ("최에이", AS_DAY) in {(out.names[k], d) for k, d in out.visits}


def test_confirmed_as_visit_still_wins_for_salaried_technician():
    out = _build([_as_order(as_workers=("최에이",))], confirms=[AsConfirm(AS_DAY, 9, "최에이", "최에이", amount=5_000)])
    assert [(ln.worker, ln.amount, ln.confirmed, ln.salaried) for ln in out.as_lines] == [("최에이", 5_000, True, False)]
