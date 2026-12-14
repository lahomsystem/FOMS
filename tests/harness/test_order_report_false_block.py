"""기간 보고의 헛막음 줄 — 라벨은 기간 안 것만 세고, 짝은 있는데 가른 라벨이 0개면 표본 모자람(끝 코드 2)이다.

헛막음 비율 기준(20% 이하)은 그대로 두고, 라벨을 가르지 않은 짝 수를 비율 옆에 함께 보인다.
장치는 `test_order_report.py` 의 것을 그대로 쓴다.
"""

from __future__ import annotations

from test_order_report import env, fill_pairs, gate_row, run  # noqa: F401 — env 는 pytest 장치

import order_ledger as ol
import order_report as rep


def _line(lines: list[str], head: str) -> str:
    return next(x for x in lines if x.startswith(head))


def test_false_block_labels_outside_period_are_not_counted(env):
    """헛막음 라벨도 기간(7일) 안 것만 센다 — 지난달 라벨이 이번 주 헛막음 비율을 올리지 않는다.

    기간 안 라벨이 0개면 0% 로 통과하지 않고 표본 모자람(2)이다 — 훅 걸린 시간에 잰 값이 없을 때와 같은 규칙."""
    from unittest import mock
    fill_pairs(3, 10, labeled=False)
    with mock.patch.object(ol, "now_kst", lambda: "2026-11-01T09:00:00+09:00"):
        for i in range(5):
            ol.append(env / "_log" / "labels.jsonl", "label", "t", card="c0", device="dev0", rule=f"r{i}",
                      label="false", report="x")
    assert rep.gather(7)["false"] == {}
    lines, code = rep.report(7, "log")
    assert code == 2
    assert _line(lines, "헛막음 dev0") == "헛막음 dev0: 가른 라벨 0개 · 라벨을 가르지 않은 짝 1개 — 표본이 모자랍니다"


def test_device_with_pairs_but_no_labels_is_sample_short(env):
    """한 장치라도 기간 안 짝이 있는데 라벨이 0개면 표본 모자람 — 나머지 장치가 다 깨끗해도 0 을 내지 않는다."""
    fill_pairs(3, 10)
    gate_row("c0", "devX", "ruleX")
    lines, code = rep.report(7, "log")
    assert code == 2 and "헛막음 devX: 가른 라벨 0개 · 라벨을 가르지 않은 짝 1개 — 표본이 모자랍니다" in lines
    ol.append(env / "_log" / "labels.jsonl", "label", "t", card="c0", device="devX", rule="ruleX",
              label="right", report="x")
    assert run() == 0


def test_unlabeled_pairs_are_shown_next_to_rate(env):
    """라벨이 있는 장치도 가르지 않은 짝 수를 헛막음 줄에 함께 보인다(기준 %는 그대로)."""
    fill_pairs(3, 10)
    gate_row("c1", "dev0", "rule-new")
    assert "헛막음 dev0: 0/1 (기준 20% 이하) · 라벨을 가르지 않은 짝 1개" in rep.report(7, "log")[0]


def _did_row(card: str, device: str, rule: str, did: str = "deny") -> None:
    """enforce 장치가 막은 줄 — `would` 없이 `did` 만 적힌다(brief.py `_gate` · gate.py · promote_guard.py)."""
    ol.log_gate(device, rule, card=card, did=did, reasons=["files"])


def test_enforce_block_without_label_is_sample_short(env):
    """enforce 에서 막은 줄(`did: deny`)도 라벨을 갈라야 할 짝이다 — 라벨이 없는 장치는 줄이 나오고 표본 모자람(2)."""
    fill_pairs(3, 10)
    _did_row("c0", "devD", "blk")
    assert ("c0", "devD", "blk") in rep.gather(7)["pairs"]
    lines, code = rep.report(7, "enforce")
    assert code == 2 and "헛막음 devD: 가른 라벨 0개 · 라벨을 가르지 않은 짝 1개 — 표본이 모자랍니다" in lines


def test_did_row_label_key_matches_label_command(env, tmp_path):
    """`label` 명령이 `did` 줄을 옮긴 라벨은 같은 (카드, 장치, 규칙) 열쇠라 그 짝을 가른 것으로 센다."""
    fill_pairs(3, 10)
    _did_row("c0", "devD", "blk")
    n = next(r["n"] for r in ol.read(env / "_log" / "gate_log.jsonl") if r.get("device") == "devD")
    report = tmp_path / "r.md"
    report.write_text('```label-json\n{"labels": [{"line": %d, "label": "right"}]}\n```\n' % n, encoding="utf-8")
    assert rep.label(report) == 0
    assert rep.gather(7)["unlabeled"].get("devD") == 0
    assert "헛막음 devD: 0/1 (기준 20% 이하)" in rep.report(7, "enforce")[0]


def test_allowed_row_without_would_is_not_a_pair(env):
    """막지 않고 지나간 줄(`did: allow` 만)은 짝이 아니다."""
    _did_row("c0", "devA", "pass", did="allow")
    assert rep.gather(7)["pairs"] == set()
