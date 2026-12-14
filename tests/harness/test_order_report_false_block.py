"""기간 보고의 헛막음 줄 — 12-14 사장님 답 「판정 5개부터 보고, 안 가른 것은 막기」 · 「다 갈랐고 틀린 게 없으면 통과」.

- 라벨은 기간 안 것, 그것도 기간 안 막음 짝에 붙은 것만 센다(지난 짝을 지금 갈라 5개를 채우지 못한다).
  짝은 `would`(log 장치)와 `did: deny`(enforce 장치) 둘 다다.
- 장치마다 가른 라벨이 5개 이상일 때만 비율을 내고 기준(20% 이하)과 견준다. 그보다 적으면 이번 주 막음을 다
  갈랐고 헛막음이 0건일 때만 통과고, 아니면 넘었다고 하지 않고 표본 모자람(끝 코드 2)이다.
- 막았거나 막았을 짝 가운데 아직 아무도 가르지 않은 짝이 기간 안에 하나라도 남으면 끝 코드 0 을 내지 않는다(2).
  장치마다 "안 가른 막음 N건"을 보인다.
장치는 `test_order_report.py` 의 것을 그대로 쓴다.
"""

from __future__ import annotations

from test_order_report import env, fill_pairs, gate_row, run  # noqa: F401 — env 는 pytest 장치

import order_ledger as ol
import order_report as rep


def _line(lines: list[str], head: str) -> str:
    return next(x for x in lines if x.startswith(head))


def _labels(env, device: str, labels: list[str], card: str = "c0", rule: str = "old", gate: bool = True) -> None:
    """장치 `device` 에 라벨을 차례로 적는다(규칙 이름은 `<rule><번호>`).

    `gate` 면 그 짝의 막음 줄을 이번 주에 먼저 적는다(세는 라벨). 아니면 기간 안 막음이 없는 지난 짝의 라벨이다."""
    for i, label in enumerate(labels):
        if gate:
            gate_row(card, device, f"{rule}{i}")
        ol.append(env / "_log" / "labels.jsonl", "label", "t", card=card, device=device, rule=f"{rule}{i}",
                  label=label, report="x")


def test_false_block_labels_outside_period_are_not_counted(env):
    """헛막음 라벨도 기간(7일) 안 것만 센다 — 이번 주 막음 짝이라도 지난달에 적힌 라벨은 세지 않는다.

    기간 안 라벨이 0개면 0% 로 통과하지 않고 표본 모자람(2)이다 — 훅 걸린 시간에 잰 값이 없을 때와 같은 규칙."""
    from unittest import mock
    fill_pairs(3, 10, labeled=False)
    with mock.patch.object(ol, "now_kst", lambda: "2026-11-01T09:00:00+09:00"):
        ol.append(env / "_log" / "labels.jsonl", "label", "t", card="c0", device="dev0", rule="rule0",
                  label="false", report="x")
    assert rep.gather(7)["false"] == {}
    lines, code = rep.report(7, "log")
    assert code == 2
    assert _line(lines, "헛막음 dev0") == "헛막음 dev0: 가른 라벨 0개 (기준 5개 이상) · 안 가른 막음 1건 — 표본이 모자랍니다"


def test_four_labels_is_sample_short_not_over(env):
    """라벨이 4개면 넷 다 '헛막음'이어도 넘었다고 하지 않고 표본 모자람(2)이다 — 비율을 내지 않는다.

    다 갈랐으니 '더 가르라'가 아니라 헛막음 수를 보이고 '더 지켜봅니다'다(검토 4)."""
    fill_pairs(3, 10)
    _labels(env, "devK", ["false"] * 4)
    lines, code = rep.report(7, "log")
    assert code == 2
    assert _line(lines, "헛막음 devK") == "헛막음 devK: 4/4 (5개가 안 되어 비율은 내지 않습니다) — 더 지켜봅니다"


def test_four_right_labels_on_past_pairs_do_not_pass(env):
    """지난 짝(이번 주 막음이 아닌 짝)에 '맞음' 4개를 적어도 세지 않는다 — 이번 주 막음 1건을 안 갈랐으면 2."""
    fill_pairs(3, 10)
    _labels(env, "devK", ["right"] * 4, gate=False)
    gate_row("c0", "devK", "now")
    lines, code = rep.report(7, "log")
    assert code == 2
    assert _line(lines, "헛막음 devK") == "헛막음 devK: 가른 라벨 0개 (기준 5개 이상) · 안 가른 막음 1건 — 표본이 모자랍니다"


def test_five_labels_one_false_gives_rate(env):
    """라벨이 5개가 되면 비율을 낸다 — 1/5 는 20% 라 기준 안(0), 2/5 는 40% 라 넘음(1)."""
    fill_pairs(3, 10)
    _labels(env, "devK", ["false"] + ["right"] * 4)
    lines, code = rep.report(7, "log")
    assert code == 0 and _line(lines, "헛막음 devK") == "헛막음 devK: 1/5 (기준 20% 이하)"
    _labels(env, "devK", ["false"], rule="more")
    lines, code = rep.report(7, "log")
    assert code == 1 and _line(lines, "헛막음 devK") == "헛막음 devK: 2/6 (기준 20% 이하) — 넘음"


def test_one_right_and_six_unlabeled_is_not_clean(env):
    """'맞음' 1개만 가르고 나머지 막음 6건을 안 갈랐으면 끝 코드 0 이 아니다 — 안 가른 막음 수를 보인다."""
    fill_pairs(3, 10)
    for i in range(7):
        gate_row(f"c{i % 3}", "devU", f"u{i}")
    ol.append(env / "_log" / "labels.jsonl", "label", "t", card="c0", device="devU", rule="u0",
              label="right", report="x")
    lines, code = rep.report(7, "log")
    assert code == 2
    assert _line(lines, "헛막음 devU") == "헛막음 devU: 가른 라벨 1개 (기준 5개 이상) · 안 가른 막음 6건 — 표본이 모자랍니다"


def test_unlabeled_block_left_blocks_clean_even_with_enough_labels(env):
    """라벨이 5개 넘게 있어 비율이 기준 안이어도, 안 가른 막음이 하나라도 남으면 끝 코드 0 을 내지 않는다."""
    fill_pairs(3, 10)
    _labels(env, "dev0", ["right"] * 4)  # fill_pairs 의 짝 하나와 합쳐 라벨 5개
    gate_row("c1", "dev0", "rule-new")
    lines, code = rep.report(7, "log")
    assert code == 2
    assert _line(lines, "헛막음 dev0") == "헛막음 dev0: 0/5 (기준 20% 이하) · 안 가른 막음 1건 — 안 가른 막음이 남았습니다"
    ol.append(env / "_log" / "labels.jsonl", "label", "t", card="c1", device="dev0", rule="rule-new",
              label="right", report="x")
    assert run() == 0


def test_device_with_pairs_but_no_labels_is_sample_short(env):
    """한 장치라도 기간 안 짝이 있는데 라벨이 0개면 표본 모자람 — 나머지 장치가 다 깨끗해도 0 을 내지 않는다."""
    fill_pairs(3, 10)
    gate_row("c0", "devX", "ruleX")
    lines, code = rep.report(7, "log")
    assert code == 2 and "헛막음 devX: 가른 라벨 0개 (기준 5개 이상) · 안 가른 막음 1건 — 표본이 모자랍니다" in lines
    ol.append(env / "_log" / "labels.jsonl", "label", "t", card="c0", device="devX", rule="ruleX",
              label="right", report="x")
    lines, code = rep.report(7, "log")  # 이번 주 막음 1건을 다 갈랐고 헛막음이 없다 — 12-14 「다 갈랐고 틀린 게 없으면 통과」
    assert code == 0 and _line(lines, "헛막음 devX") == "헛막음 devX: 0/1 — 이번 주 막음을 다 갈랐고 헛막음이 없습니다"


def test_over_and_short_together_gives_two(env):
    """겹치면 2 가 1 보다 앞선다 — 넘은 장치는 줄 끝 '넘음'으로 보이고 끝 코드는 2."""
    fill_pairs(3, 10)
    _labels(env, "devK", ["false"] * 5)
    gate_row("c0", "devX", "ruleX")
    lines, code = rep.report(7, "log")
    assert code == 2 and _line(lines, "헛막음 devK").endswith("— 넘음")


def _did_row(card: str, device: str, rule: str, did: str = "deny") -> None:
    """enforce 장치가 막은 줄 — `would` 없이 `did` 만 적힌다(brief.py `_gate` · gate.py · promote_guard.py)."""
    ol.log_gate(device, rule, card=card, did=did, reasons=["files"])


def test_enforce_block_without_label_is_sample_short(env):
    """enforce 에서 막은 줄(`did: deny`)도 라벨을 갈라야 할 짝이다 — 라벨이 없는 장치는 줄이 나오고 표본 모자람(2)."""
    fill_pairs(3, 10)
    _did_row("c0", "devD", "blk")
    assert ("c0", "devD", "blk") in rep.gather(7)["pairs"]
    lines, code = rep.report(7, "enforce")
    assert code == 2 and "헛막음 devD: 가른 라벨 0개 (기준 5개 이상) · 안 가른 막음 1건 — 표본이 모자랍니다" in lines


def test_enforce_block_unlabeled_with_enough_labels_is_not_clean(env):
    """`did: deny` 짝도 안 가른 막음으로 센다 — 라벨이 5개 넘어도 남아 있으면 0 이 아니다."""
    fill_pairs(3, 10)
    _did_row("c0", "devD", "blk")
    _labels(env, "devD", ["right"] * 5)
    lines, code = rep.report(7, "enforce")
    assert code == 2 and _line(lines, "헛막음 devD").endswith("안 가른 막음 1건 — 안 가른 막음이 남았습니다")


def test_did_row_label_key_matches_label_command(env, tmp_path):
    """`label` 명령이 `did` 줄을 옮긴 라벨은 같은 (카드, 장치, 규칙) 열쇠라 그 짝을 가른 것으로 센다."""
    fill_pairs(3, 10)
    _did_row("c0", "devD", "blk")
    n = next(r["n"] for r in ol.read(env / "_log" / "gate_log.jsonl") if r.get("device") == "devD")
    report = tmp_path / "r.md"
    report.write_text('```label-json\n{"labels": [{"line": %d, "label": "right"}]}\n```\n' % n, encoding="utf-8")
    assert rep.label(report) == 0
    assert rep.gather(7)["unlabeled"].get("devD") == 0
    assert "헛막음 devD: 0/1 — 이번 주 막음을 다 갈랐고 헛막음이 없습니다" in rep.report(7, "enforce")[0]


def test_allowed_row_without_would_is_not_a_pair(env):
    """막지 않고 지나간 줄(`did: allow` 만)은 짝이 아니다."""
    _did_row("c0", "devA", "pass", did="allow")
    assert rep.gather(7)["pairs"] == set()


def test_same_pair_labeled_again_counts_once(env):
    """같은 짝(카드 · 장치 · 규칙)을 다섯 번 갈라도 한 개로 센다 — 같은 짝을 다시 옮겨 5개 문턱을 채우지 못한다.

    다섯 번을 다 세면 헛막음 1/6 으로 비율이 기준 안이 되겠지만, 한 번만 세니 2개 가운데 1개가 헛막음이라 2다."""
    fill_pairs(3, 10)
    gate_row("c0", "devK", "same")
    _labels(env, "devK", ["false"], rule="bad")
    for _ in range(5):
        ol.append(env / "_log" / "labels.jsonl", "label", "t", card="c0", device="devK", rule="same",
                  label="right", report="x")
    lines, code = rep.report(7, "log")
    assert code == 2
    assert _line(lines, "헛막음 devK") == "헛막음 devK: 1/2 (5개가 안 되어 비율은 내지 않습니다) — 더 지켜봅니다"


def test_same_pair_relabeled_keeps_last_verdict(env):
    """같은 짝을 다시 가르면 마지막 판정만 남는다 — '헛막음'으로 갈랐다가 '맞음'으로 고친 짝은 맞음 하나다."""
    fill_pairs(3, 10)
    _labels(env, "devK", ["right"] * 4)
    gate_row("c0", "devK", "x")
    ol.append(env / "_log" / "labels.jsonl", "label", "t", card="c0", device="devK", rule="x",
              label="false", report="x")
    ol.append(env / "_log" / "labels.jsonl", "label", "t", card="c0", device="devK", rule="x",
              label="right", report="x")
    lines, code = rep.report(7, "log")
    assert code == 0 and _line(lines, "헛막음 devK") == "헛막음 devK: 0/5 (기준 20% 이하) · 다시 갈라 바뀐 짝 1건"


# ---------------------------------------------------------------- 12-14 「다 갈랐고 틀린 게 없으면 통과」

def test_two_blocks_both_right_pass(env):
    """이번 주 막음 2건을 다 '맞음'으로 갈랐으면 라벨이 5개가 못 되어도 그 장치는 통과다(다른 줄이 깨끗하면 0)."""
    fill_pairs(3, 10)
    _labels(env, "devP", ["right", "right"])
    lines, code = rep.report(7, "log")
    assert code == 0
    assert _line(lines, "헛막음 devP") == "헛막음 devP: 0/2 — 이번 주 막음을 다 갈랐고 헛막음이 없습니다"


def test_two_blocks_one_false_is_short_not_over(env):
    """2건 가운데 1건이 헛막음이면 표본 모자람(2)이다 — 1건으로 '넘음'이라 하지 않는다."""
    fill_pairs(3, 10)
    _labels(env, "devP", ["right", "false"])
    lines, code = rep.report(7, "log")
    line = _line(lines, "헛막음 devP")
    assert code == 2 and not line.endswith("넘음")
    assert line == "헛막음 devP: 1/2 (5개가 안 되어 비율은 내지 않습니다) — 더 지켜봅니다"


def test_past_pairs_labeled_now_do_not_lift_a_false_block(env):
    """이번 주 하나뿐인 막음이 헛막음인데 지난 짝 4개를 지금 '맞음'으로 갈라도 1/5 로 통과하지 않는다(2)."""
    from unittest import mock
    fill_pairs(3, 10)
    with mock.patch.object(ol, "now_kst", lambda: "2026-11-01T09:00:00+09:00"):
        for i in range(4):
            gate_row("c0", "devP", f"old{i}")
    _labels(env, "devP", ["right"] * 4, gate=False)  # 지난 짝 old0~old3 을 지금 가른다
    _labels(env, "devP", ["false"], rule="now")
    lines, code = rep.report(7, "log")
    assert code == 2
    assert _line(lines, "헛막음 devP") == "헛막음 devP: 1/1 (5개가 안 되어 비율은 내지 않습니다) — 더 지켜봅니다"


def test_two_blocks_one_labeled_is_short(env):
    """2건 가운데 1건만 '맞음'으로 갈랐으면 안 가른 막음이 남아 2다."""
    fill_pairs(3, 10)
    _labels(env, "devP", ["right"])
    gate_row("c1", "devP", "left")
    lines, code = rep.report(7, "log")
    assert code == 2
    assert _line(lines, "헛막음 devP") == "헛막음 devP: 가른 라벨 1개 (기준 5개 이상) · 안 가른 막음 1건 — 표본이 모자랍니다"


# ---------------------------------------------------------------- 검토 2~4 — 숨은 막음 · 다시 가른 짝 · 기간 글

def _mute(env, *devices: str) -> None:
    import json
    gate = env.parent / "order_gate.json"
    data = json.loads(gate.read_text(encoding="utf-8"))
    data["devices"] = {d: "log" for d in devices}
    gate.write_text(json.dumps(data), encoding="utf-8")


def test_muted_device_blocks_are_shown_but_not_counted(env):
    """장치를 `log` 로 내리면 헛막음 셈에서는 빠지지만, 막음 수 · 헛막음 · 안 가른 수를 한 줄로 보인다(끝 코드는 그대로)."""
    fill_pairs(3, 10)
    _labels(env, "devM", ["false", "right"])
    gate_row("c1", "devM", "left")
    _mute(env, "devM")
    lines, code = rep.report(7, "log")
    assert code == 0 and not [x for x in lines if x.startswith("헛막음 devM")]
    assert "log 로 내려 세지 않은 장치: devM 막음 3건(헛막음 1 · 안 가른 1)" in lines
    assert "기록이 깨끗합니다. enforce 로 바꾸기 전에 사장님께 여쭙고 승인을 받으세요(U21)." in lines


def test_muted_line_only_when_a_device_is_muted(env):
    """`log` 로 내린 장치가 없으면 그 줄을 보이지 않는다. 내렸으면 기간 안 막음이 0건이어도 이름은 보인다."""
    fill_pairs(3, 10)
    assert not [x for x in rep.report(7, "log")[0] if x.startswith("log 로 내려")]
    _mute(env, "devNone")
    assert "log 로 내려 세지 않은 장치: devNone 막음 0건(헛막음 0 · 안 가른 0)" in rep.report(7, "log")[0]


def test_relabeled_past_pair_is_not_shown(env):
    """기간 안 막음이 아닌 지난 짝을 다시 갈라 바뀐 것은 "다시 갈라 바뀐 짝"에 섞이지 않는다."""
    fill_pairs(3, 10)
    _labels(env, "devR", ["right", "right"])
    for label in ("false", "right"):
        ol.append(env / "_log" / "labels.jsonl", "label", "t", card="c0", device="devR", rule="past-only",
                  label=label, report="x")
    assert _line(rep.report(7, "log")[0], "헛막음 devR") == \
        "헛막음 devR: 0/2 — 이번 주 막음을 다 갈랐고 헛막음이 없습니다"


def test_sample_short_line_does_not_name_seven_days():
    """표본 모자람 글은 기간 길이를 박지 않는다(--days 가 7 이 아니어도 맞는 말)."""
    lines, short = rep._sample_lines({"big": set(), "pairs": set()}, "log")
    assert short and lines[-1] == "표본이 모자랍니다 — 기간을 더 두고 봅니다"


def test_relabeled_pair_count_is_shown_only_when_changed(env):
    """같은 짝을 다시 갈라 판정이 바뀌면 장치 줄에 그 수를 붙인다 — 같은 판정을 다시 적은 것은 세지 않는다."""
    fill_pairs(3, 10)
    _labels(env, "devR", ["right", "right"])
    for label in ("right", "right"):  # 같은 판정 다시 — 바뀐 것이 아니다
        ol.append(env / "_log" / "labels.jsonl", "label", "t", card="c0", device="devR", rule="old0",
                  label=label, report="x")
    assert _line(rep.report(7, "log")[0], "헛막음 devR") == \
        "헛막음 devR: 0/2 — 이번 주 막음을 다 갈랐고 헛막음이 없습니다"
    ol.append(env / "_log" / "labels.jsonl", "label", "t", card="c0", device="devR", rule="old1",
              label="false", report="x")
    lines, code = rep.report(7, "log")
    assert code == 2 and _line(lines, "헛막음 devR") == (
        "헛막음 devR: 1/2 (5개가 안 되어 비율은 내지 않습니다) · 다시 갈라 바뀐 짝 1건 — 더 지켜봅니다")


def test_short_with_false_and_unlabeled_asks_for_more_labels(env):
    """헛막음이 있어도 안 가른 막음이 남았으면 헛막음 수와 함께 '표본이 모자랍니다'(더 가를 것이 있다)."""
    fill_pairs(3, 10)
    _labels(env, "devS", ["false"])
    gate_row("c1", "devS", "left")
    lines, code = rep.report(7, "log")
    assert code == 2 and _line(lines, "헛막음 devS") == (
        "헛막음 devS: 1/1 (5개가 안 되어 비율은 내지 않습니다) · 안 가른 막음 1건 — 표본이 모자랍니다")


def test_period_word_follows_days(env):
    """기간이 7일이 아니면 '이번 주'라고 하지 않고 '최근 N일'이라고 한다."""
    fill_pairs(3, 10)
    _labels(env, "devP", ["right", "right"])
    assert _line(rep.report(14, "log")[0], "헛막음 devP") == \
        "헛막음 devP: 0/2 — 최근 14일 막음을 다 갈랐고 헛막음이 없습니다"
