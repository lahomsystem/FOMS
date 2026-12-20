"""장부 감시가 꾸민 붙일 참 표시(`.head`)에 뚫리지 않는지(2026-12-13 Fable 검토 지적 2).

셸이 카드의 `.head` 에 `{"n":0,"h":"0","to_n":999999,"to_h":"x"}` 한 줄만 쓰면, 감시가 부르는 읽기가 이를
덜 붙은 묶음으로 보고 장부를 통째로 걷어냈고 `tamper` 줄도 안 남았다. 이제 장부는 그대로 두고 깨짐으로 남긴다.
"""

from __future__ import annotations

import json
import os

import sys
from pathlib import Path

from test_orderkeep_edits import bash, edits, env, make_big, ol  # noqa: F401 — env 는 시험 준비물

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "harness"))
import order_report as rep  # noqa: E402

FORGED = {"n": 0, "h": "0", "to_n": 999999, "to_h": "x"}


def test_forged_pending_head_is_caught_by_watch_and_keeps_ledger(env):  # noqa: F811
    assert os.environ["FOMS_ORDER_TASKS_ROOT"] == str(env["tasks"])  # 실제 장부에 쓰지 않는다
    card = make_big(env)
    path = ol.tasks_root() / card / "events.jsonl"
    raw = path.read_text(encoding="utf-8")
    edits.bash_pre(bash(env, "echo forge", "toolu_f1"))
    ol.head_path(path).write_text(json.dumps(FORGED) + "\n", encoding="utf-8")
    edits.bash_post(bash(env, "echo forge", "toolu_f1", name="edit_bash_post.json"))
    assert path.read_text(encoding="utf-8") == raw  # 걷어내지 않는다
    _, problems = ol.read_checked(path)
    assert problems
    gate = ol.read(ol.tasks_root() / "_log" / "gate_log.jsonl")
    tamper = [r for r in gate if r["k"] == "tamper"]
    assert [(r["card"], r["file"]) for r in tamper] == [(card, f"{card}/events.jsonl")]
    assert not [r for r in gate if r["k"] == "rolled-back"]


def test_forged_head_with_matching_fingerprints_leaves_trace_in_report(env):  # noqa: F811
    """음성 대조(12-13 검토 N1): 줄마다 지문(`to_hs`)까지 맞춰 꾸미면 읽기는 덜 붙은 묶음과 가르지 못해 끝 줄을
    걷어낸다. 그래도 `rolled-back` 줄이 gate_log 에 남고, 기간 보고가 그것을 세어 끝 코드 0 을 내지 않는다."""
    assert os.environ["FOMS_ORDER_TASKS_ROOT"] == str(env["tasks"])
    card = make_big(env)
    path = ol.tasks_root() / card / "events.jsonl"
    lines = path.read_text(encoding="utf-8").splitlines()
    assert len(lines) >= 3
    keep = len(lines) - 2
    fp = [ol.fingerprint(x) for x in lines]
    forged = {"n": keep, "h": fp[keep - 1], "to_n": len(lines) + 1, "to_h": "x", "to_hs": fp[keep:] + ["x"]}
    edits.bash_pre(bash(env, "echo forge", "toolu_f2"))
    ol.head_path(path).write_text(json.dumps(forged) + "\n", encoding="utf-8")
    edits.bash_post(bash(env, "echo forge", "toolu_f2", name="edit_bash_post.json"))
    gate = ol.read(ol.tasks_root() / "_log" / "gate_log.jsonl")
    rolled = [r for r in gate if r["k"] == "rolled-back"]
    assert [(r["file"], r["kept"], r["dropped"]) for r in rolled] == [(f"{card}/events.jsonl", keep, 2)]
    out, code = rep.report(7, "log")
    assert "덜 붙은 묶음을 걷어냄(rolled-back) 1건 (기준 0건)" in out, out
    assert f"  파일별: {card}/events.jsonl 1" in out and code != rep.OK
