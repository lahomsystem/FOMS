"""AI 시험 흔들림 셈(설계서 2026-12-14-ai-eval-noise-fixes 2.5) — 합성 다섯 번 결과를 손셈과 맞춘다. DB 에 붙지 않는다.

문제 여섯 개(1~6) · 세 번씩 푼 다섯 번의 통과 횟수(손셈 기준):

    시험   1  2  3  4  5  6  총점
    61     3  3  0  2  1  0   9
    63     3  3  0  3  1  1  11
    64     3  3  0  2  2  0  10
    65     3  3  0  2  1  0   9
    66     3  2  0  3  1  0   9
"""

from __future__ import annotations

import importlib.util
import json
import pathlib

import pytest

from tests.support.ai_staff_paths import evals, evals_band, evals_view

ROOT = pathlib.Path(__file__).resolve().parents[2]
TABLE = {61: (3, 3, 0, 2, 1, 0), 63: (3, 3, 0, 3, 1, 1), 64: (3, 3, 0, 2, 2, 0), 65: (3, 3, 0, 2, 1, 0), 66: (3, 2, 0, 3, 1, 0)}


def _run(run_id, counts, key="k1", excluded=None, **more):
    run = {"id": run_id, "status": evals.DONE, "judge": evals.JUDGE_VERSION, "repeats": 3, "set_key": key,
           "case_marks": {str(i): n for i, n in enumerate(counts, start=1)}}
    if excluded is not None:
        run["excluded"] = excluded
    return {**run, **more}


def _five():
    return [_run(run_id, counts) for run_id, counts in TABLE.items()]


# 새 결과: 1번 아래(2 < 3) · 3번 위(1 > 0) · 5번 위(3 > 2) 이고 나머지는 폭 안이다
NEW = (2, 3, 1, 3, 3, 0)


def test_band_counts_match_the_hand_count():
    band = evals_band.compare(_run(70, NEW), _five())
    assert (band.base_runs, band.common) == (5, 6)
    assert (band.better, band.worse, band.dropped) == (("3", "5"), ("1",), ())
    assert (band.total_new, band.total_base) == (12, 9.6) and band.diff == 2.4 and band.within_noise
    assert band.base_sd == pytest.approx(0.894427, abs=1e-5)
    assert band.majority_new == 4 and band.majority_base == (3, 3, 4, 3, 3)


def test_a_big_total_gap_is_outside_the_noise():
    band = evals_band.compare(_run(70, (3, 3, 3, 3, 3, 3)), _five())
    assert (band.total_new, band.diff, band.within_noise) == (18, 8.4, False)
    assert (band.better, band.worse) == (("3", "5", "6"), ())
    edge = evals_band.compare(_run(70, (3, 3, 1, 3, 2, 1)), _five())  # 총점 13 - 9.6 = 3.4 — 안
    assert (edge.diff, edge.within_noise) == (3.4, True)


def test_effect_needs_the_gap_and_at_most_one_worse():
    band = evals_band.compare(_run(70, NEW), _five())  # 좋아짐 2 · 나빠짐 1
    assert evals_band.effect(band, 1) and not evals_band.effect(band, 2)
    two_worse = evals_band.compare(_run(70, (2, 1, 3, 3, 3, 0)), _five())  # 좋아짐 2(3 · 5) · 나빠짐 2(1 · 2)
    assert (len(two_worse.better), len(two_worse.worse)) == (2, 2)
    assert not evals_band.effect(two_worse, 0)
    clean = evals_band.compare(_run(70, (3, 3, 3, 3, 3, 3)), _five())
    assert evals_band.effect(clean, 3) and not evals_band.effect(clean, 4)  # 좋아짐 3 · 나빠짐 0


def test_leave_one_out_counts_false_moves_per_run():
    moves = {run_id: (len(band.better), len(band.worse)) for run_id, band in evals_band.leave_one_out(_five())}
    # 63 은 6번이 나머지 넷의 폭 0~0 위(1), 64 는 5번이 폭 1~1 위(2), 66 은 2번이 폭 3~3 아래(2)
    assert moves == {61: (0, 0), 63: (1, 0), 64: (1, 0), 65: (0, 0), 66: (0, 1)}
    assert evals_band.leave_one_out(_five()[:2]) == [(61, None), (63, None)]  # 하나를 빼면 한 번뿐 — 폭이 없다


def test_excluded_numbers_leave_both_sides():
    # 새 결과가 1번을 뺐다 — 나빠짐이 사라진다
    band = evals_band.compare(_run(70, NEW, excluded=[1]), _five())
    assert (band.common, band.better, band.worse, band.dropped) == (5, ("3", "5"), (), ("1",))
    # 기준선 시험 하나가 3번을 뺐다(번호가 글이어도 같다) — 좋아짐 하나가 사라지고 합계도 3번을 뺀다
    base = [*_five()[:4], _run(66, TABLE[66], excluded=["3"])]
    band = evals_band.compare(_run(70, NEW), base)
    assert (band.common, band.better, band.worse, band.dropped) == (5, ("5",), ("1",), ("3",))
    assert band.total_new == 11 and band.total_base == 9.6 - 0.0  # 3번은 기준선 쪽 횟수가 모두 0
    # 양쪽이 뺀 번호는 한 번만 센다
    band = evals_band.compare(_run(70, NEW, excluded=[1, 3]), base)
    assert (band.dropped, band.common, len(band.better), len(band.worse)) == (("1", "3"), 4, 1, 0)
    for bad in ("1", [None, True, "x", 2.5], {"a": 1}):
        assert evals_band.excluded_of({"excluded": bad}) == frozenset()
    assert evals_band.excluded_of({"excluded": [1, "2", True]}) == {"1", "2"} and evals_band.excluded_of({}) == frozenset()


def test_baseline_needs_the_same_set_judge_repeats_and_a_finished_run():
    new = _run(70, NEW)
    history = [*_five(), _run(60, TABLE[61], key="other"), _run(59, TABLE[61], judge=5), _run(58, TABLE[61], repeats=1),
               _run(57, TABLE[61], status=evals.RUNNING), {"id": 56, "status": evals.DONE, "set_key": "k1", "judge": 6},
               _run(70, TABLE[61])]  # 마지막은 새 결과 자신
    assert [run["id"] for run in evals_band.baseline_of(new, history)] == [61, 63, 64, 65, 66]
    assert evals_band.baseline_of({**new, "set_key": None}, history) == []
    assert evals_band.compare(new, _five()[:1]) is None and evals_band.compare({"id": 1}, _five()) is None


def test_view_phrase_uses_the_band_and_falls_back_to_the_pair_phrase():
    new, history = _run(70, NEW, excluded=[1]), list(reversed(_five()))  # 새 것부터
    assert evals_view._band_phrase(new, history) == (
        "같은 문제로 본 지난 시험 5번과 견주면 늘 보던 폭을 넘어 좋아진 문제 2개 · 나빠진 문제 0개. 뺀 문제 1개")
    assert evals_view._band_phrase(_run(70, NEW), history).endswith("좋아진 문제 2개 · 나빠진 문제 1개")
    one = history[:1]  # 기준선이 한 번뿐 — 지금 구절 그대로
    old = evals_view._pair_phrase(new, one[0])
    assert old.startswith("지난번과 같은 문제 — 좋아짐 ") and evals_view._band_phrase(new, one) == old
    assert evals_view._band_phrase(new, []) == ""
    assert evals_view._band_phrase(_run(70, NEW), [_run(66, TABLE[66], key="other")] * 3) == ""



def test_past_row_on_screen_uses_the_band_phrase():
    """화면 '지난 상담' 줄이 흔들림 폭 구절을 쓴다(2026-12-15 사장님 "이 문구로 바꾸기") — 기준선이 모자라면 옛 구절."""
    part = {evals_view.SET_PAST: {"total": 6, "done": 6, "passed": 3, "right_handoff": 0}}
    new, history = _run(70, NEW, **part), [{**run, **part} for run in reversed(_five())]
    text = evals_view._past_row(new, False, history[0], "", history)["text"]
    assert "같은 문제로 본 지난 시험 5번과 견주면" in text and "지난번과 같은 문제" not in text
    alone = evals_view._past_row(new, False, history[0], "")["text"]  # 기준선 한 번(바로 앞 시험)뿐
    assert "지난번과 같은 문제 — 좋아짐 " in alone

def _script():
    spec = importlib.util.spec_from_file_location("ai_eval_compare", ROOT / "scripts" / "ops" / "ai_eval_compare.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_script_reads_a_file_and_prints_the_same_counts(tmp_path, capsys):
    path = tmp_path / "runs.json"
    path.write_text(json.dumps({"runs": [*_five(), _run(70, NEW)]}), encoding="utf-8")
    script = _script()
    assert script.main(["--file", str(path), "--threshold", "1"]) == 0
    out = capsys.readouterr().out
    assert "기준선: 66, 65, 64, 63, 61" in out and "확실히 좋아짐 2개 3,5 / 확실히 나빠짐 1개 1" in out
    assert "차이 +2.4(흔들림 안)" in out and "효과 판정(문턱 1): 효과 있음" in out and "좋아진 문제 2개 · 나빠진 문제 1개" in out
    assert script.main(["--file", str(path), "--run", "70", "--base", "61,63,64", "--leave-one-out"]) == 0
    out = capsys.readouterr().out
    assert "시험 63: 거짓 좋아짐 2 4,6" in out and "시험 61: 거짓 좋아짐 0 " in out
    assert script.main(["--file", str(path), "--run", "63"]) == 1  # 앞선 기준선 하나(61) — 폭이 없다
    assert "2번 미만" in capsys.readouterr().out


def test_added_tally_never_moves_the_band_or_the_past_row():
    """덧붙인 문제(``added``)가 결과 줄에 있어도 기준선 견주기 · '지난 상담' 줄은 고정 묶음만으로 센다(설계서 2026-12-15-ai-eval-grow 3.2)."""
    added = {"added": {"total": 12, "done": 12, "passed": 1}}
    part = {evals_view.SET_PAST: {"total": 6, "done": 6, "passed": 3, "right_handoff": 0}}
    plain_new, plain_history = _run(70, NEW, **part), [{**run, **part} for run in reversed(_five())]
    grown_new, grown_history = {**plain_new, **added}, [{**run, **added} for run in plain_history]
    assert evals_band.compare(grown_new, grown_history) == evals_band.compare(plain_new, plain_history)
    assert [r["id"] for r in evals_band.baseline_of(grown_new, grown_history)] == [66, 65, 64, 63, 61]
    assert evals_view._past_row(grown_new, False, grown_history[0], "", grown_history) == evals_view._past_row(
        plain_new, False, plain_history[0], "", plain_history)
