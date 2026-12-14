"""기간 보고가 장부를 건드린 줄(`tamper`)과 걷어낸 줄(`rolled-back`)을 세는지 — 설계서 §9.2-3(12-13 Fable 검토 N1).

예전에는 두 줄이 장부에 적히기만 하고 보고 글에 안 나와, 셸이 장부를 건드려도 끝 코드 0(기록이 깨끗하다는 신호 — 사장님께 여쭙고 켜기)이 나왔다.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta

from test_order_report_hook_timing import SID, big_cards_without_ms, env, ol, rep, timed  # noqa: F401 — env 는 시험 준비물

TAMPER = "셸이 장부를 건드림(tamper)"
ROLLED = "덜 붙은 묶음을 걷어냄(rolled-back)"


def _passing() -> None:
    """다른 기준은 다 맞는 기간(끝 코드 0)."""
    big_cards_without_ms()
    for _ in range(20):
        timed("bash_pre", 170)


def test_zero_counts_are_shown_and_pass(env):  # noqa: F811
    _passing()
    lines, code = rep.report(7, "log")
    assert code == 0, lines
    assert f"{TAMPER} 0건 (기준 0건)" in lines and f"{ROLLED} 0건 (기준 0건)" in lines


def test_tamper_in_card_ledger_fails_and_names_file(env):  # noqa: F811
    _passing()
    for _ in range(2):
        ol.append(env / "c0" / "events.jsonl", "tamper", "t", file="_log/hook_ms.jsonl", why="장부 파일이 줄었습니다")
    lines, code = rep.report(7, "log")
    assert code == 1, lines
    assert f"{TAMPER} 2건 (기준 0건)" in lines
    assert "  파일별: _log/hook_ms.jsonl 2" in lines


def test_tamper_in_gate_log_counts_too(env):  # noqa: F811
    """카드 장부가 깨져 gate_log 에 적힌 tamper 도 센다."""
    _passing()
    ol.append(env / "_log" / "gate_log.jsonl", "tamper", "t", session=SID, card="c9", file="c9/events.jsonl",
              why="사슬이 끊겼습니다")
    lines, code = rep.report(7, "log")
    assert code == 1 and f"{TAMPER} 1건 (기준 0건)" in lines, lines


def test_rolled_back_fails(env):  # noqa: F811
    _passing()
    ol.append(env / "_log" / "gate_log.jsonl", "rolled-back", "t", file="c0/events.jsonl", kept=3, dropped=2)
    lines, code = rep.report(7, "log")
    assert code == 1, lines
    assert f"{ROLLED} 1건 (기준 0건)" in lines and "  파일별: c0/events.jsonl 1" in lines


def test_rollback_during_one_report_is_counted_in_same_run(env):  # noqa: F811
    """보고 한 번 안에서 카드 장부의 덜 붙은 묶음이 걷어내지면, 그 회차 보고가 이미 센다(첫 회 0건 · 끝 코드 0 이 아님)."""
    _passing()
    path = env / "c0" / "events.jsonl"
    for _ in range(3):
        ol.append(path, "attached", "t", session=SID)
    lines = path.read_text(encoding="utf-8").splitlines()
    keep = len(lines) - 1
    assert keep >= 1
    fp = [ol.fingerprint(x) for x in lines]
    forged = {"n": keep, "h": fp[keep - 1], "to_n": len(lines) + 1, "to_h": "x", "to_hs": fp[keep:] + ["x"]}
    ol.head_path(path).write_text(json.dumps(forged) + "\n", encoding="utf-8")
    lines_out, code = rep.report(7, "log")
    assert code == 1, lines_out
    assert f"{ROLLED} 1건 (기준 0건)" in lines_out, lines_out


def test_rows_outside_period_are_not_counted(env):  # noqa: F811
    ol.append(env / "c0" / "events.jsonl", "tamper", "t", file="c0/events.jsonl", why="x")
    ol.append(env / "_log" / "gate_log.jsonl", "rolled-back", "t", file="c0/events.jsonl", kept=1, dropped=1)
    lines, _ = rep.report(7, "log", now=datetime.now(ol.KST) + timedelta(days=8))
    assert f"{TAMPER} 0건 (기준 0건)" in lines and f"{ROLLED} 0건 (기준 0건)" in lines
