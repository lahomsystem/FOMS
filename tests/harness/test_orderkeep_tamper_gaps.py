"""셸 되감기 감시의 빈틈 시험(12-14 Fable 검토 2차) — 훅 쪽.

깨진 gate_log · 앞이 어긋난 gate_log · 열린 다른 카드를 가리킨 card 파일 · 다른 창이 닫고 다시 연 카드 ·
지워진 "아직 장부에 못 옮긴 기록" 파일 · 두 곳의 flush · 깨진 카드 · 묶인 카드가 없는 깨진 기록.
장치 · 도우미는 `test_orderkeep_edits.py` 와 `test_orderkeep_tamper_rewind_holes.py` 의 것을 쓴다.
"""

from __future__ import annotations

import json
import time

from test_orderkeep_edits import OTHER, SID, close, edits_bash, env, make_big, rows, sess  # noqa: F401
from test_orderkeep_tamper_rewind_holes import _gate_path, _run, _tampers

import order_ledger as ol
import task_card_state as tcs
import task_card_state_load as tcsl
from orderkeep import edits_tamper as et

PENDING = f"_sessions/{SID}/{tcsl.PENDING_NAME}"


def _errors() -> list[str]:
    path = ol.tasks_root() / "_log" / "hook_errors.jsonl"
    return [r["err"] for r in rows(path)] if path.is_file() else []


def _tamper_item(card: str, repo) -> dict:
    st = tcs.card_state(card, repo_root=repo)
    return next(it for it in st["items"] if it.get("auto") == "tamper")


def test_gate_log_with_bad_utf8_keeps_item_open_and_logs(env):
    """gate_log 에 UTF-8 이 아닌 바이트가 섞여도 카드를 읽다 죽지 않는다 — 자리 줄로 항목을 열고 고장 줄을 남긴다."""
    card = make_big(env)
    ol.append(_gate_path(), "tamper", "t", card="w-1214-other000", file="x", why="x")  # 남의 줄이라도 있어야 읽는다
    with open(_gate_path(), "ab") as f:
        f.write(b"\xff\xfe\xfd\n")
    tcsl._GATE_CACHE.clear()
    assert _tamper_item(card, env["repo"])["status"] == "안 봄"
    assert any("gate_log 의 tamper 줄을 읽지 못함" in e for e in _errors())


def test_gate_log_broken_at_front_gives_spot_row(env):
    """사슬이 앞에서 어긋나 뒤쪽 줄을 못 읽었을 수 있으면 빈 목록 대신 자리 줄을 내 열린 쪽으로 둔다."""
    card = "w-1214-aaaa0000"
    ol.append(_gate_path(), "gate", "t", device="x", rule="r0")
    ol.append(_gate_path(), "tamper", "t", card=card, file="x", why="x")
    lines = _gate_path().read_text(encoding="utf-8").splitlines()
    first = json.loads(lines[0])
    first["rule"] = "바꿈"
    _gate_path().write_text("\n".join([json.dumps(first, ensure_ascii=False)] + lines[1:]) + "\n", encoding="utf-8")
    tcsl._GATE_CACHE.clear()
    assert [r.get("unread") for r in tcsl.gate_tampers(card)][-1:] == [True]


def test_card_file_pointing_to_other_open_card_is_restored(env):
    """card 파일을 열린 다른 카드로 바꿔도(그 카드에 `moved` 없이) 카드를 놓친 것이다 — 되돌리고 tamper 를 적는다."""
    card = make_big(env)
    new = "w-1214-newcard0"

    def shell():
        path = ol.tasks_root() / new / "events.jsonl"
        ol.append(path, "open", "test", base_commit="")
        ol.append(path, "attached", "test", session=SID, starts={"owner": 1, "edits": 1, "state": 1})
        sess("card").write_text(new + "\n", encoding="utf-8")

    _run(env, "toolu_g1", shell)
    assert (f"_sessions/{SID}/card", "card") in _tampers(card)
    assert sess("card").read_text(encoding="utf-8").strip() == card


def test_other_window_close_and_reopen_is_not_tamper(env):
    """다른 창이 명령 도중에 닫고 다시 열면(닫을 때 이 창 card 파일도 비운다) `closed` 줄로 알아보고 걸지 않는다."""
    card = make_big(env)

    def shell():
        close()
        ol.append(ol.tasks_root() / card / "events.jsonl", "reopened", "test")

    _run(env, "toolu_g2", shell)
    assert _tampers(card) == []


def test_card_ledger_lock_timeout_is_error_not_tamper(env, monkeypatch):
    """카드 장부를 잠그지 못해 가를 수 없으면 tamper 대신 고장 줄을 남긴다."""
    card = make_big(env)
    sess("card").write_text("", encoding="utf-8")
    monkeypatch.setattr(et, "_card_rows", lambda p: (_ for _ in ()).throw(TimeoutError("잠김")))
    assert et.card_dropped(SID, {"card": card, "t": time.time()}) is None
    assert any("카드 장부를 읽지 못함" in e and card in e for e in _errors())


def test_broken_card_with_emptied_card_file_is_dropped(env):
    """카드 장부가 깨졌으면 닫거나 옮길 수 없다 — card 파일만 바뀐 것으로 본다."""
    card = make_big(env)
    sess("card").write_text("", encoding="utf-8")
    ol.head_path(ol.tasks_root() / card / "events.jsonl").unlink()
    assert et.card_dropped(SID, {"card": card, "t": time.time()}) == card


def test_shell_deleting_pending_file_is_tamper(env):
    """다 옮겨 `[]` 로 비워 둔 기록 파일을 셸이 지우면 그것도 '셸이 장부를 건드림'이다."""
    card = make_big(env)
    et._save(SID, [])
    _run(env, "toolu_g3", lambda: sess(tcsl.PENDING_NAME).unlink())
    assert (PENDING, "card") in _tampers(card)


def _queue(card: str) -> None:
    et._save(SID, [{"card": card, "file": "x/queued", "why": "q", "t": ol.now_kst()}])


def test_bash_post_flushes_even_without_pre_record(env):
    """앞 기록이 없어도 뒤 훅은 남은 기록부터 장부에 옮기고 파일을 비운다."""
    card = make_big(env)
    _queue(card)
    edits_bash.bash_post({**_payload(env, "toolu_g4"), "hook_event_name": "PostToolUse"})
    assert ("x/queued", "card") in _tampers(card)
    assert json.loads(sess(tcsl.PENDING_NAME).read_text(encoding="utf-8")) == []


def _payload(env, tid: str) -> dict:
    from test_orderkeep_edits import bash
    return bash(env, "echo 1", tid, name="edit_bash_post.json")


def test_settle_path_flushes_too(env):
    """뒤로 넘어간 명령을 맞추는 길(`settle` → `watch_ledgers`)도 남은 기록부터 옮긴다."""
    card = make_big(env)
    _queue(card)
    edits_bash.watch_ledgers(SID, {"card": card, "tasks": edits_bash.tasks_snapshot()})
    assert ("x/queued", "card") in _tampers(card)


def test_record_keeps_time_when_nothing_writable(env, monkeypatch):
    """어디에도 못 적어 남긴 줄은 남긴 시각을 단다 — 승인 줄의 `seen` 과 견줄 때 쓴다."""
    card = make_big(env)
    monkeypatch.setattr(et, "_write", lambda sid, row: (_ for _ in ()).throw(ol.LedgerError("깨짐")))
    assert et.record(SID, card, "x/f", "w") is None
    got = json.loads(sess(tcsl.PENDING_NAME).read_text(encoding="utf-8"))
    assert [(r["card"], bool(r.get("t"))) for r in got] == [(card, True)]


def test_broken_pending_without_open_card_goes_to_record_card_or_error(env):
    """깨진 기록 파일은 열린 카드가 없으면 앞 기록의 카드 몫으로 낸다. 그것도 없으면 고장 줄을 남기고 비운다."""
    make_big(env)
    sess("card").write_text("", encoding="utf-8")
    sess(tcsl.PENDING_NAME).write_text("{깨짐", encoding="utf-8")
    assert [(r["card"], r["file"]) for r in et._load(SID, "w-1214-recorded")] == [("w-1214-recorded", PENDING)]
    sess(tcsl.PENDING_NAME).write_text('{"card": "x"}', encoding="utf-8")  # 목록이 아니어도 깨진 것이다
    assert et._load(SID) == []
    assert json.loads(sess(tcsl.PENDING_NAME).read_text(encoding="utf-8")) == []
    assert any("어느 카드에도 적지 못했습니다" in e for e in _errors())


def test_broken_pending_with_open_card_is_tamper_row(env):
    card = make_big(env)
    sess(tcsl.PENDING_NAME).write_text("[{", encoding="utf-8")
    assert [r["card"] for r in et._load(SID)] == [card]

