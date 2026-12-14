"""log 기간 보고(order_report) 시험 — 설계서 §9.2 · §3.1-4 · [Q] 끝 문단."""

from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools" / "harness"))

import order_ledger as ol  # noqa: E402
import order_report as rep  # noqa: E402


@pytest.fixture()
def env(tmp_path, monkeypatch):
    root = tmp_path / "tasks"
    gate = tmp_path / "order_gate.json"
    gate.write_text(json.dumps({"mode": "log", "devices": {}, "brief": "start", "mockup_window": 3}),
                    encoding="utf-8")
    monkeypatch.setenv("FOMS_ORDER_TASKS_ROOT", str(root))
    monkeypatch.setenv("FOMS_ORDER_GATE_FILE", str(gate))
    monkeypatch.delenv("FOMS_ORDER_GATE", raising=False)
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "sess0001")
    return root


def gate_row(card, device, rule, ms=50, reasons=("files",), would="deny"):
    ol.log_gate(device, rule, card=card, would=would, did=None, ms=ms, reasons=list(reasons))


def fill_pairs(cards: int, pairs: int, labeled: bool = True) -> None:
    """큰 일 카드 `cards` 건에 걸쳐 서로 다른 짝 `pairs` 개를 적는다.

    `labeled` 면 짝마다 '막아야 맞다' 라벨을 하나 적는다 — 이번 주 막음을 다 갈랐고 헛막음이 없으니 통과다
    (12-14 사장님 답 「다 갈랐고 틀린 게 없으면 통과」). 라벨은 기간 안 막음 짝에 붙은 것만 센다."""
    for i in range(pairs):
        gate_row(f"c{i % cards}", f"dev{i}", f"rule{i}")
        if labeled:
            ol.append(ol.tasks_root() / "_log" / "labels.jsonl", "label", "t", card=f"c{i % cards}",
                      device=f"dev{i}", rule=f"rule{i}", label="right", report="x")


def run(phase="log", days=7):
    return rep.report(days, phase)[1]


def test_reason_tally_counts_only_big_task_reasons(env):
    """사유별 카드 수에는 큰 일 사유 이름만 센다 — 판정 버림 · 다시 보고 적힘 글은 사유가 아니다(검토 10차 3)."""
    gate_row("c0", "edit_pre", "r1", reasons=("files", "mockup"))
    gate_row("c0", "judge_stop", "judge-skip", reasons=("판정 보고에 합격 · 불합격을 매긴 항목이 하나도 없어",))
    gate_row("c1", "judge_stop", "judge-recorded", reasons=("판정 보고를 카드 c1 에 옮겨 적었습니다 — 합격 2",))
    lines = rep.report(7, "log")[0]
    assert "큰 일 사유별 카드 수: files 1, mockup 1" in lines


def test_nine_pairs_is_sample_short(env):
    fill_pairs(3, 9)
    assert run() == 2


def test_ten_pairs_three_cards_passes(env):
    fill_pairs(3, 10)
    assert run() == 0


def test_same_pair_twenty_lines_counts_once(env):
    for _ in range(20):
        gate_row("c0", "edit_pre", "r2")
    assert len(rep.gather(7)["pairs"]) == 1


def test_two_big_cards_is_sample_short(env):
    fill_pairs(2, 12)
    assert run() == 2


def test_old_rows_are_outside_window(env):
    fill_pairs(3, 10)
    later = datetime.now(ol.KST) + timedelta(days=30)
    assert rep.report(7, "log", now=later)[1] == 2


def _label(env, device_rows: int, false_rows: int) -> None:
    """장치 `devL` 의 이번 주 막음 `device_rows` 개를 적고 다 가르되 그중 `false_rows` 개를 헛막음으로 적는다.

    라벨은 기간 안 막음 짝에 붙은 것만 세므로 막음 줄을 먼저 적는다(`fill_pairs` 짝과 안 섞이게)."""
    for i in range(device_rows):
        gate_row("c0", "devL", f"r{i}")
        ol.append(env / "_log" / "labels.jsonl", "label", "t", card="c0", device="devL",
                  rule=f"r{i}", label="false" if i < false_rows else "right", report="x")


def test_false_rate_21_percent_fails(env):
    fill_pairs(3, 10)
    _label(env, 100, 21)
    assert run() == 1


def test_false_rate_20_percent_passes(env):
    fill_pairs(3, 10)
    _label(env, 100, 20)
    assert run() == 0


def test_device_lowered_to_log_is_not_counted(env):
    fill_pairs(3, 10)
    _label(env, 100, 50)
    assert run() == 1
    ol.set_field("devices.devL", "log")
    assert run() == 0


def test_hook_error_fails(env):
    fill_pairs(3, 10)
    ol.log_error("edit_pre", "boom")
    assert run() == 1


def test_slow_hook_fails(env):
    fill_pairs(3, 10)
    for _ in range(20):
        gate_row("c0", "dev0", "rule0", ms=900)
    assert run() == 1


def _ask(session: str, tag: str | None) -> None:
    ol.append(env_root() / "_sessions" / session / "owner.jsonl", "ask", "t",
              tool_use_id=f"u{ol.now_kst()}{tag}", qs=[{"q": "무엇을?"}], tag=tag)


def env_root() -> Path:
    return ol.tasks_root()


def _asks_over_three(env) -> None:
    fill_pairs(3, 10)
    for i in range(3):
        for j in range(4):
            _ask("sess0001", f"[카드 c{i} #{j + 1}]")
    _ask("sess0001", None)  # 표지 없는 "다음 진행" 창
    _ask("sess0001", "[카드 w-light #1]")  # 큰 일이 아닌 카드의 표지


def test_ask_median_counts_only_tagged_and_log_shows_number_only(env):
    _asks_over_three(env)
    lines, code = rep.report(7, "log")
    assert code == 0
    assert any("가운데값 4" in x and "숫자만" in x for x in lines)


def test_ask_median_over_three_fails_only_in_enforce(env):
    _asks_over_three(env)
    assert run("enforce") == 1


def test_enforce_needs_three_big_cards(env):
    fill_pairs(2, 4)
    assert run("enforce") == 2


def test_ask_median_three_passes_enforce(env):
    fill_pairs(3, 10)
    for i in range(3):
        for j in range(3):
            _ask("sess0001", f"[카드 c{i} #{j + 1}]")
    assert run("enforce") == 0


def test_light_closed_cards_and_files(env):
    fill_pairs(3, 10)
    edits = env / "_sessions" / "sess0001" / "edits.jsonl"
    for p in ("a.py", "b.py", "a.py"):
        raw_append(edits, "edit", path=p, root="r", tool="Edit", agent_type=None, sha="s",
                   existed=True, tool_use_id=p)
    card = env / "w-1211-sess0001"
    ol.append(card / "events.jsonl", "open", "t", base_commit="x")
    ol.append(card / "events.jsonl", "attached", "t", session="sess0001", starts={"owner": 1, "edits": 1, "state": 1})
    ol.append(card / "events.jsonl", "closed", "t", ends={"owner": 1, "edits": 3, "state": 1})
    lines, _ = rep.report(7, "log")
    assert any("닫은 가벼운 카드 1건" in x and "고친 파일 2개" in x for x in lines)
    assert any("sess0001"[:8] + " 1" in x for x in lines)


def _edits(sid: str, paths) -> None:
    for p in paths:
        raw_append(env_root() / "_sessions" / sid / "edits.jsonl", "edit", path=p, root="r", tool="Edit",
                   agent_type=None, sha="s", existed=True, tool_use_id=p)


def env_root() -> Path:
    return ol.tasks_root()


def test_closed_card_with_two_sessions_counts_each_window_range(env):
    """창이 여럿이면 `ends` 는 `{창: {...}}` 모양이다 — 창마다 자기 끝 줄까지만 센다."""
    fill_pairs(3, 10)
    _edits("sess0001", ["a.py", "b.py", "late.py"])
    _edits("sess0002", ["c.py", "after.py"])
    card = env / "w-1211-sess0001"
    ev = card / "events.jsonl"
    ol.append(ev, "open", "t", base_commit="x")
    for sid in ("sess0001", "sess0002"):
        ol.append(ev, "attached", "t", session=sid, starts={"owner": 1, "edits": 1, "state": 1})
    ol.append(ev, "closed", "t", ends={"sess0001": {"owner": 0, "edits": 2, "state": 0},
                                       "sess0002": {"owner": 0, "edits": 1, "state": 0}})
    lines, _ = rep.report(7, "log")
    assert any("닫은 가벼운 카드 1건" in x and "고친 파일 3개" in x for x in lines), lines


def test_reopened_card_is_not_counted_as_closed(env):
    fill_pairs(3, 10)
    _edits("sess0001", ["a.py"])
    ev = env / "w-1211-sess0001" / "events.jsonl"
    ol.append(ev, "open", "t", base_commit="x")
    ol.append(ev, "attached", "t", session="sess0001", starts={"owner": 1, "edits": 1, "state": 1})
    ol.append(ev, "closed", "t", ends={"owner": 0, "edits": 1, "state": 0})
    ol.append(ev, "reopened", "t")
    lines, _ = rep.report(7, "log")
    assert any("닫은 가벼운 카드 0건" in x for x in lines), lines


def raw_append(file: Path, kind: str, **fields) -> None:
    """`append()` 는 `path` 칸을 받지 못해(첫 인자 이름과 겹침) 같은 모양으로 직접 적는다."""
    lines = file.read_text(encoding="utf-8").splitlines() if file.is_file() else []
    prev = ol.fingerprint(lines[-1]) if lines else "0"
    row = {"n": len(lines) + 1, "p": prev, "t": ol.now_kst(), "by": "t", "k": kind, **fields}
    text = json.dumps(row, ensure_ascii=False, separators=(",", ":"))
    file.parent.mkdir(parents=True, exist_ok=True)
    with open(file, "a", encoding="utf-8", newline="") as fh:
        fh.write(text + "\n")
    hp = ol.head_path(file)
    hp.parent.mkdir(parents=True, exist_ok=True)
    hp.write_text(json.dumps({"n": row["n"], "h": ol.fingerprint(text)}) + "\n", encoding="utf-8")


REPORT = """검토 결과입니다.

```label-json
{"labels":[{"line":1,"label":"right"},{"line":2,"label":"false"}]}
```
"""


def test_label_moves_labels_and_keeps_report_copy(env, tmp_path):
    gate_row("c0", "edit_pre", "r1")
    gate_row("c1", "brief", "r2")
    f = tmp_path / "report.md"
    f.write_text(REPORT, encoding="utf-8")
    assert rep.main(["label", "--report", str(f)]) == 0
    rows = ol.read(env / "_log" / "labels.jsonl")
    assert [(r["card"], r["device"], r["rule"], r["label"]) for r in rows] == [
        ("c0", "edit_pre", "r1", "right"), ("c1", "brief", "r2", "false")]
    copy = env / "_log" / rows[0]["report"]
    assert copy.read_text(encoding="utf-8") == REPORT
    assert copy.stem in rows[0]["report"]


def test_label_rejects_unknown_line_and_missing_block(env, tmp_path):
    gate_row("c0", "edit_pre", "r1")
    f = tmp_path / "bad.md"
    f.write_text(REPORT, encoding="utf-8")
    assert rep.main(["label", "--report", str(f)]) == 2
    f.write_text("덩어리 없음", encoding="utf-8")
    assert rep.main(["label", "--report", str(f)]) == 2
