"""상담 AI 시험 문제 늘리기 — 운영 전 검토(2026-12-15)에서 나온 고침의 시험.

설계서 docs/specs/2026-12-15-ai-eval-grow-from-corrections_SPEC.md 3장(판정을 못 받은 것 · 물린 후보 · 돈 상한 · 40개 상한).
도움 함수와 ``grow`` 준비물은 test_ai_staff_eval_grow.py 의 것을 그대로 쓴다.
"""

from __future__ import annotations

from db import db_session
from tests.support.ai_staff_paths import evals_grow
from tests.domains.test_ai_staff_eval_grow import FAIL, PASS, _added, _judge, _pool, _run, _turn, grow  # noqa: F401 — grow 는 준비물


def test_an_unexpected_error_closes_the_day(grow):
    _turn(1)
    result = _run(_judge(default=(RuntimeError("뜻밖"),)))
    assert result == {"error": "RuntimeError"} and evals_grow.read_pool(db_session)["done"] is True
    assert _run(_judge(default=(PASS, PASS))) == {"off": "day_done"}


def test_a_full_added_list_mid_run_waits_for_the_owner_instead_of_overflowing(grow):
    row = _turn(1)
    full = list(range(900001, 900001 + evals_grow.ADDED_CAP))

    def fake(run, case):  # 풀이 도중 사장님이 40개를 채웠다
        evals_grow._set_added(db_session, full)  # noqa: SLF001
        db_session.commit()
        return None, False, FAIL

    _run(fake)
    assert _added() == full and _pool()[row] == ("pending", FAIL)


def test_rejected_candidates_survive_the_history_cap():
    """사장님이 물린 후보는 기록 500개 밖으로 밀려도 남는다 — 지워지면 다시 찾아 auto 로 들어간다(2026-12-15 검토)."""
    items = [{"id": 1, "state": "rejected", "code": "x", "at": "t"}]
    items += [{"id": n, "state": "skipped", "code": "pass", "at": "t"} for n in range(2, 2 + evals_grow.HISTORY_CAP + 10)]
    kept = evals_grow._trim(items)  # noqa: SLF001
    assert kept[0]["id"] == 1 and sum(1 for i in kept if i["state"] == "skipped") == evals_grow.HISTORY_CAP
