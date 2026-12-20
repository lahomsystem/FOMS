"""셸로 카드 장부를 두 번에 나눠 되감는 장면 시험(12-13 Fable 검토).

첫 명령에서 줄만 자르면 카드 장부가 깨져 `tamper` 줄이 `_log/gate_log.jsonl` 로만 가고, 다음 명령에서 끝 표시
(`_heads/`)를 맞추면 사슬이 온전해 보여 카드에는 아무 흔적이 없다. 그래도 "셸이 장부를 건드림" 항목이 열리고
큰 일로 계속 쳐야 한다. 장치 · 도우미는 `test_orderkeep_edits.py` 의 것을 그대로 쓴다.
"""

from __future__ import annotations

from test_orderkeep_edits import bash, edits, env, events, make_big, rows  # noqa: F401 — env 는 pytest 장치

import order_ledger as ol
import task_card_state as tcs
import task_card_state_load as tcsl
from task_card_state_items import kept_big, tamper_status
from task_card_state_load import CardData, gate_tampers


def _rewind_in_two_steps(env: dict, card: str) -> None:
    """맨 끝 줄 하나를 셸 명령 둘로 되감는다 — 첫 명령은 줄만, 둘째 명령은 끝 표시만."""
    path = ol.tasks_root() / card / "events.jsonl"
    head = ol.head_path(path)
    old_lines, old_head = path.read_bytes(), head.read_bytes()
    ol.append(path, "check", "test", item="나중에 뺄 줄", kind="x", auto=False)
    edits.bash_pre(bash(env, "python - <<EOF", "toolu_r1"))
    path.write_bytes(old_lines)
    edits.bash_post(bash(env, "python -", "toolu_r1", name="edit_bash_post.json"))
    edits.bash_pre(bash(env, "python - <<EOF", "toolu_r2"))
    head.write_bytes(old_head)
    edits.bash_post(bash(env, "python -", "toolu_r2", name="edit_bash_post.json"))


def test_two_step_rewind_leaves_trace_only_in_gate_log(env):
    """되감은 뒤 카드 장부는 온전하고 tamper 줄이 없다 — 흔적은 gate_log 에만 있다(고치기 전 구멍의 모양)."""
    card = make_big(env)
    _rewind_in_two_steps(env, card)
    assert [r for r in events(card) if r["k"] == "tamper"] == []
    gate = [r for r in rows(ol.tasks_root() / "_log" / "gate_log.jsonl") if r["k"] == "tamper"]
    assert [(r["card"], r["file"]) for r in gate] == [(card, f"{card}/events.jsonl")]
    assert gate_tampers(card) == gate and gate_tampers("w-1211-other000") == []


def test_two_step_rewind_opens_tamper_item(env):
    card = make_big(env)
    _rewind_in_two_steps(env, card)
    st = tcs.card_state(card, repo_root=env["repo"])
    assert st["broken"] == {}
    item = next(it for it in st["items"] if it.get("auto") == "tamper")
    assert item["status"] == "안 봄" and item["no"] in st["remaining"] and st["big"]
    assert "tamper" in tcs.due_auto_items(card, env["repo"])


def test_gate_tamper_alone_keeps_card_big(env):
    """장부에 적힌 자동 항목 · 깨진 곳 · 카드 tamper 줄이 없어도 gate_log 쪽 tamper 줄만으로 큰 일로 계속 친다(`kept_big`)."""
    data = CardData(name="w-1211-aaaa0000", repo_root=env["repo"], window=3)
    assert kept_big(data) is False
    data.gate_tampers = [{"k": "tamper", "card": data.name, "file": f"{data.name}/events.jsonl"}]
    assert kept_big(data) is True


def _gate_log():
    return ol.tasks_root() / "_log" / "gate_log.jsonl"


def _gate(card: str, k: str = "tamper", **fields) -> dict:
    return ol.append(_gate_log(), k, "t", card=card, **fields)


def test_unreadable_gate_log_leaves_error_and_keeps_item_open(env, monkeypatch):
    """gate_log 를 못 읽으면(잠금 시간 넘김) 고장 줄을 남기고, 빈 목록 대신 자리 줄을 내 항목을 연 채로 둔다."""
    card = make_big(env)
    _rewind_in_two_steps(env, card)
    tcsl._GATE_CACHE.clear()
    with monkeypatch.context() as m:
        m.setattr(ol, "read_checked", lambda *a, **k: (_ for _ in ()).throw(TimeoutError("잠김")))
        got = gate_tampers(card)
        assert [(r["card"], r["t"], r.get("unread")) for r in got] == [(card, tcsl._mtime_kst(_gate_log()), True)]
        data = CardData(name=card, repo_root=env["repo"], window=3, gate_tampers=got)
        assert tamper_status(data, [_pass("2026-12-13T09:00:00+09:00")]) == "안 봄"
    errors = rows(ol.tasks_root() / "_log" / "hook_errors.jsonl")
    assert any("gate_log 의 tamper 줄을 읽지 못함" in r["err"] and card in r["err"] for r in errors)


def _pass(t: str) -> dict:
    return {"k": "verdict", "auto": "tamper", "result": "pass", "t": t, "upto": 0}


def test_gate_tamper_in_same_second_as_verdict_reopens(env):
    """gate_log 쪽 줄은 시각으로만 견준다 — 판정 줄과 같은 초면 연다(`>=`), 앞선 초면 덮는다."""
    t = "2026-12-13T09:00:05+09:00"
    data = CardData(name="w-1211-aaaa0000", repo_root=env["repo"], window=3)
    data.gate_tampers = [{"k": "tamper", "card": data.name, "t": t}]
    assert tamper_status(data, [_pass(t)]) == "안 봄"
    data.gate_tampers = [{"k": "tamper", "card": data.name, "t": "2026-12-13T09:00:04+09:00"}]
    assert tamper_status(data, [_pass(t)]) == "합격"


def test_gate_tampers_take_only_this_cards_tamper_rows(env):
    """이 카드의 `gate` 줄이나 다른 카드의 `tamper` 줄은 세지 않는다(`card` · `k` 둘 다 본다)."""
    card = "w-1211-aaaa0000"
    _gate(card, "gate", device="x", rule="judge-dropped", reasons=["셸이 장부를 건드림"])
    other = _gate("w-1211-other000", file="_log/x.jsonl", why="x")
    assert gate_tampers(card) == [] and gate_tampers("w-1211-other000") == [other]
    mine = _gate(card, file="_log/x.jsonl", why="x")
    assert gate_tampers(card) == [mine]


def test_broken_gate_log_still_counts_rows_read(env):
    """gate_log 의 끝 표시가 없어져 깨져도 읽힌 tamper 줄은 진짜 줄로 센다."""
    card = "w-1211-aaaa0000"
    row = _gate(card, file=f"{card}/events.jsonl", why="x")
    ol.head_path(ol.tasks_root() / "_log" / "gate_log.jsonl").unlink()
    got = gate_tampers(card)
    assert got[0] == row and [r.get("unread") for r in got[1:]] == [True]  # 뒤쪽 줄을 못 읽었을 수 있어 자리 줄도 낸다


def test_gate_log_read_once_until_it_changes(env, monkeypatch):
    """파일이 그대로면 잠금을 잡고 다시 읽지 않는다 — 줄이 붙으면 다시 읽어 새 줄을 센다."""
    card = "w-1211-aaaa0000"
    first = _gate(card, file="_log/x.jsonl", why="x")
    calls = []
    real = ol.read_checked
    monkeypatch.setattr(ol, "read_checked", lambda p: calls.append(p) or real(p))
    assert gate_tampers(card) == [first] and gate_tampers(card) == [first] and len(calls) == 1
    second = _gate(card, file="_log/y.jsonl", why="x")
    assert gate_tampers(card) == [first, second] and len(calls) == 2
