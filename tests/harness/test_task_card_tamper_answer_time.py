"""'셸이 장부를 건드림' 승인은 물음을 띄운 때까지만 덮는다(12-14 Fable 검토 2 · 3차) — 카드 명령 쪽.

같은 답을 다시 써도 물음 뒤에 생긴 `tamper` 줄은 덮지 않고 거절한다 · 물음 뒤에 그 번호가 다른 항목이 되면 거절하되
상관없는 항목이 늘어난 것은 거절하지 않는다 · "장부가 깨짐" 번호는 받지 않는다 · 마지막 승인 줄로 본다 · 아직 장부에
못 옮긴 기록도 센다 · 깨진 gate_log 의 자리 줄은 그 파일을 고친 때로 견준다. 장치 · 도우미는 `test_task_card.py` 의 것을 쓴다.
"""

from __future__ import annotations

from test_task_card import PICK, SID, answer, env, events, prompt, run, sess, start  # noqa: F401 — env 는 pytest 장치

import order_ledger as ol
import task_card_state as tcs
import task_card_state_load as tcsl


def _items(name: str = "work") -> list[dict]:
    return tcs.card_state(name, repo_root=ol.tasks_root().parent / "repo")["items"]


def _auto(auto: str, name: str = "work") -> dict:
    return next(it for it in _items(name) if it.get("auto") == auto)


def _card_tamper(file: str = "_sessions/x/edits.jsonl") -> dict:
    return ol.append(ol.tasks_root() / "work" / "events.jsonl", "tamper", "t", file=file, why="x")


def _gate_tamper() -> dict:
    tcsl._GATE_CACHE.clear()
    return ol.append(ol.tasks_root() / "_log" / "gate_log.jsonl", "tamper", "t", card="work", file="x", why="x")


def _ready() -> None:
    start()
    prompt("시안대로 해 주세요.")
    run("order", "--pick", f"{PICK}:1")


def _ask(no: int) -> str:
    return answer("예", f"빼도 됩니까? [카드 work #{no}]")


def _ask_t(pick: str) -> str:
    """답과 같은 질문 창의 `ask` 줄 시각(`answer` 도우미는 답 바로 앞에 적는다)."""
    n = int(pick.split(":")[1])
    return next(r["t"] for r in ol.read(sess()) if r["n"] == n - 1 and r["k"] == "ask")


def _shorts() -> list[dict]:
    return [r for r in events("work") if r["k"] == "short"]


def test_reused_answer_does_not_cover_later_card_tamper(env):
    """같은 답으로 다시 `short` 하면 물음 뒤에 적힌 카드 쪽 tamper 줄을 덮지 못하므로 거절한다(`upto` 는 물음 앞까지)."""
    _ready()
    first = _card_tamper()
    no = _auto("tamper")["no"]
    pick = _ask(no)
    assert run("short", str(no), "--pick", pick) == 0
    row = [r for r in events("work") if r["k"] == "short"][-1]
    assert (row["upto"], row["seen"]) == (first["n"], _ask_t(pick))
    _card_tamper("_log/y.jsonl")
    assert run("short", str(no), "--pick", pick) == 3
    assert _auto("tamper")["status"] == "안 봄" and len(_shorts()) == 1


def test_reused_answer_does_not_cover_later_gate_tamper(env):
    """gate_log 쪽 줄은 승인 줄을 적은 때가 아니라 물음을 띄운 때(`seen`)와 견준다."""
    _ready()
    _card_tamper()
    no = _auto("tamper")["no"]
    pick = _ask(no)
    assert run("short", str(no), "--pick", pick) == 0
    assert _auto("tamper")["status"] == "승인됨"
    _gate_tamper()
    assert run("short", str(no), "--pick", pick) == 3
    assert _auto("tamper")["status"] == "안 봄" and len(_shorts()) == 1


def test_items_added_after_answer_refuse_short(env):
    """물음 뒤 장부 항목이 늘어 그 번호가 이제 장부 항목이면 tamper 가 아니다 — 끝 코드 3."""
    _ready()
    _card_tamper()
    no = _auto("tamper")["no"]
    pick = _ask(no)
    assert run("add-check", "나중 일", "--kind", "기타") == 0
    assert run("short", str(no), "--pick", pick) == 3
    assert _shorts() == []


def test_last_approval_decides(env):
    """승인 뒤 새 tamper 줄이 생겨 다시 열린 항목은 새 답의 승인으로 다시 닫힌다 — 마지막 승인 줄로 본다."""
    _ready()
    _card_tamper()
    no = _auto("tamper")["no"]
    assert run("short", str(no), "--pick", _ask(no)) == 0
    _card_tamper("_log/y.jsonl")
    assert _auto("tamper")["status"] == "안 봄"
    assert run("short", str(no), "--pick", _ask(no)) == 0
    assert _auto("tamper")["status"] == "승인됨"


def _break_window_ledger() -> None:
    ol.append(sess(SID, "edits"), "edit", "t", path="static/a.css", root="C:/DEV/FOMS", tool="Edit",
              agent_type=None, sha="s", existed=True, tool_use_id="te")
    ol.head_path(sess(SID, "edits")).unlink()


def test_broken_item_number_cannot_be_shorted_and_tamper_approval_stays_off_it(env):
    """"장부가 깨짐"은 승인으로 못 뺀다(장부가 온전해져야 빠진다). tamper 승인 줄도 그 항목에는 붙지 않는다."""
    _ready()
    _card_tamper()
    _break_window_ledger()
    broken, tamper = _auto("broken")["no"], _auto("tamper")["no"]
    assert run("short", str(broken), "--pick", _ask(broken)) == 2
    assert run("short", str(tamper), "--pick", _ask(tamper)) == 0
    assert _auto("tamper")["status"] == "승인됨" and _auto("broken")["status"] == "안 봄"


def _pending(rows_or_text, sid: str = SID) -> None:
    import json
    path = ol.tasks_root() / "_sessions" / sid / tcsl.PENDING_NAME
    path.parent.mkdir(parents=True, exist_ok=True)
    text = rows_or_text if isinstance(rows_or_text, str) else json.dumps(rows_or_text, ensure_ascii=False)
    path.write_text(text, encoding="utf-8")


def test_broken_pending_file_opens_item(env):
    """아직 장부에 못 옮긴 기록 파일이 깨졌거나 목록이 아니면 자리 줄로 항목을 연다 — 빈 목록이면 닫힌 것처럼 보인다."""
    _ready()
    for text in ("{깨짐", '{"card": "work"}'):
        _pending(text)
        assert _auto("tamper")["status"] == "안 봄"


def test_pending_rows_of_other_card_are_skipped(env):
    _ready()
    _pending([{"card": "w-1214-other000", "file": "x", "why": "x", "t": ol.now_kst()}])
    assert [it for it in _items() if it.get("auto") == "tamper"] == []
    _pending([{"card": "work", "file": "x", "why": "x", "t": ol.now_kst()}])
    assert _auto("tamper")["status"] == "안 봄"


def test_pending_row_after_answer_reopens(env):
    """남긴 줄은 남긴 시각으로 견준다 — 답보다 앞이면 덮고, 답 뒤면 다시 연다."""
    _ready()
    _pending([{"card": "work", "file": "x", "why": "x", "t": ol.now_kst()}])
    no = _auto("tamper")["no"]
    assert run("short", str(no), "--pick", _ask(no)) == 0
    assert _auto("tamper")["status"] == "승인됨"
    _pending([{"card": "work", "file": "x", "why": "x", "t": ol.now_kst()}])
    assert _auto("tamper")["status"] == "안 봄"


def _check_no(text: str) -> int:
    return next(it["no"] for it in _items() if it["kind"] == "check" and it["text"] == text)


def test_unrelated_items_after_answer_keep_ledger_approval(env):
    """장부 항목 승인은 그 번호의 줄이 물음 앞에 있었으면 받는다 — 뒤에 다른 항목 · 원문이 늘어도 번호는 안 밀린다."""
    _ready()
    assert run("add-check", "앞 일", "--kind", "기타") == 0
    no = _check_no("앞 일")
    pick = _ask(no)
    assert run("add-check", "나중 일", "--kind", "기타") == 0
    assert run("order", "--pick", f"{PICK}:1") in (0, 2)  # 원문을 다시 적으려 해도(이미 있으면 거절) 번호와 무관하다
    assert run("short", str(no), "--pick", pick) == 0
    assert run("allow", str(no), "--pick", pick) == 0
    assert [(r["k"], r["item"]) for r in events("work") if r["k"] in ("short", "allow")] == [("short", no), ("allow", no)]


def test_order_after_answer_keeps_ledger_approval(env):
    """물음 뒤 사장님 원문(`order`)을 적어 가상 항목 하나가 빠져도 장부 항목 번호는 그대로라 받는다."""
    start()
    prompt("시안대로 해 주세요.")
    assert run("add-check", "앞 일", "--kind", "기타") == 0
    no = _check_no("앞 일")
    pick = _ask(no)
    assert run("order", "--pick", f"{PICK}:1") == 0
    assert run("short", str(no), "--pick", pick) == 0


def test_ledger_item_written_after_answer_is_refused(env):
    """물음을 띄울 때 없던 번호의 장부 항목은 그 답으로 승인하지 않는다."""
    _ready()
    no = max(it["no"] for it in _items() if not it.get("virtual")) + 1
    pick = _ask(no)
    assert run("add-check", "나중 일", "--kind", "기타") == 0
    assert _check_no("나중 일") == no
    assert run("short", str(no), "--pick", pick) == 3 and _shorts() == []


def test_tamper_number_that_was_not_tamper_at_ask_time_is_refused(env):
    """물음을 띄울 때 그 번호가 아직 '셸이 장부를 건드림'이 아니었으면(흔적이 뒤에 생김) 받지 않는다."""
    _ready()
    no = max(it["no"] for it in _items()) + 1
    pick = _ask(no)
    _card_tamper()
    assert _auto("tamper")["no"] == no
    assert run("short", str(no), "--pick", pick) == 3 and _shorts() == []


def test_tamper_number_shifted_by_ledger_item_after_ask_is_refused(env):
    """물음 앞에 이미 있던 흔적이라도, 물음 뒤 장부 항목이 늘어 번호가 한 칸 밀려 온 것이면 받지 않는다."""
    _ready()
    _card_tamper()
    no = _auto("tamper")["no"] + 1
    pick = _ask(no)
    assert run("add-check", "나중 일", "--kind", "기타") == 0
    assert _auto("tamper")["no"] == no
    assert run("short", str(no), "--pick", pick) == 3 and _shorts() == []


def test_tamper_between_ask_and_answer_is_not_covered(env):
    """물음을 띄운 뒤 답을 받기 전에 생긴 tamper 줄은 사람이 못 본 줄이다 — 승인으로 닫지 않고 거절한다."""
    _ready()
    _card_tamper()
    no = _auto("tamper")["no"]
    q = f"빼도 됩니까? [카드 work #{no}]"
    ol.append(sess(), "ask", "t", tool_use_id="tu-gap", qs=[{"q": q}], tag="")
    _card_tamper("_log/y.jsonl")
    row = ol.append(sess(), "answer", "t", tool_use_id="tu-gap", q=q, picked="예")
    assert run("short", str(no), "--pick", f"{SID[:8]}:{row['n']}") == 3 and _shorts() == []


def _opened() -> str:
    return next(r["t"] for r in ol.read(ol.tasks_root() / "work" / "events.jsonl") if r["k"] == "open")


def test_gate_log_broken_before_card_opened_gives_no_spot(env, monkeypatch):
    """카드를 열기 전에 깨진 채 그대로인 gate_log 는 그 카드에 자리 줄을 내지 않는다 — 연 뒤에 바뀌면 낸다."""
    import os
    from datetime import datetime
    _ready()
    clock = ol.now_kst
    monkeypatch.setattr(ol, "now_kst", lambda: "2026-12-10T09:00:00+09:00")  # 연 전에 적힌 다른 카드 줄
    path = _broken_gate_log(datetime(2026, 12, 10, 9, 0, tzinfo=ol.KST).timestamp(), card="w-1210-other000")
    monkeypatch.setattr(ol, "now_kst", clock)
    opened = _opened()
    assert not any(r.get("unread") for r in tcsl.gate_tampers("work", opened))
    assert not any(r.get("unread") for r in tcs.load_card("work", ol.tasks_root().parent / "repo").gate_tampers)
    assert any(r.get("unread") for r in tcsl.gate_tampers("work"))  # 연 때를 모르면(옛 부름) 그대로 낸다
    later = datetime.fromisoformat(opened).timestamp() + 1
    os.utime(path, (later, later))
    tcsl._GATE_CACHE.clear()
    assert any(r.get("unread") for r in tcs.load_card("work", ol.tasks_root().parent / "repo").gate_tampers)


def _broken_gate_log(when: float, card: str = "work"):
    import os
    tcsl._GATE_CACHE.clear()
    ol.append(ol.tasks_root() / "_log" / "gate_log.jsonl", "tamper", "t", card=card, file="x", why="x")
    path = ol.tasks_root() / "_log" / "gate_log.jsonl"
    ol.head_path(path).unlink()
    os.utime(path, (when, when))
    tcsl._GATE_CACHE.clear()
    return path


def test_broken_gate_log_placeholder_closes_with_short_and_reopens_on_change(env):
    """깨진 gate_log 의 자리 줄은 그 파일을 고친 때(줄에 적힌 시각이 더 늦으면 그 시각)로 견준다 — 물음이 더 늦으면
    승인으로 닫히고, 그 뒤 파일이 또 바뀌면 다시 열린다."""
    import os
    from datetime import datetime
    _ready()
    opened = _opened()
    path = _broken_gate_log(datetime.fromisoformat(opened).timestamp())
    assert any(r.get("unread") and r["t"] > opened for r in tcsl.gate_tampers("work", opened))
    no = _auto("tamper")["no"]
    assert run("short", str(no), "--pick", _ask(no)) == 0
    assert _auto("tamper")["status"] == "승인됨"
    later = datetime(2026, 12, 12, 9, 0, tzinfo=ol.KST).timestamp()
    os.utime(path, (later, later))
    assert _auto("tamper")["status"] == "안 봄"


def test_broken_pending_file_placeholder_closes_with_short(env):
    """깨진 대기 파일의 자리 줄도 그 파일을 고친 때로 견준다 — 물음이 더 늦으면 승인으로 닫힌다."""
    import os
    from datetime import datetime
    _ready()
    _pending("{깨짐")
    when = datetime(2026, 12, 10, 9, 0, tzinfo=ol.KST).timestamp()
    os.utime(ol.tasks_root() / "_sessions" / SID / tcsl.PENDING_NAME, (when, when))
    no = _auto("tamper")["no"]
    assert run("short", str(no), "--pick", _ask(no)) == 0
    assert _auto("tamper")["status"] == "승인됨"


def test_placeholder_only_at_or_after_ask_gets_new_trace_message(env, capsys):
    """흔적이 물음 뒤에 깨진 gate_log 의 자리 줄 하나뿐이면 '번호가 밀렸다'가 아니라 '새 흔적이 생겼다'로 거절한다."""
    import os
    from datetime import datetime
    _ready()
    ol.append(ol.tasks_root() / "_log" / "gate_log.jsonl", "tamper", "t", card="w-1211-other000", file="x", why="x")
    path = ol.tasks_root() / "_log" / "gate_log.jsonl"
    ol.head_path(path).unlink()
    later = datetime(2026, 12, 12, 9, 0, tzinfo=ol.KST).timestamp()
    os.utime(path, (later, later))
    tcsl._GATE_CACHE.clear()
    no = _auto("tamper")["no"]
    pick = _ask(no)
    capsys.readouterr()
    assert run("short", str(no), "--pick", pick) == 3 and _shorts() == []
    said = "".join(capsys.readouterr())
    assert "새 흔적이 생겨 닫지 않았습니다" in said and "번호가 밀렸을" not in said


def test_tamper_shifted_after_ask_says_number_moved(env, capsys):
    """그때도 흔적 항목이 있었는데 번호만 밀렸으면 '번호가 밀렸을 수 있습니다'로 거절한다."""
    _ready()
    _card_tamper()
    no = _auto("tamper")["no"] + 1
    pick = _ask(no)
    assert run("add-check", "나중 일", "--kind", "기타") == 0
    capsys.readouterr()
    assert run("short", str(no), "--pick", pick) == 3
    assert "번호가 밀렸을" in "".join(capsys.readouterr())
