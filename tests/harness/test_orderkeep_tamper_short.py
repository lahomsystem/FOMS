"""'셸이 장부를 건드림'을 판정으로 못 닫을 때의 안내와 알림 시험(12-13 Fable 최종 검토).

gate_log 가 깨졌을 때 "다시 불러 주세요"가 아니라 사람이 확인하고 `short` 로 빼라고 알림 ·
0줄 보고 뒤 다시 보고가 빼기만 했을 때 알림이 한 줄. 장치 · 도우미는 `test_orderkeep_judge_tamper.py` 의 것을 쓴다.
"""

from __future__ import annotations

from test_orderkeep_judge_stop import _empty_report
from test_orderkeep_judge_tamper import (  # noqa: F401 — env · clock 은 pytest 장치
    CARD,
    SID,
    add_tamper,
    clock,
    env,
    gate_tamper,
    judge_call,
    report,
    status,
    verdict,
    verdict_items,
)

import order_ledger as ol
from orderkeep import judge_stop, nudge


def test_broken_gate_log_refuses_pass_and_points_to_short(env):
    """gate_log 가 깨졌으면 다시 불러도 안 풀리므로 '잠시 뒤 다시'가 아니라 사람이 확인한 뒤 `short` 로 빼라고 한다."""
    gate_tamper("_log/x.jsonl")
    ol.head_path(ol.tasks_root() / "_log" / "gate_log.jsonl").unlink()
    judge_call([])
    out = judge_stop.handle(report(env, [verdict(4)]))
    msg = out["systemMessage"]
    assert "다시 불러도 그대로입니다" in msg and "잠시 뒤" not in msg
    assert "task_card.py short <번호> --pick <답 번호>" in msg
    assert verdict_items(auto="tamper") == [] and status(env, 4) == ("tamper", "안 봄")


def test_redo_after_empty_report_that_only_drops_is_one_line(env):
    """0줄 보고 뒤 같은 일꾼의 다시 보고가 한 줄도 못 적고 빼기만 했으면, 다시 보고에 대한 알림은 '빼고 못 적음' 한 줄뿐이다."""
    add_tamper("_sessions/x/edits.jsonl")
    judge_call([4])
    judge_stop.handle(_empty_report(env))
    judge_stop.handle(report(env, [verdict(4)]))
    assert verdict_items() == []
    gate = ol.read(ol.tasks_root() / "_log" / "gate_log.jsonl")
    assert [r for r in gate if r.get("rule") == judge_stop.RECORDED_RULE] == []
    lines = [text for text, _ in nudge.judge_skip_lines(SID, set())]
    redo = [t for t in lines if "진짜 장부나 비교 보고서" in t]
    assert len(redo) == 1 and redo[0].startswith("판정 일꾼의 보고를 카드에 옮겨 적지 않았습니다")
    assert not any("다시 보고했습니다" in t for t in lines) and CARD in redo[0]


def _gate_writes(tree) -> list[tuple[int, set[str]]]:
    """`gate_log.jsonl` 에 `gate` 줄을 쓰는 호출(`ol.append(... "gate" ...)` · `log_gate(...)`)의 (줄, 칸 이름들)."""
    import ast

    out = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        name = getattr(node.func, "attr", getattr(node.func, "id", ""))
        args = node.args
        gate = (name == "append" and len(args) > 1 and isinstance(args[1], ast.Constant) and args[1].value == "gate"
                and "gate_log.jsonl" in ast.unparse(args[0]))
        if gate or name == "log_gate":
            out.append((node.lineno, {k.arg for k in node.keywords if k.arg}))
    return out


def test_every_gate_row_field_is_in_the_ledger_table():
    """gate 줄에 쓰는 칸 이름은 모두 장부 표(`LINE_KINDS`)에 있어야 한다 — 표가 칸 이름의 정본이다."""
    import ast
    from pathlib import Path

    root = Path(ol.__file__).resolve().parents[2]
    allowed = set(ol.LINE_KINDS["gate_log.jsonl"]["gate"]) | set(ol.COMMON_FIELDS) | {"device", "rule"}
    files = sorted((root / ".claude" / "hooks" / "orderkeep").glob("*.py")) + sorted((root / "tools" / "harness").glob("*.py"))
    missing = []
    for path in files:
        for line, fields in _gate_writes(ast.parse(path.read_text(encoding="utf-8"))):
            missing += [f"{path.name}:{line} {f}" for f in sorted(fields - allowed)]
    assert missing == []
